"""Speech-to-Text provider contract.

Providers do not all support the same features; each declares ``Capabilities`` and the pipeline
adapts (e.g. word-timestamp merging only when ``timestamps`` is True). ``transcribe`` is synchronous
and is always executed in a worker thread, never on the FastAPI event loop.
"""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Literal

import numpy as np

InferenceMode = Literal["batch", "chunked", "buffered_streaming", "native_streaming"]


@dataclass
class Capabilities:
    batch: bool = True
    native_streaming: bool = False
    buffered_streaming: bool = False
    timestamps: bool = False
    word_timestamps: bool = False
    diarization: bool = False
    punctuation: bool = False
    cpu: bool = False
    gpu: bool = False
    precisions: list[str] = field(default_factory=lambda: ["fp32"])
    max_request_seconds: float | None = None  # hard per-request audio limit, if any
    sample_rate: int = 16000
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class STTOptions:
    language: str = "vi"
    device: str | None = None  # "cpu" | "cuda" for local models
    precision: str = "fp32"
    batch_size: int = 1
    timestamps: bool = True
    diarization: bool = False
    max_speakers: int | None = None
    prompt: str | None = None  # LLM-based providers only
    model: str | None = None  # override model id (cloud)
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class STTResult:
    text: str
    words: list[dict] = field(default_factory=list)  # {"word","start","end"[,"speaker"]}
    segments: list[dict] = field(default_factory=list)  # {"start","end","text"[,"speaker"]}
    usage: dict[str, Any] = field(default_factory=dict)  # api_calls, input_tokens, output_tokens, billed_seconds
    model: str = ""
    device: str | None = None
    inference_s: float = 0.0
    raw: Any = None
    # set by the pipeline (not by providers): raw chunk outputs, raw/formatted text, applied configuration
    pipeline: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, include_raw: bool = False) -> dict:
        d = asdict(self)
        if not include_raw:
            d.pop("raw", None)
        return d


class CancelToken:
    def __init__(self) -> None:
        self._ev = threading.Event()

    def cancel(self) -> None:
        self._ev.set()

    @property
    def cancelled(self) -> bool:
        return self._ev.is_set()

    def raise_if_cancelled(self) -> None:
        if self._ev.is_set():
            from app.core.errors import CancelledError
            raise CancelledError("Operation cancelled")


class STTProvider(ABC):
    id: str
    name: str
    vendor: str
    provider_type: Literal["local", "cloud"]
    model_name: str
    model_version: str = ""
    capabilities: Capabilities
    license: str = ""
    docs_url: str = ""

    # ---- configuration / lifecycle
    @abstractmethod
    def is_configured(self) -> tuple[bool, str]:
        """Return (configured, reason). Local: dependencies importable. Cloud: credentials present."""

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "loaded": None, "device": None}

    def health_check(self) -> dict:
        """Cheap connectivity/config check. Must not run paid inference."""
        ok, reason = self.is_configured()
        return {"ok": ok, "detail": reason}

    # ---- inference
    @abstractmethod
    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        """Transcribe an in-memory mono float32 clip (one chunk)."""

    def transcribe_file(self, wav_path: Path, options: STTOptions,
                        cancel: CancelToken | None = None) -> STTResult | None:
        """Optional whole-file path (e.g. AWS batch job). Return None if not supported."""
        return None

    def describe(self) -> dict:
        ok, reason = self.is_configured()
        return {
            "id": self.id, "name": self.name, "vendor": self.vendor, "type": self.provider_type,
            "model_name": self.model_name, "model_version": self.model_version,
            "capabilities": self.capabilities.to_dict(), "configured": ok, "configured_reason": reason,
            "license": self.license, "docs_url": self.docs_url,
        }
