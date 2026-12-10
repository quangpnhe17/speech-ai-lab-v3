"""Microsoft Azure Speech-to-Text REST adapter (vi-VN).

Reads credentials dynamically from the encrypted V3 Connections store first,
falling back to environment variables ``AZURE_SPEECH_KEY`` and
``AZURE_SPEECH_REGION`` (or ``AZURE_SPEECH_ENDPOINT``).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

import numpy as np

from app.audio.io import float_to_wav_bytes
from app.core.errors import AppError, ProviderNotConfiguredError
from app.providers.stt.base import (
    Capabilities,
    CancelToken,
    STTOptions,
    STTProvider,
    STTResult,
)


def _resolve_azure_creds() -> tuple[str | None, str | None, str | None]:
    """Return (subscription_key, region, custom_endpoint) from DB connection or env."""
    try:
        from app.services.connections import get_active_credentials
        creds = get_active_credentials("azure")
        if creds:
            key = creds.get("api_key") or creds.get("subscription_key")
            region = creds.get("region")
            endpoint = creds.get("endpoint")
            if key and (region or endpoint):
                return key, region, endpoint
    except Exception:  # noqa: BLE001
        pass
    key = os.environ.get("AZURE_SPEECH_KEY")
    region = os.environ.get("AZURE_SPEECH_REGION")
    endpoint = os.environ.get("AZURE_SPEECH_ENDPOINT")
    return key, region, endpoint


class AzureSpeechProvider(STTProvider):
    id = "azure-speech"
    name = "Azure Speech"
    vendor = "Microsoft Azure"
    provider_type = "cloud"
    model_name = "azure-stt-vi-VN"
    model_version = "v1.0"
    license = "Commercial"
    docs_url = "https://learn.microsoft.com/en-us/azure/ai-services/speech-service/"
    capabilities = Capabilities(
        batch=True,
        native_streaming=False,
        buffered_streaming=True,
        timestamps=True,
        word_timestamps=True,
        diarization=False,
        punctuation=True,
        cpu=False,
        gpu=False,
        precisions=["cloud"],
        max_request_seconds=60.0,
        sample_rate=16000,
        notes="Microsoft Azure Speech-to-Text REST API (vi-VN).",
    )

    def is_configured(self) -> tuple[bool, str]:
        key, region, endpoint = _resolve_azure_creds()
        if key and (region or endpoint):
            return True, f"Azure Speech configured ({region or 'custom endpoint'})"
        return False, "Chưa cấu hình Azure Speech API Key và Region."

    def _stt_url(self, region: str | None, endpoint: str | None, language: str) -> str:
        lang = language if "-" in language else ("vi-VN" if language.lower().startswith("vi") else "en-US")
        if endpoint:
            base = endpoint.rstrip("/")
            if "/speech/recognition/" in base:
                return base
            return f"{base}/speech/recognition/conversation/cognitiveservices/v1?language={lang}&format=detailed"
        return (
            f"https://{region}.stt.speech.microsoft.com/speech/recognition/conversation/"
            f"cognitiveservices/v1?language={lang}&format=detailed"
        )

    def _token_url(self, region: str | None, endpoint: str | None) -> str:
        if endpoint:
            base = endpoint.rstrip("/")
            return f"{base}/sts/v1.0/issueToken"
        return f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken"

    def health_check(self) -> dict:
        key, region, endpoint = _resolve_azure_creds()
        if not key or not (region or endpoint):
            return {"ok": False, "detail": "Chưa cấu hình Azure Speech key và region."}
        url = self._token_url(region, endpoint)
        req = urllib.request.Request(
            url,
            data=b"",
            method="POST",
            headers={"Ocp-Apim-Subscription-Key": key, "Content-Length": "0"},
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status == 200:
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    return {"ok": True, "detail": f"Kết nối Azure Speech hợp lệ ({region or 'custom'}, {ms} ms)."}
                return {"ok": False, "detail": f"Azure trả về HTTP {resp.status}."}
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                return {"ok": False, "detail": "Xác thực thất bại (401/403): API Key hoặc Region không hợp lệ."}
            if exc.code == 429:
                return {"ok": False, "detail": "Vượt quá giới hạn quota Azure Speech (429)."}
            return {"ok": False, "detail": f"Lỗi HTTP từ Azure Speech ({exc.code})."}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "detail": f"Lỗi kết nối mạng tới Azure Speech: {type(exc).__name__}."}

    def transcribe(
        self,
        audio: np.ndarray,
        sr: int,
        options: STTOptions,
        cancel: CancelToken | None = None,
    ) -> STTResult:
        if cancel:
            cancel.raise_if_cancelled()
        key, region, endpoint = _resolve_azure_creds()
        if not key or not (region or endpoint):
            raise ProviderNotConfiguredError("Azure Speech chưa được cấu hình (cần API Key và Region).")

        url = self._stt_url(region, endpoint, options.language or "vi-VN")
        wav_bytes = float_to_wav_bytes(audio, sr)
        req = urllib.request.Request(
            url,
            data=wav_bytes,
            method="POST",
            headers={
                "Ocp-Apim-Subscription-Key": key,
                "Content-Type": f"audio/wav; codecs=audio/pcm; samplerate={sr}",
                "Accept": "application/json",
            },
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise AppError(
                f"Azure Speech HTTP {exc.code}: xác thực hoặc hạn mức không hợp lệ.",
                code="azure_error",
                status_code=502,
            ) from exc
        except Exception as exc:  # noqa: BLE001
            raise AppError(
                f"Azure Speech lỗi kết nối: {type(exc).__name__}",
                code="azure_network_error",
                status_code=502,
            ) from exc

        elapsed = time.perf_counter() - t0
        nbest: list[dict[str, Any]] = body.get("NBest") or []
        best = nbest[0] if nbest else {}
        text = (best.get("Display") or body.get("DisplayText") or "").strip()
        words: list[dict[str, Any]] = []
        for w in best.get("Words") or []:
            start_s = float(w.get("Offset", 0)) / 10_000_000.0
            dur_s = float(w.get("Duration", 0)) / 10_000_000.0
            words.append({"word": str(w.get("Word", "")), "start": start_s, "end": start_s + dur_s})
        offset_s = float(body.get("Offset", 0)) / 10_000_000.0
        dur_s = float(body.get("Duration", 0)) / 10_000_000.0
        segments = [{"start": offset_s, "end": offset_s + dur_s, "text": text}] if text else []
        return STTResult(
            text=text,
            words=words,
            segments=segments,
            usage={"api_calls": 1, "billed_seconds": float(len(audio) / max(sr, 1))},
            model=options.model or self.model_name,
            device="cloud",
            inference_s=elapsed,
        )
