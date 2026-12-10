"""Gemini Live API — native (true) streaming speech-to-text.

Unlike ``gemini.py`` (whole-clip ``generateContent`` requests on chunks = simulated streaming), this adapter
keeps ONE bidirectional Live session open and pushes 16 kHz PCM as it is captured. The service returns
``interim_input_transcription`` (low-latency hypothesis of the open utterance → partial) and
``input_transcription`` (finalised text when the speaker pauses / the turn completes → final).
Docs: https://ai.google.dev/gemini-api/docs/live-api/live-transcribe

Requirements: an API key/project with Live API access to a transcription-capable Live model
(``GEMINI_LIVE_MODEL``, default ``gemini-3.5-transcribe-live``). Keys without access get HTTP 404 on connect;
``health_check`` detects this without sending audio.

Timestamps: the Live API returns text only; segment start/end are derived from how much audio had been
sent when each final arrived (accurate to the streaming position, not acoustic word timing).
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable

import numpy as np

from app.core.config import get_settings
from app.core.errors import AppError, ProviderNotConfiguredError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult
from app.providers.stt.gemini import _resolve_gemini_key

log = logging.getLogger(__name__)

DEFAULT_LIVE_MODEL = "gemini-3.5-transcribe-live"
FRAME_SAMPLES = 1600  # 100 ms at 16 kHz, as recommended by the Live transcription docs
END_GRACE_S = 6.0  # wait for trailing finals after audio_stream_end


def _live_model(options: STTOptions | None = None) -> str:
    return (options.model if options and options.model else None) or getattr(
        get_settings(), "gemini_live_model", None) or DEFAULT_LIVE_MODEL


def _describe_connect_error(exc: Exception, model: str) -> str:
    msg = str(exc)
    if "404" in msg:
        return (f"API key không có quyền Gemini Live API cho model '{model}' (HTTP 404). "
                "Cần key/project được cấp quyền Live API, hoặc đổi Model ID trong 'Mô hình & kỹ thuật'.")
    if "401" in msg or "403" in msg:
        return f"API key bị từ chối khi mở phiên Gemini Live ({msg[:120]})."
    return f"Không mở được phiên Gemini Live: {type(exc).__name__}: {msg[:200]}"


class GeminiLiveStreamingSession:
    """Same interface as ``AwsStreamingSession``: ``start()``, ``send(pcm16 bytes)``, ``finish()``;
    events go to ``on_event(kind, {"start","end","text"})`` with kind "partial" | "final"."""

    def __init__(self, sr: int, on_event: Callable[[str, dict], Awaitable[None]] | None = None,
                 model: str | None = None, language: str = "vi") -> None:
        self.sr = sr
        self.on_event = on_event
        self.model = model or _live_model()
        self.language = language
        self._cm = None
        self._session = None
        self._reader: asyncio.Task | None = None
        self._sent_samples = 0
        self._last_final_end = 0.0
        self._finals: list[dict] = []
        self._closing = False

    @property
    def sent_seconds(self) -> float:
        return self._sent_samples / self.sr

    async def start(self) -> None:
        key = _resolve_gemini_key()
        if not key:
            raise ProviderNotConfiguredError("GEMINI_API_KEY is not set")
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=key)
        lang = "vi-VN" if self.language.startswith("vi") else self.language
        cfg = types.LiveConnectConfig(
            response_modalities=["TEXT"],
            input_audio_transcription=types.AudioTranscriptionConfig(language_codes=[lang]),
        )
        self._cm = client.aio.live.connect(model=self.model, config=cfg)
        try:
            self._session = await self._cm.__aenter__()
        except Exception as exc:  # noqa: BLE001
            self._cm = None
            raise AppError(_describe_connect_error(exc, self.model), code="provider_error", status_code=502) from exc
        self._reader = asyncio.create_task(self._read())

    async def send(self, pcm: bytes) -> None:
        if self._session is None:
            return
        from google.genai import types

        self._sent_samples += len(pcm) // 2
        await self._session.send_realtime_input(audio=types.Blob(data=pcm, mime_type=f"audio/pcm;rate={self.sr}"))

    async def finish(self) -> None:
        if self._session is None:
            return
        self._closing = True
        try:
            await self._session.send_realtime_input(audio_stream_end=True)
        except Exception:  # noqa: BLE001
            pass
        if self._reader is not None:
            try:
                await asyncio.wait_for(self._reader, timeout=END_GRACE_S)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                self._reader.cancel()
        try:
            await self._cm.__aexit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass
        self._session = self._cm = None

    async def _emit(self, kind: str, text: str) -> None:
        end = round(self.sent_seconds, 3)
        seg = {"start": round(self._last_final_end, 3), "end": end, "text": text.strip()}
        if kind == "final":
            self._last_final_end = end
            self._finals.append(seg)
        if self.on_event is not None:
            await self.on_event(kind, seg)

    async def _read(self) -> None:
        assert self._session is not None
        try:
            while True:
                got_any = False
                async for msg in self._session.receive():
                    got_any = True
                    sc = getattr(msg, "server_content", None)
                    if sc is None:
                        continue
                    interim = getattr(sc, "interim_input_transcription", None)
                    if interim is not None and (interim.text or "").strip():
                        await self._emit("partial", interim.text)
                    final = getattr(sc, "input_transcription", None)
                    if final is not None and (final.text or "").strip():
                        await self._emit("final", final.text)
                if self._closing and not got_any:
                    return
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            if not self._closing:
                log.warning("gemini live stream ended with error: %s", exc)
                raise

    def text(self) -> str:
        return " ".join(f["text"] for f in self._finals if f["text"])

    @property
    def finals(self) -> list[dict]:
        return list(self._finals)


class GeminiLiveProvider(STTProvider):
    id = "gemini-live"
    name = "Google Gemini Live (native streaming)"
    vendor = "Google"
    provider_type = "cloud"
    license = "Google Gemini API Terms"
    docs_url = "https://ai.google.dev/gemini-api/docs/live-api/live-transcribe"

    def __init__(self) -> None:
        self.model_name = _live_model()
        self.model_version = self.model_name
        self.capabilities = Capabilities(
            batch=True, native_streaming=True, buffered_streaming=False, timestamps=True, word_timestamps=False,
            punctuation=True, cpu=False, gpu=False,
            notes="True streaming via the Gemini Live API (one bidirectional session, 100 ms PCM frames). "
                  "Segment times = streaming position when each final arrived. Requires Live API access.",
        )

    def is_configured(self) -> tuple[bool, str]:
        try:
            import google.genai  # noqa: F401
        except ImportError:
            return False, "google-genai not installed"
        if not _resolve_gemini_key():
            return False, "GEMINI_API_KEY not set"
        return True, "API key present (Live API access verified only by health check / first session)"

    def health_check(self) -> dict:
        """Open and close a Live session WITHOUT sending audio (no inference cost) to verify model access."""
        ok, reason = self.is_configured()
        if not ok:
            return {"ok": False, "detail": reason}

        async def probe() -> None:
            s = GeminiLiveStreamingSession(16000, None, model=self.model_name)
            await s.start()
            s._closing = True
            if s._reader:
                s._reader.cancel()
            await s._cm.__aexit__(None, None, None)

        try:
            asyncio.run(probe())
            return {"ok": True, "detail": f"Live session opened ({self.model_name})"}
        except AppError as e:
            return {"ok": False, "detail": e.message}
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "detail": _describe_connect_error(e, self.model_name)}

    def open_stream(self, sr: int, on_event: Callable[[str, dict], Awaitable[None]],
                    options: STTOptions | None = None) -> GeminiLiveStreamingSession:
        """Used by the live recorder for native-streaming targets."""
        return GeminiLiveStreamingSession(sr, on_event, model=_live_model(options),
                                          language=(options.language if options else "vi"))

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        """File / benchmark path: stream the clip through a Live session (frames sent back-to-back, not paced)
        and collect the finals. Measures the service as a streaming engine, not a batch call."""
        pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
        model = _live_model(options)

        async def run() -> GeminiLiveStreamingSession:
            s = GeminiLiveStreamingSession(sr, None, model=model, language=options.language or "vi")
            await s.start()
            step = FRAME_SAMPLES * 2
            for i in range(0, len(pcm), step):
                if cancel is not None:
                    cancel.raise_if_cancelled()
                await s.send(pcm[i:i + step])
            await s.finish()
            return s

        t0 = time.perf_counter()
        s = asyncio.run(run())
        elapsed = time.perf_counter() - t0
        return STTResult(
            text=s.text(),
            segments=s.finals,
            usage={"api_calls": 1, "billed_seconds": round(len(audio) / sr, 3)},
            model=model,
            device="cloud",
            inference_s=round(elapsed, 3),
        )
