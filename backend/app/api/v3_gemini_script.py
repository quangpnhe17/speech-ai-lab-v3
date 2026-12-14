"""REST API for Gemini Script Studio (FFmpeg Clean + Silence Chunking + Structured JSON Output)."""
from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.services import gemini_script

router = APIRouter(prefix="/api/v3/gemini-script", tags=["v3-gemini-script"])


class PreprocessIn(BaseModel):
    audio_sample_id: str
    enable_ffmpeg: bool = True
    highpass_hz: int = Field(default=80, ge=0, le=500)
    lowpass_hz: int = Field(default=8000, ge=0, le=20000)
    dynaudnorm_f: int = Field(default=150, ge=10, le=1000)
    dynaudnorm_g: int = Field(default=15, ge=3, le=301)
    sample_rate: int = Field(default=24000, ge=8000, le=48000)
    bitrate_kbps: int = Field(default=64, ge=32, le=192)
    chunk_threshold_s: float = Field(default=900.0, ge=30.0, le=7200.0)
    target_chunk_s: float = Field(default=480.0, ge=30.0, le=1800.0)


class RunScriptIn(PreprocessIn):
    run_id: str | None = None
    model_id: str | None = None
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    context_hint: str = ""
    confirm_cloud: bool = False


@router.post("/preprocess")
async def preprocess_audio(body: PreprocessIn) -> dict[str, Any]:
    return await asyncio.to_thread(
        gemini_script.preprocess_audio,
        body.audio_sample_id,
        enable_ffmpeg=body.enable_ffmpeg,
        highpass_hz=body.highpass_hz,
        lowpass_hz=body.lowpass_hz,
        dynaudnorm_f=body.dynaudnorm_f,
        dynaudnorm_g=body.dynaudnorm_g,
        sample_rate=body.sample_rate,
        bitrate_kbps=body.bitrate_kbps,
        chunk_threshold_s=body.chunk_threshold_s,
        target_chunk_s=body.target_chunk_s,
    )


@router.post("/run")
async def run_script(body: RunScriptIn) -> dict[str, Any]:
    return await asyncio.to_thread(
        gemini_script.run_gemini_script,
        body.audio_sample_id,
        run_id=body.run_id,
        model_id=body.model_id,
        temperature=body.temperature,
        context_hint=body.context_hint,
        enable_ffmpeg=body.enable_ffmpeg,
        highpass_hz=body.highpass_hz,
        lowpass_hz=body.lowpass_hz,
        dynaudnorm_f=body.dynaudnorm_f,
        dynaudnorm_g=body.dynaudnorm_g,
        sample_rate=body.sample_rate,
        bitrate_kbps=body.bitrate_kbps,
        chunk_threshold_s=body.chunk_threshold_s,
        target_chunk_s=body.target_chunk_s,
    )


@router.get("/{run_id}/audio")
def stream_cleaned_audio(run_id: str):
    p = gemini_script.get_cleaned_audio_path(run_id)
    return FileResponse(p, media_type="audio/mpeg", filename=f"cleaned_{run_id[:8]}.mp3")
