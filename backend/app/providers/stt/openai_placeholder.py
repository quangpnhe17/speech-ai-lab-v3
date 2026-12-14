"""OpenAI Speech-to-Text placeholder provider.

Allows configuring and storing an OpenAI API key via the Connections system as a placeholder
for future OpenAI Whisper / GPT-4o Transcribe integration.
"""
from __future__ import annotations

import numpy as np

from app.core.errors import ProviderUnavailableError
from app.providers.stt.base import Capabilities, CancelToken, STTOptions, STTProvider, STTResult


class OpenAIPlaceholderProvider(STTProvider):
    id = "openai-placeholder"
    name = "OpenAI STT (Placeholder)"
    vendor = "OpenAI"
    provider_type = "cloud"
    model_name = "gpt-4o-transcribe"
    model_version = "placeholder"
    license = "OpenAI API Terms"
    docs_url = "https://platform.openai.com/docs/guides/speech-to-text"

    def __init__(self) -> None:
        self.capabilities = Capabilities(
            batch=True,
            native_streaming=False,
            buffered_streaming=False,
            timestamps=False,
            word_timestamps=False,
            punctuation=True,
            cpu=False,
            gpu=False,
            notes="Placeholder cho OpenAI API Key — chưa kích hoạt gọi nhận diện.",
        )

    def is_configured(self) -> tuple[bool, str]:
        try:
            from app.services.connections import get_active_credentials
            creds = get_active_credentials("openai")
            if creds and creds.get("api_key"):
                return False, "Đã lưu OpenAI API Key (Placeholder — chưa kích hoạt nhận diện)."
        except Exception:  # noqa: BLE001
            pass
        return False, "Placeholder: Chưa cấu hình OpenAI API Key."

    def transcribe(
        self,
        audio: np.ndarray,
        sr: int,
        options: STTOptions,
        cancel: CancelToken | None = None,
    ) -> STTResult:
        raise ProviderUnavailableError(
            "OpenAI STT hiện là placeholder để lưu API Key, chưa hỗ trợ chạy nhận diện."
        )
