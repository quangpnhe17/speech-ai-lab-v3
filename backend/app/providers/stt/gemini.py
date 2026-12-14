"""Google Gemini (multimodal LLM) used as a Speech-to-Text engine.

This mirrors the Trí Đức Phase-1 approach (audio sent in ~10 s chunks to Gemini). The original
Phase-1 prompt / model were NOT available in this workspace, so the prompt below is a reconstruction
and results must be labelled "approximate baseline", not an exact replay of Phase 1.

Timestamps: Gemini does not return acoustic word timestamps. In chunked mode each chunk gets the
chunk's [start, end] (accurate to the chunk). Optional ``extra.llm_timestamps`` asks the model for
segment timestamps; those are LLM *estimates* and are flagged as such.
"""
from __future__ import annotations

import json
import logging
import random
import time
from pathlib import Path

import numpy as np

from app.audio.io import float_to_wav_bytes
from app.core.config import get_settings
from app.core.errors import AppError, ProviderNotConfiguredError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult

log = logging.getLogger(__name__)

BASELINE_PROMPT = (
    "Bạn là hệ thống chuyển giọng nói thành văn bản tiếng Việt. Hãy chép lại CHÍNH XÁC nội dung "
    "được nói trong đoạn audio, giữ nguyên từ ngữ (kể cả từ tiếng Anh xen kẽ), có dấu câu. "
    "Không tóm tắt, không giải thích, không thêm nội dung không có trong audio. "
    "Nếu audio không có lời nói, trả về chuỗi rỗng."
)
INLINE_LIMIT_BYTES = 19 * 1024 * 1024  # Gemini inline request limit is 20 MB total


def _resolve_gemini_key() -> str | None:
    try:
        from app.services.connections import get_active_credentials
        creds = get_active_credentials("google_ai")
        if creds and creds.get("api_key"):
            return str(creds["api_key"])
    except Exception:  # noqa: BLE001
        pass
    return get_settings().gemini_api_key


def _api_version(model: str | None) -> str | None:
    """The dedicated speech models (gemini-3.5-transcribe, gemini-transcribe-1) are served on v1beta only (v1 -> 404);
    other models keep the SDK default so existing behaviour is unchanged."""
    return "v1beta" if model and "transcribe" in model else None


def _client(model: str | None = None):
    s = get_settings()
    api_key = _resolve_gemini_key()
    if not api_key:
        raise ProviderNotConfiguredError("GEMINI_API_KEY is not set")
    from google import genai
    from google.genai import types
    opts = {"timeout": int(s.gemini_timeout_seconds * 1000)}
    if _api_version(model):
        opts["api_version"] = _api_version(model)
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(**opts))


def call_with_retry(fn, *, retries: int, what: str, cancel: CancelToken | None = None):
    """Bounded retry with exponential backoff + jitter for 429 / 5xx / timeouts only."""
    attempt = 0
    while True:
        try:
            return fn(), attempt
        except Exception as e:  # google.genai.errors.APIError carries .code
            code = getattr(e, "code", None) or getattr(e, "status_code", None)
            # transport-level drops (connection reset/aborted, server closed without a response) are transient
            # too: on this network they show up as RemoteProtocolError / ReadError / WinError 10053-10054
            transport = type(e).__name__ in ("RemoteProtocolError", "ReadError", "WriteError", "ConnectError",
                                             "ConnectionResetError", "ConnectionAbortedError", "ServerDisconnectedError") \
                or any(s in str(e) for s in ("10053", "10054", "Server disconnected", "Connection reset"))
            retryable = code in (408, 429, 500, 502, 503, 504) or "timed out" in str(e).lower() \
                or "timeout" in type(e).__name__.lower() or transport
            if not retryable or attempt >= retries or (cancel and cancel.cancelled):
                if code == 429:
                    raise AppError(f"{what}: rate limited (429) after {attempt} retries: {e}",
                                   code="rate_limited", status_code=429) from e
                raise AppError(f"{what} failed: {type(e).__name__}: {str(e)[:400]}", code="provider_error",
                               status_code=502) from e
            delay = min(30.0, (2 ** attempt) + random.random())
            log.warning("%s retry %s in %.1fs (%s)", what, attempt + 1, delay, e)
            time.sleep(delay)
            attempt += 1


def usage_from_response(resp) -> dict:
    u = getattr(resp, "usage_metadata", None)
    if not u:
        return {}
    out = {"input_tokens": getattr(u, "prompt_token_count", None),
           "output_tokens": getattr(u, "candidates_token_count", None),
           "thinking_tokens": getattr(u, "thoughts_token_count", None),
           "total_tokens": getattr(u, "total_token_count", None)}
    details = getattr(u, "prompt_tokens_details", None) or []
    for d in details:
        mod = str(getattr(d, "modality", "")).split(".")[-1].lower()
        out[f"input_{mod}_tokens"] = getattr(d, "token_count", None)
    return out


class GeminiProvider(STTProvider):
    id = "gemini"
    name = "Google Gemini (LLM transcription)"
    vendor = "Google"
    provider_type = "cloud"
    license = "Google Gemini API Terms"
    docs_url = "https://ai.google.dev/gemini-api/docs/audio"

    def __init__(self) -> None:
        self.model_name = get_settings().gemini_stt_model
        self.model_version = self.model_name
        self.capabilities = Capabilities(
            batch=True, native_streaming=False, buffered_streaming=True, timestamps=True, word_timestamps=False,
            punctuation=True, cpu=False, gpu=False,
            notes="Chunk-based requests (no streaming ASR API). Timestamps are chunk-level; "
                  "LLM-estimated segment timestamps optional. Output is generative: may paraphrase/hallucinate.",
        )

    def is_configured(self) -> tuple[bool, str]:
        try:
            import google.genai  # noqa: F401
        except ImportError:
            return False, "google-genai not installed"
        if not _resolve_gemini_key():
            return False, "GEMINI_API_KEY not set"
        return True, "API key present (not validated until health check)"

    def status(self) -> dict:
        ok, reason = self.is_configured()
        return {"configured": ok, "reason": reason, "loaded": None, "device": "cloud", "model": self.model_name}

    def health_check(self) -> dict:
        ok, reason = self.is_configured()
        if not ok:
            return {"ok": False, "detail": reason}
        try:
            m = _client().models.get(model=self.model_name)  # metadata call, no inference cost
            return {"ok": True, "detail": f"model available: {m.name}",
                    "input_token_limit": getattr(m, "input_token_limit", None),
                    "output_token_limit": getattr(m, "output_token_limit", None)}
        except Exception as e:
            return {"ok": False, "detail": f"{type(e).__name__}: {str(e)[:300]}"}

    def _config(self, json_mode: bool):
        from google.genai import types
        kwargs = dict(temperature=0.0)
        if json_mode:
            kwargs.update(response_mime_type="application/json", response_schema={
                "type": "OBJECT", "properties": {"segments": {"type": "ARRAY", "items": {
                    "type": "OBJECT", "properties": {"start": {"type": "NUMBER"}, "end": {"type": "NUMBER"},
                                                     "text": {"type": "STRING"}},
                    "required": ["start", "end", "text"]}}}, "required": ["segments"]})
        # Disable "thinking" for flash models where supported: transcription does not need it and it
        # adds latency + cost. Not every model accepts budget 0, so it is only set for 2.5 flash family.
        if "2.5-flash" in self.model_name:
            kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)
        return types.GenerateContentConfig(**kwargs)

    def _generate(self, parts, options: STTOptions, cancel: CancelToken | None, json_mode: bool):
        model = options.model or self.model_name
        client = _client(model)
        prompt = options.prompt or BASELINE_PROMPT
        if json_mode:
            prompt += (" Trả về JSON gồm danh sách segments, mỗi segment có start, end (giây, ước lượng) "
                       "và text.")
        resp, retries = call_with_retry(
            lambda: client.models.generate_content(model=model, contents=[prompt, *parts],
                                                   config=self._config(json_mode)),
            retries=get_settings().gemini_max_retries, what="Gemini transcription", cancel=cancel)
        return resp, retries, model

    def transcribe(self, audio: np.ndarray, sr: int, options: STTOptions,
                   cancel: CancelToken | None = None) -> STTResult:
        from google.genai import types
        wav = float_to_wav_bytes(audio, sr)
        duration = len(audio) / sr
        if len(wav) > INLINE_LIMIT_BYTES:
            raise AppError("Audio too large for an inline Gemini request; use chunking or file mode",
                           code="payload_too_large", status_code=413)
        json_mode = bool(options.extra.get("llm_timestamps"))
        t0 = time.perf_counter()
        resp, retries, model = self._generate([types.Part.from_bytes(data=wav, mime_type="audio/wav")],
                                              options, cancel, json_mode)
        elapsed = time.perf_counter() - t0
        return self._to_result(resp, model, elapsed, duration, retries, json_mode)

    def transcribe_file(self, wav_path: Path, options: STTOptions,
                        cancel: CancelToken | None = None) -> STTResult | None:
        """Whole-file transcription via the Files API (for audio larger than the inline limit)."""
        import soundfile as sf
        duration = sf.info(str(wav_path)).duration
        client = _client(options.model or self.model_name)
        json_mode = bool(options.extra.get("llm_timestamps"))
        t0 = time.perf_counter()
        uploaded = client.files.upload(file=str(wav_path), config={"mime_type": "audio/wav"})
        try:
            resp, retries, model = self._generate([uploaded], options, cancel, json_mode)
        finally:
            try:
                client.files.delete(name=uploaded.name)
            except Exception:
                log.warning("could not delete Gemini file %s", uploaded.name)
        res = self._to_result(resp, model, time.perf_counter() - t0, duration, retries, json_mode)
        res.usage["api_calls"] = res.usage.get("api_calls", 1) + 2  # upload + delete
        return res

    @staticmethod
    def _to_result(resp, model: str, elapsed: float, duration: float, retries: int, json_mode: bool) -> STTResult:
        text = (getattr(resp, "text", None) or "").strip()
        segments: list[dict] = []
        if json_mode and text:
            try:
                data = json.loads(text)
                segments = [{"start": float(s["start"]), "end": float(s["end"]), "text": s["text"].strip(),
                             "timestamp_source": "llm_estimate"} for s in data.get("segments", [])]
                text = " ".join(s["text"] for s in segments)
            except (ValueError, KeyError, TypeError):
                segments = []
        usage = {"api_calls": 1 + retries, "retries": retries, "audio_seconds": round(duration, 3),
                 **usage_from_response(resp)}
        return STTResult(text=text, segments=segments, usage=usage, model=model, device="cloud", inference_s=elapsed)
