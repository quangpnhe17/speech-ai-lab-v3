"""Amazon Polly Text-to-Speech (experimental module, NOT part of the STT benchmark).

As verified on 2026-12-09 (https://docs.aws.amazon.com/polly/latest/dg/supported-languages.html),
Polly does NOT support Vietnamese (vi-VN). Voices are listed live with DescribeVoices so the UI only
offers languages/voices that actually exist in the selected region.
"""
from __future__ import annotations

import time

from app.core.errors import AppError
from app.providers import aws_common

MAX_CHARS = 3000  # SynthesizeSpeech limit for plain text (billed characters)


def is_configured() -> tuple[bool, str]:
    return aws_common.credentials_status()


def list_voices(engine: str | None = None) -> list[dict]:
    kw = {"Engine": engine} if engine else {}
    voices, token = [], None
    pc = aws_common.client("polly")
    while True:
        r = pc.describe_voices(**kw, **({"NextToken": token} if token else {}))
        voices += r.get("Voices", [])
        token = r.get("NextToken")
        if not token:
            break
    return [{"id": v["Id"], "name": v["Name"], "language_code": v["LanguageCode"], "language_name": v["LanguageName"],
             "gender": v.get("Gender"), "engines": v.get("SupportedEngines", [])} for v in voices]


def synthesize(text: str, voice_id: str, engine: str = "standard", output_format: str = "mp3") -> tuple[bytes, dict]:
    if not text.strip():
        raise AppError("Text is empty", code="empty_text")
    if len(text) > MAX_CHARS:
        raise AppError(f"Text longer than {MAX_CHARS} characters", code="text_too_long")
    t0 = time.perf_counter()
    try:
        r = aws_common.client("polly").synthesize_speech(Text=text, VoiceId=voice_id, Engine=engine,
                                                         OutputFormat=output_format)
    except Exception as e:
        if type(e).__name__ in ("ProviderNotConfiguredError",):
            raise
        raise AppError(f"Polly failed: {type(e).__name__}: {str(e)[:300]}", code="provider_error", status_code=502) from e
    audio = r["AudioStream"].read()
    return audio, {"latency_s": round(time.perf_counter() - t0, 3), "characters": int(r.get("RequestCharacters", len(text))),
                   "engine": engine, "voice_id": voice_id, "content_type": r.get("ContentType")}
