from __future__ import annotations

import asyncio

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.errors import AppError, NotFoundError
from app.jobs.manager import manager
from app.providers import registry
from app.providers.summarization.summarizers import SUMMARIZERS
from app.providers.tts import polly

router = APIRouter(prefix="/api", tags=["models"])


class LoadBody(BaseModel):
    device: str = "cpu"


def _model(model_id: str):
    for m in registry.local_models():
        if m.id == model_id:
            return m
    try:
        return registry.get_stt(model_id)
    except NotFoundError:
        raise NotFoundError(f"model {model_id} not found")


def _entry(p) -> dict:
    d = p.describe()
    d["status"] = p.status()
    d.setdefault("kind", "stt")
    return d


@router.get("/models", summary="All providers/models with capabilities and live status")
async def list_models():
    out = [await asyncio.to_thread(_entry, p) for p in registry.stt_providers().values()]
    from app.core.config import get_settings
    if not get_settings().enable_deferred_features:
        return out  # V3: diarization / summarization / TTS are deferred and not listed
    out.append(await asyncio.to_thread(_entry, registry.sortformer()))
    pa = registry.pyannote()
    out.append({**pa.describe(), "status": {"configured": pa.is_configured()[0], "reason": pa.is_configured()[1],
                                            "loaded": pa._pipe is not None}})
    for sid, s in SUMMARIZERS.items():
        ok, reason = s.is_configured()
        out.append({"id": f"summary-{sid}", "name": s.name, "kind": "summarization", "type": "cloud", "configured": ok,
                    "configured_reason": reason, "status": {"configured": ok, "reason": reason}})
    ok, reason = polly.is_configured()
    out.append({"id": "polly", "name": "Amazon Polly", "kind": "tts", "type": "cloud", "configured": ok,
                "configured_reason": reason, "status": {"configured": ok, "reason": reason},
                "notes": "Vietnamese (vi-VN) is NOT supported by Polly (verified 2026-12-09)."})
    return out


def _local(model_id: str):
    m = _model(model_id)
    if getattr(m, "provider_type", "cloud") != "local" or not hasattr(m, "load"):
        raise AppError(f"{model_id} is a cloud provider: nothing to download/load", code="not_local")
    return m


async def _run_local(fn, *args):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(manager.local_pool, fn, *args)


@router.post("/models/{model_id}/download", summary="Download local model weights into the cache (job)")
async def download(model_id: str):
    m = _local(model_id)
    job = manager.submit("model_download", lambda j: m.download(), params={"model": model_id}, pool="cloud")
    return job.to_dict()


@router.post("/models/{model_id}/load", summary="Load model into memory on a device")
async def load(model_id: str, body: LoadBody):
    m = _local(model_id)
    return {"result": await _run_local(m.load, body.device), "status": m.status()}


@router.post("/models/{model_id}/unload")
async def unload(model_id: str):
    m = _local(model_id)
    return {"result": await _run_local(m.unload), "status": m.status()}


@router.post("/models/{model_id}/reload")
async def reload(model_id: str, body: LoadBody):
    m = _local(model_id)
    await _run_local(m.unload)
    return {"result": await _run_local(m.load, body.device), "status": m.status()}


@router.post("/models/{model_id}/health-check", summary="Config/connectivity check (never runs paid inference)")
async def health_check(model_id: str):
    if model_id.startswith("summary-"):
        s = SUMMARIZERS.get(model_id.removeprefix("summary-"))
        if not s:
            raise NotFoundError(model_id)
        ok, reason = s.is_configured()
        return {"ok": ok, "detail": reason}
    if model_id == "polly":
        ok, reason = polly.is_configured()
        if ok:
            try:
                n = len(await asyncio.to_thread(polly.list_voices))
                return {"ok": True, "detail": f"{n} voices available"}
            except Exception as e:  # noqa: BLE001
                return {"ok": False, "detail": str(e)[:300]}
        return {"ok": False, "detail": reason}
    if model_id == "pyannote":
        ok, reason = registry.pyannote().is_configured()
        return {"ok": ok, "detail": reason}
    m = _model(model_id)
    return await asyncio.to_thread(m.health_check)
