"""pyannote.audio diarization (optional).

Not installed by default: pyannote.audio 4.x needs torch>=2.8 and torchcodec (on Windows torchcodec
needs a *shared* FFmpeg build; with torch 2.8 pin torchcodec==0.7.*). We pass an in-memory waveform
dict, which bypasses torchcodec decoding.

Gated model: open https://huggingface.co/pyannote/speaker-diarization-community-1 while logged in,
accept the conditions, create a read token at https://huggingface.co/settings/tokens and set HF_TOKEN
in backend/.env. Telemetry is disabled via PYANNOTE_METRICS_ENABLED=0.
"""
from __future__ import annotations

import importlib.util
import os
import threading
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError, ProviderNotConfiguredError


class PyannoteDiarizer:
    id = "pyannote"
    name = "pyannote.audio speaker-diarization-community-1"
    provider_type = "local"
    license = "MIT (library) / CC-BY-4.0 (community-1 pipeline, gated)"
    docs_url = "https://huggingface.co/pyannote/speaker-diarization-community-1"

    def __init__(self) -> None:
        self.model_name = os.environ.get("PYANNOTE_PIPELINE", "pyannote/speaker-diarization-community-1")
        self._pipe = None
        self._device = None
        self._lock = threading.RLock()

    def is_configured(self) -> tuple[bool, str]:
        if importlib.util.find_spec("pyannote.audio") is None:
            return False, "pyannote.audio not installed (optional; see docs/AI_MODEL_RESEARCH.md)"
        if not get_settings().hf_token:
            return False, "HF_TOKEN not set (gated model: accept conditions on Hugging Face first)"
        return True, "installed, HF token present"

    def describe(self) -> dict:
        ok, reason = self.is_configured()
        return {"id": self.id, "name": self.name, "type": "local", "kind": "diarization", "configured": ok,
                "configured_reason": reason, "license": self.license, "docs_url": self.docs_url,
                "model_name": self.model_name}

    def diarize(self, wav_path: Path, device: str = "cpu", num_speakers: int | None = None,
                max_speakers: int | None = None) -> dict:
        ok, reason = self.is_configured()
        if not ok:
            raise ProviderNotConfiguredError(reason)
        os.environ.setdefault("PYANNOTE_METRICS_ENABLED", "0")
        import torch
        import soundfile as sf
        with self._lock:
            if self._pipe is None:
                from pyannote.audio import Pipeline
                try:
                    self._pipe = Pipeline.from_pretrained(self.model_name, token=get_settings().hf_token)
                except Exception as e:
                    raise AppError(f"pyannote pipeline load failed (gated? token?): {e}", code="model_load_failed") from e
            dev = torch.device("cuda" if device in ("cuda", "gpu") and torch.cuda.is_available() else "cpu")
            self._pipe.to(dev)
            data, sr = sf.read(str(wav_path), dtype="float32", always_2d=True)
            wav = torch.from_numpy(data.T.mean(axis=0, keepdims=True))
            t0 = time.perf_counter()
            kw = {}
            if num_speakers:
                kw["num_speakers"] = num_speakers
            if max_speakers:
                kw["max_speakers"] = max_speakers
            out = self._pipe({"waveform": wav, "sample_rate": sr}, **kw)
            ann = getattr(out, "exclusive_speaker_diarization", None) or getattr(out, "speaker_diarization", out)
            turns = [{"start": round(t.start, 3), "end": round(t.end, 3), "speaker": str(s)}
                     for t, s in ann] if hasattr(ann, "__iter__") else []
            if not turns and hasattr(ann, "itertracks"):
                turns = [{"start": round(t.start, 3), "end": round(t.end, 3), "speaker": str(s)}
                         for t, _, s in ann.itertracks(yield_label=True)]
        return {"turns": sorted(turns, key=lambda t: t["start"]), "engine": self.id, "model": self.model_name,
                "device": str(dev), "processing_s": round(time.perf_counter() - t0, 3)}
