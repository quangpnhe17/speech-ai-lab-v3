"""NVIDIA Parakeet CTC 0.6B Vietnamese via NVIDIA NeMo (self-hosted, offline after download).

Verified facts (model card, 2026-12-09): FastConformer-CTC, 600M params, single file
``parakeet-ctc-0.6b-vi.nemo`` (2.44 GB), NVIDIA Open Model License, mono input, timestamps via
``transcribe(..., timestamps=True)``. No native streaming, ONNX or quantized variant is published by
NVIDIA, so none is claimed here. Live mode uses chunk-based / buffered inference.

Long audio: the model uses full attention, memory grows with input length, so audio is split into
~30 s silence-aligned chunks (``PARAKEET_CHUNK_SECONDS``) and decoded in batches.
"""
from __future__ import annotations

import gc
import logging
import os
import threading
import time
from pathlib import Path

import numpy as np

from app.audio.chunking import Chunk, merge_chunk_words, plan_vad
from app.core.config import get_settings
from app.core.errors import AppError, ProviderUnavailableError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult

log = logging.getLogger(__name__)


class ParakeetProvider(STTProvider):
    id = "parakeet-ctc-0.6b-vi"
    name = "NVIDIA Parakeet CTC 0.6B Vietnamese"
    vendor = "NVIDIA (self-hosted)"
    provider_type = "local"
    model_name = "nvidia/parakeet-ctc-0.6b-Vietnamese"
    model_version = "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1"
    license = "NVIDIA Open Model License"
    docs_url = "https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=True, native_streaming=False, buffered_streaming=True, timestamps=True,
            word_timestamps=True, diarization=False, punctuation=True, cpu=True, gpu=self._cuda_available(),
            precisions=["fp32", "fp16", "bf16"] if self._cuda_available() else ["fp32"],
            notes="Chunk-based / buffered inference only (no native streaming checkpoint). "
                  "fp16/bf16 = torch.autocast on CUDA, not weight quantization.",
        )
        self._model = None
        self._device: str | None = None
        self._lock = threading.RLock()  # one inference at a time per loaded model
        self.metrics: dict = {"download_s": None, "load_s": None, "last_load_at": None, "import_s": None,
                              "move_s": None}
        self._state = "not_loaded"
        self._error: str | None = None

    # ------------------------------------------------------------ helpers
    @staticmethod
    def _cuda_available() -> bool:
        try:
            import torch
            return bool(torch.cuda.is_available())
        except Exception:
            return False

    @property
    def local_dir(self) -> Path:
        return get_settings().models_dir / self.model_name.replace("/", "__")

    @property
    def checkpoint_path(self) -> Path:
        return self.local_dir / get_settings().parakeet_checkpoint_file

    def is_configured(self) -> tuple[bool, str]:
        try:
            import importlib.util
            if importlib.util.find_spec("nemo") is None:
                return False, "nemo_toolkit not installed (pip install 'nemo_toolkit[asr]')"
        except Exception as e:  # pragma: no cover
            return False, str(e)
        if not self.checkpoint_path.exists():
            return True, "NeMo installed; checkpoint not downloaded yet"
        return True, "ready"

    def status(self) -> dict:
        ok, reason = self.is_configured()
        size = self.checkpoint_path.stat().st_size if self.checkpoint_path.exists() else None
        st = {"configured": ok, "reason": reason, "state": self._state, "loaded": self._model is not None,
              "device": self._device, "downloaded": self.checkpoint_path.exists(), "file_size_bytes": size,
              "checkpoint_path": str(self.checkpoint_path), "error": self._error, "metrics": self.metrics}
        if self._model is not None:
            st["parameters"] = sum(p.numel() for p in self._model.parameters())
            st["param_memory_bytes"] = sum(p.numel() * p.element_size() for p in self._model.parameters())
            if self._device == "cuda":
                import torch
                st["cuda_memory_allocated_bytes"] = int(torch.cuda.memory_allocated())
        return st

    # ------------------------------------------------------------ lifecycle
    def download(self) -> dict:
        from huggingface_hub import hf_hub_download
        self._state = "downloading"
        t0 = time.perf_counter()
        try:
            hf_hub_download(self.model_name, get_settings().parakeet_checkpoint_file,
                            local_dir=str(self.local_dir), token=get_settings().hf_token)
        except Exception as e:
            self._state, self._error = "error", f"download failed: {e}"
            raise AppError(self._error, code="download_failed", status_code=502) from e
        already = time.perf_counter() - t0 < 2
        self.metrics["download_s"] = round(time.perf_counter() - t0, 2)
        self._state = "loaded" if self._model is not None else "not_loaded"
        return {"path": str(self.checkpoint_path), "download_s": self.metrics["download_s"],
                "note": "already cached (no network transfer)" if already else "downloaded"}

    def load(self, device: str = "cpu") -> dict:
        device = self._normalize_device(device)
        with self._lock:
            if self._model is not None:
                if self._device == device:
                    return {"already_loaded": True, "device": device}
                return self._move(device)
            if not self.checkpoint_path.exists():
                self.download()
            if device == "cuda":
                from app.providers.registry import make_room_on_gpu
                self.metrics["evicted"] = make_room_on_gpu(self)
            self._state = "loading"
            self._error = None
            try:
                t0 = time.perf_counter()
                import torch  # noqa: F401
                import nemo.collections.asr as nemo_asr
                t1 = time.perf_counter()
                model = nemo_asr.models.ASRModel.restore_from(str(self.checkpoint_path), map_location=device)
                model.eval()
                model = model.to(device)
                self._configure_threads(device)
                t2 = time.perf_counter()
            except Exception as e:
                self._state, self._error = "error", f"load failed: {type(e).__name__}: {e}"
                log.exception("parakeet load failed")
                raise AppError(self._error, code="model_load_failed", status_code=500) from e
            self._model, self._device, self._state = model, device, "loaded"
            warm = self._cuda_warmup() if device == "cuda" else None
            self.metrics.update(import_s=round(t1 - t0, 2), load_s=round(t2 - t1, 2),
                                cuda_warmup_s=warm, last_load_at=time.time())
            return {"device": device, "import_s": self.metrics["import_s"], "load_s": self.metrics["load_s"]}

    def _move(self, device: str) -> dict:
        if device == "cuda":
            from app.providers.registry import make_room_on_gpu
            self.metrics["evicted"] = make_room_on_gpu(self)
        t0 = time.perf_counter()
        self._model = self._model.to(device)
        self._configure_threads(device)
        if self._device == "cuda" and device == "cpu":
            import torch
            torch.cuda.empty_cache()
        self._device = device
        if device == "cuda":
            self.metrics["cuda_warmup_s"] = self._cuda_warmup()
        self.metrics["move_s"] = round(time.perf_counter() - t0, 2)
        return {"device": device, "move_s": self.metrics["move_s"]}

    def _cuda_warmup(self) -> float:
        """The first CUDA inference after load allocates a one-time ~2 GB workspace (measured: torch peak
        4.69 GB on a 4 GB RTX 3050 Ti). On small Windows GPUs that spills into shared system memory and
        PyTorch's caching allocator keeps reusing the spilled blocks, making every later call slow
        (measured RTF 0.054 instead of 0.008 on 30 min audio). Fix: one short warm-up inference at load
        time, then release the cache. The warm-up is part of the model load time, not of any RTF."""
        import torch
        t0 = time.perf_counter()
        x = (0.01 * np.random.default_rng(0).standard_normal(16000 * 2)).astype(np.float32)
        with torch.inference_mode():
            self._model.transcribe([x], batch_size=1, timestamps=True, verbose=False)
        torch.cuda.synchronize()
        torch.cuda.empty_cache()
        return round(time.perf_counter() - t0, 2)

    def unload(self) -> dict:
        with self._lock:
            was = self._model is not None
            self._model, self._device = None, None
            self._state = "not_loaded"
            gc.collect()
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            return {"unloaded": was}

    def _normalize_device(self, device: str | None) -> str:
        device = (device or "cpu").lower()
        if device in ("gpu", "cuda", "cuda:0"):
            if not self._cuda_available():
                raise ProviderUnavailableError("CUDA GPU requested but torch.cuda.is_available() is False")
            return "cuda"
        if device != "cpu":
            raise AppError(f"Unknown device {device}")
        return "cpu"

    @staticmethod
    def _configure_threads(device: str) -> None:
        if device == "cpu":
            import torch
            n = int(os.environ.get("TORCH_NUM_THREADS", "0") or 0)
            if n > 0:
                torch.set_num_threads(n)

    def ensure_loaded(self, device: str | None) -> tuple[bool, float]:
        """Load / move as needed. Returns (cold_start_happened, seconds)."""
        target = self._normalize_device(device or self._device or "cpu")
        if self._model is not None and self._device == target:
            return False, 0.0
        t0 = time.perf_counter()
        self.load(target)
        return True, time.perf_counter() - t0

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        st = self.status()
        return {"ok": ok and st["downloaded"], "detail": reason, "loaded": st["loaded"], "device": st["device"]}

    # ------------------------------------------------------------ inference
    def _decode(self, clips: list[np.ndarray], options: STTOptions) -> list:
        import torch
        model = self._model
        precision = options.precision if self._device == "cuda" else "fp32"
        dtype = {"fp16": torch.float16, "bf16": torch.bfloat16}.get(precision)
        with torch.inference_mode():
            if dtype is not None:
                with torch.autocast("cuda", dtype=dtype):
                    return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                            timestamps=options.timestamps, verbose=False)
            return model.transcribe(clips, batch_size=max(1, options.batch_size),
                                    timestamps=options.timestamps, verbose=False)

    @staticmethod
    def _hyp_to_dict(h) -> dict:
        text = getattr(h, "text", h if isinstance(h, str) else "")
        words, segments = [], []
        ts = getattr(h, "timestamp", None) or {}
        for w in ts.get("word", []) or []:
            words.append({"word": w.get("word", ""), "start": round(float(w.get("start", 0.0)), 3),
                          "end": round(float(w.get("end", 0.0)), 3)})
        for s in ts.get("segment", []) or []:
            segments.append({"start": round(float(s.get("start", 0.0)), 3), "end": round(float(s.get("end", 0.0)), 3),
                             "text": s.get("segment", "")})
        return {"text": text or "", "words": words, "segments": segments}

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        if sr != 16000:
            raise AppError(f"Parakeet expects 16 kHz audio, got {sr} Hz (resample first)", code="bad_sample_rate")
        self.ensure_loaded(options.device)
        chunk_s = get_settings().parakeet_chunk_seconds
        duration = len(audio) / sr
        t0 = time.perf_counter()
        with self._lock:
            if duration <= chunk_s * 1.2:
                res = self._hyp_to_dict(self._decode([audio.astype(np.float32)], options)[0])
                text, words, segments = res["text"], res["words"], res["segments"]
            else:
                plan = plan_vad(audio, sr, target_s=chunk_s)
                results: list[tuple[Chunk, dict]] = []
                bs = max(1, options.batch_size)
                for i in range(0, len(plan), bs):
                    if cancel:
                        cancel.raise_if_cancelled()
                    group = plan[i:i + bs]
                    clips = [audio[int(c.start_s * sr):int(c.end_s * sr)].astype(np.float32) for c in group]
                    hyps = self._decode(clips, options)
                    results.extend((c, self._hyp_to_dict(h)) for c, h in zip(group, hyps))
                text, words, segments = merge_chunk_words(results)
        if self._device == "cuda":
            import torch
            torch.cuda.synchronize()
        return STTResult(text=text, words=words, segments=segments, model=self.model_name, device=self._device,
                         inference_s=time.perf_counter() - t0,
                         usage={"api_calls": 0, "audio_seconds": round(duration, 3), "precision":
                                options.precision if self._device == "cuda" else "fp32"})
