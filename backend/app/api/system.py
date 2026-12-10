from __future__ import annotations

import asyncio

from fastapi import APIRouter

from app.core.config import get_settings
from app.monitoring.system import resources_snapshot, system_info
from app.schemas.api import CostScenario, RuntimeSettings
from app.services import cost as cost_svc
from app.storage import store

router = APIRouter(prefix="/api", tags=["system"])


def _settings_path():
    return store.data_dir() / "settings.json"


def load_runtime_settings() -> RuntimeSettings:
    data = store.read_json(_settings_path(), {}) or {}
    rs = RuntimeSettings(**{**data})
    if not rs.aws_region:
        rs.aws_region = get_settings().aws_region
    return rs


@router.get("/health", summary="Liveness + configuration overview (no secrets)")
async def health():
    from app.providers.registry import stt_providers
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "time": store.now_iso(),
            "ffmpeg": bool(s.ffmpeg_path), "data_dir": str(s.data_dir),
            "providers": {pid: p.is_configured()[0] for pid, p in stt_providers().items()},
            "cloud": {"gemini_key": bool(s.gemini_api_key), "aws_region": s.aws_region,
                      "aws_s3_bucket": bool(s.aws_s3_bucket)},
            "features": {"deferred": s.enable_deferred_features, "silero_vad": _silero()},
            "version": "v3"}


def _silero():
    from app.audio.vad import silero_available, silero_version
    return {"available": silero_available(), "version": silero_version()}


@router.get("/system/info", summary="Hardware / OS / library versions")
async def info():
    return await asyncio.to_thread(system_info)


@router.get("/system/resources", summary="Current CPU / RAM / GPU usage")
async def resources():
    return await asyncio.to_thread(resources_snapshot)


@router.get("/system/storage", summary="Disk usage of the data directory")
async def storage():
    return await asyncio.to_thread(store.storage_usage)


@router.post("/system/storage/cleanup", summary="Delete entities older than N days")
async def cleanup(days: int, kinds: str = "recordings,uploads,transcriptions,benchmarks,summaries,diarizations,tts"):
    out = {}
    for k in kinds.split(","):
        if k in store.KINDS and k != "jobs":
            out[k] = await asyncio.to_thread(store.cleanup_older_than, k, days)
    return {"deleted": out}


@router.get("/settings", response_model=RuntimeSettings)
async def get_runtime_settings():
    return load_runtime_settings()


@router.put("/settings", response_model=RuntimeSettings)
async def put_runtime_settings(body: RuntimeSettings):
    store.write_json(_settings_path(), body.model_dump())
    return body


@router.get("/settings/server", summary="Effective backend configuration (secrets reported only as set/unset)")
async def server_settings():
    s = get_settings()
    secret = {"gemini_api_key", "hf_token"}
    out = {}
    for k, v in s.model_dump().items():
        out[k] = ("set" if v else "unset") if k in secret else (str(v) if v is not None else None)
    return out


@router.get("/pricing", summary="Verified price catalog with sources and verification date")
async def pricing():
    return cost_svc.pricing_catalog()


@router.post("/cost/estimate", summary="Monthly cost comparison for a usage scenario")
async def estimate(body: CostScenario):
    return cost_svc.monthly_scenario(audio_hours_per_month=body.audio_hours_per_month,
                                     concurrent_recordings=body.concurrent_recordings,
                                     server_cost_per_month=body.server_cost_per_month,
                                     ops_cost_per_month=body.ops_cost_per_month,
                                     region=body.region or get_settings().aws_region,
                                     cloud_unit_prices=body.cloud_unit_prices, measured_rtf=body.measured_rtf,
                                     sessions_per_month=body.sessions_per_month)

