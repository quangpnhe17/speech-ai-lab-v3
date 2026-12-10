"""NVIDIA Parakeet CTC 0.6B Vietnamese on ONNX Runtime (no NeMo / PyTorch at inference time).

Built from the official ``.nemo`` checkpoint by ``scripts/export_parakeet_onnx.py`` (encoder + CTC decoder via
NeMo's exporter; log-mel features in NumPy from the trained featurizer's filterbank/window, see
``parakeet_features.py``; text via the model's own SentencePiece tokenizer). Parity with the PyTorch adapter is
checked at export time (identical transcripts on VIVOS clips) and in tests.

Same behaviour as ``parakeet.py``: greedy CTC decoding, ~30 s silence-aligned chunks for long audio
(full-attention encoder), word timestamps from CTC token frames (8x subsampling = 80 ms per frame).
CPU via CPUExecutionProvider; CUDA only if ``onnxruntime-gpu`` is installed.
"""
from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
from pathlib import Path

import numpy as np

from app.audio.chunking import Chunk, merge_chunk_words, plan_vad
from app.core.config import get_settings
from app.core.errors import AppError, ProviderUnavailableError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult

log = logging.getLogger(__name__)

ONNX_SUBDIR = Path("nvidia__parakeet-ctc-0.6b-Vietnamese") / "onnx"
REQUIRED = ("model.onnx", "model.onnx.data", "featurizer.npz", "vocab.json", "tokenizer.model")
SENTENCE_END = (".", "?", "!", "…")


def onnx_dir() -> Path:
    return Path(get_settings().models_dir) / ONNX_SUBDIR


class ParakeetOnnxProvider(STTProvider):
    id = "parakeet-ctc-0.6b-vi-onnx"
    name = "NVIDIA Parakeet CTC 0.6B Vietnamese (ONNX Runtime)"
    vendor = "NVIDIA (self-hosted)"
    provider_type = "local"
    model_name = "nvidia/parakeet-ctc-0.6b-Vietnamese (ONNX)"
    model_version = "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1 / onnx-fp32"
    license = "NVIDIA Open Model License"
    docs_url = "https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=True, native_streaming=False, buffered_streaming=True, timestamps=True, word_timestamps=True,
            diarization=False, punctuation=True, cpu=True, gpu=self._ort_cuda_available(), precisions=["fp32"],
            notes="ONNX Runtime export of the official checkpoint (fp32). Chunk-based / buffered inference only.",
        )
        self._sess = None
        self._device: str | None = None
        self._feat = None
        self._sp = None
        self._vocab: list[str] = []
        self._input_names: list[str] = []
        self._frame_shift_s = 0.08
        self._punct_re: re.Pattern | None = None
        self._punct: set[str] = set()
        self._load_lock = threading.Lock()
        self.metrics: dict = {"load_s": None, "last_load_at": None}

    # ------------------------------------------------------------ config / lifecycle
    @staticmethod
    def _ort_cuda_available() -> bool:
        try:
            import onnxruntime as ort
            return "CUDAExecutionProvider" in ort.get_available_providers()
        except Exception:  # noqa: BLE001
            return False

    def is_configured(self) -> tuple[bool, str]:
        import importlib.util

        for mod, pkg in (("onnxruntime", "onnxruntime"), ("sentencepiece", "sentencepiece")):
            if importlib.util.find_spec(mod) is None:
                return False, f"{pkg} not installed"
        missing = [f for f in REQUIRED if not (onnx_dir() / f).exists()]
        if missing:
            return False, (f"Chưa có bản ONNX ({', '.join(missing)}). Chạy: "
                           "backend/.venv/Scripts/python scripts/export_parakeet_onnx.py")
        return True, "ONNX model files present"

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "downloaded": ok, "loaded": self._sess is not None,
                "device": self._device, "runtime": "onnxruntime", **self.metrics}

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        return {"ok": ok, "detail": reason, "loaded": self._sess is not None, "device": self._device}

    def _normalize_device(self, device: str | None) -> str:
        d = (device or "cpu").lower()
        if d in ("gpu", "cuda", "cuda:0"):
            if not self._ort_cuda_available():
                raise ProviderUnavailableError("CUDA requested but onnxruntime-gpu (CUDAExecutionProvider) is not installed")
            return "cuda"
        if d != "cpu":
            raise AppError(f"Unknown device {device}")
        return "cpu"

    def ensure_loaded(self, device: str | None) -> tuple[bool, float]:
        target = self._normalize_device(device or self._device or "cpu")
        if self._sess is not None and self._device == target:
            return False, 0.0
        with self._load_lock:
            if self._sess is not None and self._device == target:
                return False, 0.0
            ok, reason = self.is_configured()
            if not ok:
                raise ProviderUnavailableError(reason)
            import onnxruntime as ort
            import sentencepiece as spm

            from app.providers.stt.parakeet_features import Featurizer

            t0 = time.perf_counter()
            d = onnx_dir()
            so = ort.SessionOptions()
            n = int(os.environ.get("ONNX_NUM_THREADS", os.environ.get("TORCH_NUM_THREADS", "0")) or 0)
            if n > 0:
                so.intra_op_num_threads = n
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"] if target == "cuda" else ["CPUExecutionProvider"]
            self._sess = ort.InferenceSession(str(d / "model.onnx"), so, providers=providers)
            self._input_names = [i.name for i in self._sess.get_inputs()]
            self._feat = Featurizer.load(d / "featurizer.npz")
            self._vocab = json.loads((d / "vocab.json").read_text(encoding="utf-8"))
            self._sp = spm.SentencePieceProcessor(model_file=str(d / "tokenizer.model"))
            # NeMo's CTC decoding removes the space SentencePiece leaves before punctuation pieces ("mình , bạn"
            # -> "mình, bạn"); punctuation = vocabulary pieces made only of non-alphanumeric characters.
            self._punct = {c for piece in self._vocab for c in piece.lstrip("▁")
                           if piece.lstrip("▁") and not any(ch.isalnum() for ch in piece.lstrip("▁"))}
            self._punct_re = (
                re.compile(r"\s+([" + re.escape("".join(sorted(self._punct))) + r"])") if self._punct else None
            )
            meta = d / "export_meta.json"
            if meta.exists():
                self._frame_shift_s = float(json.loads(meta.read_text(encoding="utf-8")).get("frame_shift_s", 0.08))
            self._device = target
            dt = time.perf_counter() - t0
            self.metrics.update(load_s=round(dt, 2), last_load_at=time.time())
            log.info("parakeet onnx loaded on %s in %.1fs", target, dt)
            return True, dt

    def load(self, device: str | None = None) -> dict:
        _, dt = self.ensure_loaded(device)
        return {"device": self._device, "load_s": round(dt, 2)}

    def unload(self) -> dict:
        with self._load_lock:
            was = self._sess is not None
            self._sess = self._feat = self._sp = None
            self._device = None
            return {"unloaded": was}

    # ------------------------------------------------------------ inference
    def _decode_clip(self, clip: np.ndarray, want_words: bool) -> dict:
        feats, valid = self._feat(clip)
        if valid <= 1:
            return {"text": "", "words": [], "segments": []}
        logp = self._sess.run(None, {self._input_names[0]: feats,
                                     self._input_names[1]: np.array([valid], np.int64)})[0][0]
        blank = len(self._vocab)
        ids = logp.argmax(-1)
        toks: list[tuple[int, int]] = []  # (token id, frame)
        prev = -1
        for f, i in enumerate(ids):
            i = int(i)
            if i != prev and i != blank:
                toks.append((i, f))
            prev = i
        text = self._fix_punct(self._sp.decode_ids([t for t, _ in toks])) if toks else ""
        words: list[dict] = []
        if want_words and toks:
            cur: list[tuple[int, int]] = []
            groups: list[list[tuple[int, int]]] = []
            for t, f in toks:
                if self._vocab[t].startswith("▁") and cur:
                    groups.append(cur)
                    cur = []
                cur.append((t, f))
            if cur:
                groups.append(cur)
            fs = self._frame_shift_s
            for g in groups:
                w = self._sp.decode_ids([t for t, _ in g]).strip()
                if not w:
                    continue
                end = round((g[-1][1] + 1) * fs, 3)
                if words and all(ch in self._punct for ch in w):
                    # punctuation-only "word": attach to the previous word, as in the text
                    words[-1]["word"] += w
                    words[-1]["end"] = end
                else:
                    words.append({"word": w, "start": round(g[0][1] * fs, 3), "end": end})
        segments: list[dict] = []
        if words:
            start, buf = words[0]["start"], []
            for w in words:
                buf.append(w["word"])
                if w["word"].endswith(SENTENCE_END):
                    segments.append({"start": start, "end": w["end"], "text": " ".join(buf)})
                    buf = []
                    start = None
                elif start is None:
                    start = w["start"]
            if buf:
                segments.append({"start": start if start is not None else words[-1]["start"],
                                 "end": words[-1]["end"], "text": " ".join(buf)})
        return {"text": text, "words": words, "segments": segments}

    def _fix_punct(self, text: str) -> str:
        return self._punct_re.sub(lambda m: m.group(1), text).strip() if self._punct_re else text.strip()

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        if sr != 16000:
            raise AppError(f"Parakeet expects 16 kHz audio, got {sr} Hz (resample first)", code="bad_sample_rate")
        self.ensure_loaded(options.device)
        chunk_s = get_settings().parakeet_chunk_seconds
        duration = len(audio) / sr
        x = np.asarray(audio, dtype=np.float32)
        t0 = time.perf_counter()
        if duration <= chunk_s * 1.2:
            res = self._decode_clip(x, options.timestamps)
            text, words, segments = res["text"], res["words"], res["segments"]
        else:
            plan = plan_vad(x, sr, target_s=chunk_s)
            results: list[tuple[Chunk, dict]] = []
            for c in plan:
                if cancel:
                    cancel.raise_if_cancelled()
                results.append((c, self._decode_clip(x[int(c.start_s * sr):int(c.end_s * sr)], options.timestamps)))
            text, words, segments = merge_chunk_words(results)
        return STTResult(text=text, words=words, segments=segments, model=self.model_name, device=self._device,
                         inference_s=time.perf_counter() - t0,
                         usage={"api_calls": 0, "audio_seconds": round(duration, 3), "precision": "fp32",
                                "runtime": "onnxruntime"})
