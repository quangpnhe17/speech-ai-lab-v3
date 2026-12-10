from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, Response

from app.api.transcriptions import require_cloud_consent
from app.benchmark import presets
from app.benchmark.runner import apply_reference, create_from_live, pipeline_label, run_analysis, run_benchmark
from app.core.errors import AppError
from app.jobs.manager import manager
from app.providers.registry import get_stt
from app.schemas.api import BenchmarkCreate, ReferenceIn
from pydantic import BaseModel
from app.storage import store

router = APIRouter(prefix="/api/benchmarks", tags=["benchmark"])


async def _start(body: BenchmarkCreate) -> dict:
    cloud = False
    for t in body.targets:
        p = get_stt(t.provider)
        ok, reason = p.is_configured()
        if not ok:
            raise AppError(f"Provider {p.id} not configured: {reason}", code="provider_not_configured", status_code=412)
        if t.device == "cuda" and not p.capabilities.gpu:
            raise AppError(f"{p.id}: GPU not available/supported", code="device_unavailable")
        cloud |= p.provider_type == "cloud"
    if cloud:
        require_cloud_consent("cloud", body.confirm_cloud)
    if body.source.type in ("upload", "recording") and not body.source.id:
        raise AppError("source.id required")
    if body.source.type == "dataset" and not body.source.name:
        raise AppError("source.name required for dataset")
    run_id = store.new_id()
    cfg = body.model_dump()
    d = store.entity_dir("benchmarks", run_id, create=True)
    store.write_json(d / "metadata.json", {"id": run_id, "created_at": store.now_iso(), "status": "queued",
                                           "name": body.name, "source": cfg["source"], "mode": body.mode,
                                           "targets": [pipeline_label(t.model_dump(), body.execution) for t in body.targets],
                                           "execution": body.execution,
                                           "repeats": body.repeats, "warmup_runs": body.warmup_runs})

    def task(job):
        meta = store.read_json(d / "metadata.json")
        meta["job_id"] = job.id
        store.write_json(d / "metadata.json", meta)
        return run_benchmark(job, run_id, cfg)

    # benchmarks run on the single local inference worker => they never overlap with each other or
    # with file transcriptions using local models (clean measurements)
    # replay runs the live pipeline on the event loop and only waits on this thread: it must not hold the single
    # local inference worker it needs for the engine calls -> I/O pool
    job = manager.submit("benchmark", task, params={"benchmark_id": run_id},
                         pool="cloud" if body.execution == "replay" else "local")
    meta = store.read_json(d / "metadata.json")
    meta["job_id"] = job.id
    store.write_json(d / "metadata.json", meta)
    return {"benchmark_id": run_id, "job": job.to_dict()}


@router.get("/presets", summary="Ready-made target sets (controlled experiments)")
async def list_presets():
    return presets.all_presets()


@router.get("/legacy-status", summary="Tri Duc Legacy Baseline availability (provenance, blockers)")
async def legacy_status():
    from app.legacy.triduc import legacy_status as ls
    return await asyncio.to_thread(ls)


class FromLiveIn(BaseModel):
    recording_id: str
    name: str | None = None
    reference_text: str | None = None


@router.post("/from-live", summary="Save a finished Live Benchmark session as a benchmark run (no re-inference)")
async def from_live(body: FromLiveIn):
    store.validate_id(body.recording_id)
    rid = await asyncio.to_thread(create_from_live, body.recording_id, body.name, body.reference_text)
    return {"benchmark_id": rid}


@router.post("", summary="Start a benchmark run")
async def create(body: BenchmarkCreate):
    return await _start(body)


@router.get("", summary="Benchmark history")
async def list_all():
    return store.list_entities("benchmarks")


@router.get("/{bid}", summary="Run metadata, live job status and results (when complete)")
async def get(bid: str):
    d = store.entity_dir("benchmarks", bid)
    meta = store.read_json(d / "metadata.json", {})
    job = None
    if meta.get("job_id"):
        try:
            job = manager.get(meta["job_id"])
        except Exception:  # noqa: BLE001
            job = None
    return {"metadata": meta, "job": job, "results": store.read_json(d / "results.json"),
            "configuration": store.read_json(d / "configuration.json"), "system_info": store.read_json(d / "system-info.json")}


@router.get("/{bid}/transcripts", summary="Per-target transcripts (first successful run per item) + references")
async def transcripts(bid: str):
    d = store.entity_dir("benchmarks", bid)
    cfg = store.read_json(d / "configuration.json", {}) or {}
    refs: dict = {}
    src = cfg.get("source") or {}
    if src.get("type") == "dataset":
        from app.services.datasets import load_manifest
        try:
            refs = {i["id"]: i.get("text") for i in load_manifest(src["name"])}
        except Exception:  # noqa: BLE001 - dataset deleted later
            refs = {}
    elif cfg.get("reference_text"):
        refs = {src.get("id"): cfg["reference_text"]}
    out = {}
    pdir = d / "providers"
    for p in pdir.iterdir() if pdir.exists() else []:
        runs = store.read_json(p / "runs.json", [])
        seen, items = set(), []
        for r in runs:
            if r.get("ok") and r["item"] not in seen:
                seen.add(r["item"])
                items.append({"item": r["item"], "text": r["text"], "segments": r.get("segments", []),
                              "raw_text": r.get("raw_text"), "formatted_text": r.get("formatted_text")})
        out[p.name] = items
    return {"references": refs, "targets": out}


@router.post("/{bid}/reference", summary="Score an existing run against a reference typed afterwards")
async def reference(bid: str, body: ReferenceIn):
    return await asyncio.to_thread(apply_reference, bid, body.reference_text, body.item)


@router.get("/{bid}/analysis", summary="Aligned error analysis for one target (and item)")
async def analysis(bid: str, key: str, item: str | None = None):
    return await asyncio.to_thread(run_analysis, bid, key, item)


@router.post("/{bid}/cancel")
async def cancel(bid: str):
    meta = store.read_json(store.entity_dir("benchmarks", bid) / "metadata.json", {})
    if not meta.get("job_id"):
        raise AppError("No job for this run", code="not_found", status_code=404)
    return manager.cancel(meta["job_id"])


class RerunIn(BaseModel):
    confirm_cloud: bool = False


@router.post("/{bid}/rerun", summary="Run again with the same configuration (original run is kept)")
async def rerun(bid: str, body: "RerunIn | None" = None):
    cfg = store.read_json(store.entity_dir("benchmarks", bid) / "configuration.json")
    if not cfg:
        raise AppError("configuration missing")
    cfg = {**cfg, "confirm_cloud": body.confirm_cloud if body else False}
    if cfg.get("execution") == "live":  # a microphone cannot be re-recorded: replay the saved audio instead
        cfg["execution"] = "replay"
        cfg["name"] = (cfg.get("name") or "live") + " (replay)"
    cfg.pop("mode", None) if cfg.get("execution") == "replay" else None
    return await _start(BenchmarkCreate(**{k: v for k, v in cfg.items() if k in BenchmarkCreate.model_fields}))


@router.get("/{bid}/report", summary="Download report: json | csv | md | txt")
async def report(bid: str, format: str = "md"):
    d = store.entity_dir("benchmarks", bid)
    files = {"json": ("results.json", "application/json"), "csv": ("metrics.csv", "text/csv"),
             "md": ("report.md", "text/markdown"), "txt": ("report.md", "text/plain")}
    if format not in files:
        raise AppError("format must be json | csv | md | txt")
    fn, mt = files[format]
    p = d / fn
    if not p.exists():
        raise AppError("Report not ready", code="not_ready", status_code=409)
    ext = "txt" if format == "txt" else fn.rsplit(".", 1)[1]
    return Response(p.read_bytes(), media_type=mt + "; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="benchmark_{bid}.{ext}"'})


@router.delete("/{bid}")
async def delete(bid: str):
    meta = store.read_json(store.entity_dir("benchmarks", bid) / "metadata.json", {})
    if meta.get("status") in ("queued", "running") and meta.get("job_id") in manager.jobs:
        raise AppError("Benchmark is running; cancel it first", code="conflict", status_code=409)
    await asyncio.to_thread(store.delete_entity, "benchmarks", bid)
    return {"deleted": bid}
