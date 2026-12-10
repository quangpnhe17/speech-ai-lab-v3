"""NVIDIA Streaming Sortformer speaker diarization (NeMo, local).

Default model: nvidia/diar_streaming_sortformer_4spk-v2 (CC-BY-4.0, not gated, max 4 speakers,
supports long audio via streaming speaker cache). NeMo 2.6.2 ``diarize()`` takes file paths.
Output lines: "start end speaker_k". Speaker IDs are anonymous internal labels - no identification.
"""
from __future__ import annotations

import gc
import os
import threading
import time
from pathlib import Path

from app.core.errors import AppError

# Streaming presets (values in 80 ms frames) from the model card.
PRESETS = {
    "very_high_latency": dict(chunk_len=340, chunk_right_context=40, fifo_len=40, spkcache_update_period=300,
                              spkcache_len=188),
    "low_latency": dict(chunk_len=6, chunk_right_context=7, fifo_len=188, spkcache_update_period=144, spkcache_len=188),
}


class SortformerDiarizer:
    id = "sortformer"
    name = "NVIDIA Streaming Sortformer 4spk v2"
    provider_type = "local"
    license = "CC-BY-4.0"
    docs_url = "https://huggingface.co/nvidia/diar_streaming_sortformer_4spk-v2"

    def __init__(self) -> None:
        self.model_name = os.environ.get("SORTFORMER_MODEL", "nvidia/diar_streaming_sortformer_4spk-v2")
        self.model_version = self.model_name
        self._model = None
        self._device = None
        self._lock = threading.RLock()
        self._state = "not_loaded"
        self._error = None
        self.metrics: dict = {"load_s": None}
        self.capabilities = {"max_speakers": 4, "cpu": True, "gpu": True, "streaming": True}

    def describe(self) -> dict:
        ok, reason = self.is_configured()
        return {"id": self.id, "name": self.name, "vendor": "NVIDIA (self-hosted)", "type": "local",
                "kind": "diarization", "model_name": self.model_name, "model_version": self.model_version,
                "capabilities": self.capabilities, "configured": ok, "configured_reason": reason,
                "license": self.license, "docs_url": self.docs_url}

    def is_configured(self) -> tuple[bool, str]:
        import importlib.util
        if importlib.util.find_spec("nemo") is None:
            return False, "nemo_toolkit not installed"
        return True, "NeMo installed (model downloads from Hugging Face on first load)"

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "state": self._state, "loaded": self._model is not None,
                "device": self._device, "downloaded": None, "error": self._error, "metrics": self.metrics}

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        return {"ok": ok, "detail": reason, "loaded": self._model is not None}

    def download(self) -> dict:
        from huggingface_hub import snapshot_download
        t0 = time.perf_counter()
        snapshot_download(self.model_name)
        return {"download_s": round(time.perf_counter() - t0, 2)}

    def load(self, device: str = "cpu") -> dict:
        import torch
        device = "cuda" if device in ("cuda", "gpu") and torch.cuda.is_available() else "cpu"
        with self._lock:
            if self._model is not None and self._device == device:
                return {"already_loaded": True, "device": device}
            if device == "cuda":
                from app.providers.registry import make_room_on_gpu
                self.metrics["evicted"] = make_room_on_gpu(self)
            self._state = "loading"
            t0 = time.perf_counter()
            try:
                from nemo.collections.asr.models import SortformerEncLabelModel
                m = SortformerEncLabelModel.from_pretrained(self.model_name, map_location=device)
                m.eval()
                self._model, self._device, self._state = m.to(device), device, "loaded"
            except Exception as e:
                self._state, self._error = "error", f"{type(e).__name__}: {e}"
                raise AppError(f"Sortformer load failed: {self._error}", code="model_load_failed", status_code=500) from e
            self.metrics["load_s"] = round(time.perf_counter() - t0, 2)
            return {"device": device, "load_s": self.metrics["load_s"]}

    def unload(self) -> dict:
        with self._lock:
            was = self._model is not None
            self._model, self._device, self._state = None, None, "not_loaded"
            gc.collect()
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            return {"unloaded": was}

    def diarize(self, wav_path: Path, device: str = "cpu", preset: str = "very_high_latency") -> dict:
        if self._model is None or (device and self._device != ("cuda" if device in ("cuda", "gpu") else "cpu")):
            self.load(device)
        t0 = time.perf_counter()
        with self._lock:
            mods = self._model.sortformer_modules
            for k, v in PRESETS.get(preset, PRESETS["very_high_latency"]).items():
                setattr(mods, k, v)
            import torch
            with torch.inference_mode():
                out = self._model.diarize(audio=[str(wav_path)], batch_size=1)
        lines = out[0] if out and isinstance(out[0], list) else out
        turns = []
        for line in lines:
            parts = str(line).split()
            if len(parts) >= 3:
                turns.append({"start": round(float(parts[0]), 3), "end": round(float(parts[1]), 3), "speaker": parts[2]})
        turns.sort(key=lambda t: t["start"])
        return {"turns": turns, "engine": self.id, "model": self.model_name, "device": self._device, "preset": preset,
                "processing_s": round(time.perf_counter() - t0, 3)}
