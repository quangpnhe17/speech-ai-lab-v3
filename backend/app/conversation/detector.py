"""Speaker-turn detector: NVIDIA Streaming Sortformer (diar_streaming_sortformer_4spk-v2) driven step by step.

Why Sortformer (see docs/CONVERSATION_SEGMENTATION.md for the measurements):
  * it outputs per-frame (80 ms) speaker activity, so a change of speaker is visible even when there is NO pause
    between the two voices, and overlapping speech shows up as two active speakers;
  * it is a streaming model with a speaker cache: the same code path serves files (large chunks, best accuracy)
    and live audio (small chunks, ~1-2 s latency);
  * it is already part of this lab (app/providers/diarization/sortformer.py), CC-BY-4.0, not gated, cached locally.
  pyannote.audio (the other candidate) is not installed, needs a gated model + HF token and torchcodec on Windows.

Speaker labels produced by the model are anonymous and only used to tell "same voice as just before" from
"different voice"; they are never shown, stored as identities or matched against enrolled voices.

The model runs on CPU by default: the lab's exclusive-GPU policy would otherwise unload the STT engine that is
being measured, and benchmark timings must not change. ``CONVERSATION_DEVICE=cuda`` opts into the GPU.
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from dataclasses import dataclass

import numpy as np

log = logging.getLogger(__name__)

FRAME_S = 0.08  # one Sortformer output frame (10 ms mel hop x subsampling 8)
HOP = 160  # mel hop in samples at 16 kHz
SR = 16000


@dataclass(frozen=True)
class StreamPreset:
    """Sortformer streaming parameters, in 80 ms frames (see the model card)."""
    chunk_len: int
    right_context: int
    left_context: int = 1
    fifo_len: int = 188
    spkcache_len: int = 188
    spkcache_update_period: int = 144

    @property
    def latency_s(self) -> float:
        """Algorithmic latency: a frame's probability is known once its chunk and right context have arrived."""
        return (self.chunk_len + self.right_context) * FRAME_S


# "file": whole-recording processing; chunk of 340 frames (27 s) = the model card's high-accuracy setting.
# "live": 1.04 s chunks + 0.56 s look-ahead (the model card's low-latency setting is 0.48 s / 0.56 s; a larger
#         chunk halves the number of steps for the same look-ahead). Chosen on the tune split, see the doc.
PRESETS = {
    "file": StreamPreset(chunk_len=340, right_context=40, left_context=1, fifo_len=40, spkcache_update_period=300),
    "live": StreamPreset(chunk_len=13, right_context=7, left_context=1, fifo_len=188, spkcache_update_period=144),
}


class _Model:
    """Process-wide Sortformer instance (reuses the lab's SortformerDiarizer lifecycle: download/load/unload)."""

    _lock = threading.RLock()
    _diarizer = None

    @classmethod
    def device(cls) -> str:
        return os.environ.get("CONVERSATION_DEVICE", "cpu").lower()

    @classmethod
    def get(cls):
        with cls._lock:
            if cls._diarizer is None:
                from app.providers.registry import sortformer
                cls._diarizer = sortformer()
            d = cls._diarizer
            if d._model is None or d._device != ("cuda" if cls.device() in ("cuda", "gpu") else "cpu"):
                d.load(cls.device())
                m = d._model
                # deterministic features: no dither (the default adds 1e-5 noise per call)
                try:
                    m.preprocessor.featurizer.dither = 0.0
                except Exception:  # noqa: BLE001
                    pass
            return d

    @classmethod
    def available(cls) -> tuple[bool, str]:
        import importlib.util
        if importlib.util.find_spec("nemo") is None:
            return False, "nemo_toolkit not installed"
        return True, "ok"


def model_lock() -> threading.RLock:
    return _Model._lock


class SortformerStream:
    """Incremental speaker-activity estimation for one audio stream (16 kHz mono float32).

    ``push(samples)`` appends audio and returns the probabilities of the frames that became final
    (shape [n, 4], 80 ms frames, in order). ``flush()`` processes the tail at end of stream. Frames are numbered
    from the start of the stream; ``frames_done`` is how many are final. Mel features are computed incrementally
    on overlapping windows (the preprocessor has no per-utterance normalisation: normalize=NA), so the result
    equals whole-signal processing up to floating point noise (tested).
    """

    def __init__(self, preset: StreamPreset | str = "live") -> None:
        self.preset = PRESETS[preset] if isinstance(preset, str) else preset
        self._d = _Model.get()
        self._m = self._d._model
        import torch
        self._torch = torch
        self._audio = np.zeros(0, dtype=np.float32)  # unconsumed tail (+ margin) of the stream
        self._audio_off = 0  # global sample index of self._audio[0]
        self._feats: list[np.ndarray] = []  # list of [128, n] blocks
        self._feat_off = 0  # global feature frame index of the first column kept
        self._feat_n = 0  # total feature frames produced so far
        self._feat_buf = np.zeros((128, 0), dtype=np.float32)
        self._stt_feat = 0  # next chunk start (global feature frame)
        self._state = None
        self._total_preds = None
        self.frames_done = 0
        self.compute_s = 0.0
        self.steps = 0
        self._ended = False

    # ---------------------------------------------------------------- features
    def _mel(self, x: np.ndarray) -> np.ndarray:
        t = self._torch
        sig = t.from_numpy(np.ascontiguousarray(x, dtype=np.float32))[None, :].to(self._m.device)
        ln = t.tensor([sig.shape[1]], device=self._m.device)
        f, fl = self._m.preprocessor(input_signal=sig, length=ln)
        return f[0, :, : int(fl[0])].detach().cpu().numpy()

    def _extend_features(self, final: bool) -> None:
        """Compute mel frames whose analysis window is fully inside the received audio."""
        margin = 4  # frames of left context recomputed for the pre-emphasis / window overlap
        total = self._audio_off + len(self._audio)
        # frame t (centred at t*HOP, window +-256) is valid once audio up to t*HOP+256 is present
        last_valid = (total // HOP) if final else (total - 256) // HOP
        if last_valid < self._feat_n:
            return
        start_frame = max(0, self._feat_n - margin)
        a = start_frame * HOP - self._audio_off
        if a < 0:
            start_frame = math.ceil(self._audio_off / HOP)
            a = start_frame * HOP - self._audio_off
        seg = self._audio[a:]
        if len(seg) < 512:
            return
        f = self._mel(seg)  # local frame j <-> global frame start_frame + j
        lo = self._feat_n - start_frame
        hi = (last_valid - start_frame + 1) if not final else f.shape[1]
        if final:
            # the whole-signal preprocessor emits len//HOP + 1 frames
            hi = min(f.shape[1], total // HOP + 1 - start_frame)
        if hi <= lo:
            return
        new = f[:, lo:hi]
        self._feat_buf = np.concatenate([self._feat_buf, new], axis=1)
        self._feat_n += new.shape[1]
        # keep only the audio still needed for the next feature computation
        keep_from = max(0, (self._feat_n - margin) * HOP - self._audio_off - 512)
        if keep_from > 0:
            self._audio = self._audio[keep_from:]
            self._audio_off += keep_from

    # ---------------------------------------------------------------- model steps
    def _step(self, chunk: np.ndarray, left: int, right: int) -> np.ndarray:
        t = self._torch
        m, p = self._m, self.preset
        sm = m.sortformer_modules
        if self._state is None:
            self._state = sm.init_streaming_state(batch_size=1, async_streaming=False, device=m.device)
            self._total_preds = t.zeros((1, 0, sm.n_spk), device=m.device)
        x = t.from_numpy(np.ascontiguousarray(chunk.T, dtype=np.float32))[None].to(m.device)
        ln = t.tensor([x.shape[1]], device=m.device)
        before = self._total_preds.shape[1]
        self._state, self._total_preds = m.forward_streaming_step(
            processed_signal=x, processed_signal_length=ln, streaming_state=self._state,
            total_preds=self._total_preds, left_offset=left, right_offset=right)
        out = self._total_preds[0, before:].detach().cpu().numpy()
        # total_preds is only needed for its length: drop the history to keep memory flat on long sessions
        self._total_preds = self._total_preds[:, -1:].clone() if self._total_preds.shape[1] else self._total_preds
        self.steps += 1
        return out

    def _run(self, final: bool) -> np.ndarray:
        p = self.preset
        sub = 8
        outs = []
        with _Model._lock, self._torch.inference_mode():
            sm = self._m.sortformer_modules
            saved = {k: getattr(sm, k) for k in ("chunk_len", "chunk_left_context", "chunk_right_context", "fifo_len",
                                                 "spkcache_len", "spkcache_update_period")}
            sm.chunk_len, sm.chunk_left_context, sm.chunk_right_context = p.chunk_len, p.left_context, p.right_context
            sm.fifo_len, sm.spkcache_len, sm.spkcache_update_period = p.fifo_len, p.spkcache_len, p.spkcache_update_period
            try:
                while True:
                    stt = self._stt_feat
                    avail = self._feat_n
                    end = min(stt + p.chunk_len * sub, avail)
                    need_right = p.right_context * sub
                    if not final and (end - stt < p.chunk_len * sub or avail - end < need_right):
                        break
                    if end <= stt:
                        break
                    left = min(p.left_context * sub, stt)
                    right = min(need_right, avail - end)
                    b0 = self._feat_off
                    chunk = self._feat_buf[:, stt - left - b0: end + right - b0]
                    t0 = time.perf_counter()
                    outs.append(self._step(chunk, left, right))
                    self.compute_s += time.perf_counter() - t0
                    self._stt_feat = end
                    # drop features no longer needed (left context of the next chunk only)
                    drop = (self._stt_feat - p.left_context * sub) - self._feat_off
                    if drop > 0:
                        self._feat_buf = self._feat_buf[:, drop:]
                        self._feat_off += drop
            finally:
                for k, v in saved.items():
                    setattr(sm, k, v)
        res = np.concatenate(outs, axis=0) if outs else np.zeros((0, 4), dtype=np.float32)
        if final:
            # whole-signal processing yields ceil(n_feat / 8) frames
            res = res[: max(0, math.ceil(self._feat_n / sub) - self.frames_done)]
        self.frames_done += len(res)
        return res

    def push(self, samples: np.ndarray) -> np.ndarray:
        if self._ended:
            raise RuntimeError("stream already flushed")
        if len(samples):
            self._audio = np.concatenate([self._audio, samples.astype(np.float32, copy=False)])
        t0 = time.perf_counter()
        with _Model._lock, self._torch.inference_mode():
            self._extend_features(final=False)
        self.compute_s += time.perf_counter() - t0
        return self._run(final=False)

    def flush(self) -> np.ndarray:
        if self._ended:
            return np.zeros((0, 4), dtype=np.float32)
        self._ended = True
        t0 = time.perf_counter()
        with _Model._lock, self._torch.inference_mode():
            self._extend_features(final=True)
        self.compute_s += time.perf_counter() - t0
        return self._run(final=True)


def speaker_activity(samples: np.ndarray, sr: int = SR, preset: str = "file") -> tuple[np.ndarray, dict]:
    """Whole-recording speaker activity [n_frames, 4] (80 ms frames) + timing info."""
    if sr != SR:
        raise ValueError("conversation segmentation expects 16 kHz audio")
    t0 = time.perf_counter()
    s = SortformerStream(preset)
    load_s = time.perf_counter() - t0
    a = s.push(samples)
    b = s.flush()
    probs = np.concatenate([a, b], axis=0)
    return probs, {"compute_s": round(s.compute_s, 3), "steps": s.steps, "load_s": round(load_s, 3),
                   "device": s._d._device, "preset": preset}
