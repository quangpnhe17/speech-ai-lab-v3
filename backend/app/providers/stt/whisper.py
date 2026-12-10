"""Extension providers (Phase 7): Whisper family.

* ``FasterWhisperProvider`` - CTranslate2 runtime (pip install faster-whisper). Model configurable via
  FASTER_WHISPER_MODEL (e.g. "large-v3", "small", or a local CTranslate2 dir such as a self-converted
  PhoWhisper). CUDA on Windows additionally needs cuBLAS 12 + cuDNN 9 DLLs.
* ``PhoWhisperProvider`` - vinai/PhoWhisper-* through HF Transformers (already a NeMo dependency).
  BSD-3-Clause. Model via PHOWHISPER_MODEL (default vinai/PhoWhisper-small).
Both are local, lazily loaded, never loaded at startup.
"""
from __future__ import annotations

import gc
import importlib.util
import os
import threading
import time

import numpy as np

from app.core.errors import AppError, ProviderUnavailableError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult


def _cuda() -> bool:
    try:
        import torch
        return torch.cuda.is_available()
    except Exception:
        return False


class _LocalLifecycle(STTProvider):
    provider_type = "local"

    def __init__(self) -> None:
        self._model = None
        self._device: str | None = None
        self._lock = threading.RLock()
        self._state = "not_loaded"
        self._error = None
        self.metrics: dict = {"load_s": None}

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "state": self._state, "loaded": self._model is not None,
                "device": self._device, "downloaded": None, "error": self._error, "metrics": self.metrics}

    def unload(self) -> dict:
        with self._lock:
            was = self._model is not None
            self._model, self._device, self._state = None, None, "not_loaded"
            gc.collect()
            if _cuda():
                import torch
                torch.cuda.empty_cache()
            return {"unloaded": was}

    def download(self) -> dict:
        t0 = time.perf_counter()
        self._download()
        return {"download_s": round(time.perf_counter() - t0, 2)}

    def _download(self) -> None:
        from huggingface_hub import snapshot_download
        snapshot_download(self.model_name)

    def _norm(self, device: str | None) -> str:
        d = (device or "cpu").lower()
        if d in ("gpu", "cuda"):
            if not _cuda():
                raise ProviderUnavailableError("CUDA not available")
            return "cuda"
        return "cpu"

    def ensure_loaded(self, device: str | None) -> tuple[bool, float]:
        target = self._norm(device or self._device)
        if self._model is not None and self._device == target:
            return False, 0.0
        t0 = time.perf_counter()
        self.load(target)
        return True, time.perf_counter() - t0

    def load(self, device: str = "cpu") -> dict:
        device = self._norm(device)
        with self._lock:
            if self._model is not None and self._device == device:
                return {"already_loaded": True, "device": device}
            self.unload()
            if device == "cuda":
                from app.providers.registry import make_room_on_gpu
                self.metrics["evicted"] = make_room_on_gpu(self)
            self._state = "loading"
            t0 = time.perf_counter()
            try:
                self._model = self._load(device)
            except Exception as e:
                self._state, self._error = "error", f"{type(e).__name__}: {e}"
                raise AppError(f"load failed: {self._error}", code="model_load_failed", status_code=500) from e
            self._device, self._state = device, "loaded"
            self.metrics["load_s"] = round(time.perf_counter() - t0, 2)
            return {"device": device, "load_s": self.metrics["load_s"]}

    def _load(self, device: str):  # pragma: no cover - abstract
        raise NotImplementedError


class FasterWhisperProvider(_LocalLifecycle):
    id = "faster-whisper"
    name = "Faster-Whisper (CTranslate2)"
    vendor = "OpenAI Whisper / SYSTRAN (self-hosted)"
    license = "MIT (runtime) / model-specific"
    docs_url = "https://github.com/SYSTRAN/faster-whisper"

    def __init__(self) -> None:
        super().__init__()
        self.model_name = os.environ.get("FASTER_WHISPER_MODEL", "small")
        self.model_version = self.model_name
        self.capabilities = Capabilities(batch=True, buffered_streaming=True, timestamps=True, word_timestamps=True,
                                         punctuation=True, cpu=True, gpu=_cuda(), precisions=["int8", "float16", "float32"],
                                         notes="Chunk-based. Needs cuBLAS12+cuDNN9 for CUDA on Windows.")

    def is_configured(self) -> tuple[bool, str]:
        if importlib.util.find_spec("faster_whisper") is None:
            return False, "faster-whisper not installed (pip install faster-whisper)"
        return True, "installed"

    def _download(self) -> None:
        pass  # faster-whisper downloads on first load

    def _load(self, device: str):
        from faster_whisper import WhisperModel
        compute = "float16" if device == "cuda" else "int8"
        return WhisperModel(self.model_name, device=device, compute_type=compute)

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions, cancel: CancelToken | None = None) -> STTResult:
        self.ensure_loaded(options.device)
        t0 = time.perf_counter()
        with self._lock:
            segs, info = self._model.transcribe(audio.astype(np.float32), language="vi", word_timestamps=True,
                                                vad_filter=False, beam_size=5)
            words, segments = [], []
            for s in segs:
                if cancel:
                    cancel.raise_if_cancelled()
                segments.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip()})
                for w in s.words or []:
                    words.append({"word": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
        return STTResult(text=" ".join(s["text"] for s in segments), words=words, segments=segments,
                         model=self.model_name, device=self._device, inference_s=time.perf_counter() - t0,
                         usage={"api_calls": 0, "audio_seconds": round(len(audio) / sr, 3)})


class PhoWhisperProvider(_LocalLifecycle):
    id = "phowhisper"
    name = "VinAI PhoWhisper (Transformers)"
    vendor = "VinAI Research (self-hosted)"
    license = "BSD-3-Clause"
    docs_url = "https://github.com/VinAIResearch/PhoWhisper"

    def __init__(self) -> None:
        super().__init__()
        self.model_name = os.environ.get("PHOWHISPER_MODEL", "vinai/PhoWhisper-small")
        self.model_version = self.model_name
        self.capabilities = Capabilities(batch=True, buffered_streaming=True, timestamps=True, word_timestamps=False,
                                         punctuation=True, cpu=True, gpu=_cuda(), precisions=["fp32", "fp16"],
                                         max_request_seconds=30.0,
                                         notes="No timestamp tokens (clip-level timestamps only). Audio > 30 s is split into <= 25 s "
                                               "silence-aligned clips by the lab.")

    def is_configured(self) -> tuple[bool, str]:
        if importlib.util.find_spec("transformers") is None:
            return False, "transformers not installed"
        return True, "transformers installed (model downloads on first load)"

    def _load(self, device: str):
        import torch
        from transformers import pipeline
        dtype = torch.float16 if device == "cuda" else torch.float32
        return pipeline("automatic-speech-recognition", model=self.model_name, device=0 if device == "cuda" else -1,
                        torch_dtype=dtype)

    # PhoWhisper was fine-tuned without timestamp tokens: asking for timestamps (return_timestamps=True)
    # makes generation loop until max length ("did not predict an ending timestamp") -> very slow and
    # hallucinated. So: no timestamp tokens; audio longer than the 30 s encoder window is split by the
    # lab into <= 25 s silence-aligned clips; segment timestamps = clip boundaries.
    CLIP_S = 25.0

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions, cancel: CancelToken | None = None) -> STTResult:
        from app.audio.chunking import plan_vad
        self.ensure_loaded(options.device)
        t0 = time.perf_counter()
        dur = len(audio) / sr
        plan = [(0.0, dur)] if dur <= 30.0 else [(c.start_s, c.end_s) for c in plan_vad(audio, sr, self.CLIP_S)]
        segments = []
        bs = max(1, options.batch_size)
        with self._lock:
            for i in range(0, len(plan), bs):
                if cancel:
                    cancel.raise_if_cancelled()
                group = plan[i:i + bs]
                inputs = [{"raw": audio[int(a * sr):int(b * sr)].astype(np.float32), "sampling_rate": sr} for a, b in group]
                outs = self._model(inputs, batch_size=bs,
                                   generate_kwargs={"language": "vi", "task": "transcribe", "max_new_tokens": 220})
                for (a, b), o in zip(group, outs):
                    t = (o.get("text") or "").strip()
                    if t:
                        segments.append({"start": round(a, 3), "end": round(b, 3), "text": t})
        return STTResult(text=" ".join(s["text"] for s in segments), segments=segments, model=self.model_name,
                         device=self._device, inference_s=time.perf_counter() - t0,
                         usage={"api_calls": 0, "audio_seconds": round(dur, 3)})
