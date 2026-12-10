from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter
from fastapi.responses import PlainTextResponse, Response

from app.benchmark.accuracy import full_evaluation
from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.jobs.manager import manager
from app.monitoring.system import ResourceSampler
from app.providers.registry import get_stt
from app.providers.stt.base import STTOptions
from app.schemas.api import TranscriptionCreate
from app.services import cost as cost_svc
from app.services.transcription import ChunkingConfig, run_transcription, save_transcription, validate_and_normalize
from app.storage import store
from app.audio.preprocess import PreprocessConfig
from app.transcript.processing import PostprocessConfig

router = APIRouter(prefix="/api/transcriptions", tags=["transcription"])


def require_cloud_consent(provider_type: str, confirmed: bool) -> None:
    if provider_type == "cloud":
        if not get_settings().allow_cloud:
            raise AppError("Cloud providers disabled (ALLOW_CLOUD=false)", code="cloud_disabled", status_code=403)
        if not confirmed:
            raise AppError("This sends audio/text to an external cloud service and may incur cost. "
                           "Set confirm_cloud=true to proceed.", code="cloud_confirmation_required", status_code=412)


def resolve_source_wav(source) -> tuple[dict, "Path"]:
    from pathlib import Path  # noqa: F401
    if source.type == "upload":
        d = store.entity_dir("uploads", source.id)
        meta = store.read_json(d / "metadata.json")
        _, wav, _ = validate_and_normalize(d / meta["stored_name"], d)
        return {"type": "upload", "id": source.id, "name": meta["filename"]}, wav
    if source.type == "recording":
        d = store.entity_dir("recordings", source.id)
        wav = d / "original.wav"
        if not wav.exists():
            raise AppError("Recording not finalized", code="not_ready", status_code=409)
        return {"type": "recording", "id": source.id, "name": store.read_json(d / "metadata.json", {}).get("name")}, wav
    if source.type == "dataset":
        from app.services.datasets import load_manifest
        items = load_manifest(source.name)
        it = items[0] if not source.id else next((i for i in items if i["id"] == source.id), None)
        if not it:
            raise NotFoundError("dataset item not found")
        from pathlib import Path
        return {"type": "dataset", "name": source.name, "id": it["id"], "reference": it.get("text")}, Path(it["audio_filepath"])
    raise AppError("invalid source")


@router.post("", summary="Start a file transcription job")
async def create(body: TranscriptionCreate):
    provider = get_stt(body.provider)
    ok, reason = provider.is_configured()
    if not ok:
        raise AppError(f"Provider {provider.id} not configured: {reason}", code="provider_not_configured", status_code=412)
    require_cloud_consent(provider.provider_type, body.confirm_cloud)
    source, wav = await asyncio.to_thread(resolve_source_wav, body.source)
    opts = STTOptions(device=body.device, precision=body.precision, batch_size=body.batch_size, model=body.model,
                      diarization=body.diarization, max_speakers=body.max_speakers, extra=body.extra)
    ch = ChunkingConfig(**body.chunking.model_dump())
    pre_cfg = PreprocessConfig(**body.preprocessing.model_dump())
    post_cfg = PostprocessConfig(**body.postprocessing.model_dump())
    reference = body.reference_text or source.get("reference")

    def task(job):
        def progress(done, total, seg):
            job.report(done, total, f"chunk {done}/{total}", last_segment=seg)
        with ResourceSampler() as sampler:
            res, m = run_transcription(provider, wav, opts, ch, job.cancel, progress, pre_cfg, post_cfg)
        cost = cost_svc.estimate_request_cost(provider.id, res.usage, model=res.model)
        meta = save_transcription(job.id, source=source, provider=provider, options=opts, chunk_cfg=ch, result=res,
                                  metrics=m, resources=sampler.summary(), cost=cost)
        if reference:
            store.write_json(store.entity_dir("transcriptions", job.id) / "evaluation.json",
                             {"reference": reference, **full_evaluation(reference, res.text)})
        return {"transcription_id": job.id, "text_preview": meta["text_preview"]}

    job = manager.submit("transcription", task, params={**body.model_dump(exclude={"reference_text"}), "source": source},
                         pool="local" if provider.provider_type == "local" else "cloud")
    return job.to_dict()


@router.get("", summary="List transcriptions")
async def list_all():
    return store.list_entities("transcriptions")


@router.get("/{tid}", summary="Job status (while running) or transcription metadata")
async def get(tid: str):
    store.validate_id(tid)
    try:
        job = manager.get(tid)
    except NotFoundError:
        job = None
    d = store.data_dir() / "transcriptions" / tid
    meta = store.read_json(d / "metadata.json")
    if not job and not meta:
        raise NotFoundError(f"transcription {tid} not found")
    return {"job": job, "metadata": meta}


@router.get("/{tid}/result", summary="Full result: transcript, segments, words, metrics, evaluation")
async def result(tid: str):
    d = store.entity_dir("transcriptions", tid)
    if not (d / "transcript.txt").exists():
        raise AppError("Result not ready", code="not_ready", status_code=409)
    return {"metadata": store.read_json(d / "metadata.json"), "text": (d / "transcript.txt").read_text("utf-8"),
            **store.read_json(d / "segments.json", {}), "metrics": store.read_json(d / "metrics.json"),
            "evaluation": store.read_json(d / "evaluation.json"),
            "raw_text": _read(d / "transcript_raw.txt"), "formatted_text": _read(d / "transcript_formatted.txt"),
            "pipeline": store.read_json(d / "pipeline.json")}


def _read(p):
    return p.read_text("utf-8") if p.exists() else None


@router.post("/{tid}/evaluate", summary="Compute WER/CER against a reference transcript")
async def evaluate(tid: str, body: dict):
    d = store.entity_dir("transcriptions", tid)
    ref = (body or {}).get("reference_text") or ""
    ev = {"reference": ref, **full_evaluation(ref, (d / "transcript.txt").read_text("utf-8"))}
    store.write_json(d / "evaluation.json", ev)
    return ev


@router.get("/{tid}/export", summary="Export as txt | json | srt")
async def export(tid: str, format: str = "txt"):
    d = store.entity_dir("transcriptions", tid)
    text = (d / "transcript.txt").read_text("utf-8")
    segs = store.read_json(d / "segments.json", {}).get("segments", [])
    if format == "formatted":
        ft = _read(d / "transcript_formatted.txt") or text
        return PlainTextResponse(ft, headers={"Content-Disposition": f'attachment; filename="{tid}_formatted.txt"'})
    if format == "txt":
        return PlainTextResponse(text, headers={"Content-Disposition": f'attachment; filename="{tid}.txt"'})
    if format == "json":
        payload = {"metadata": store.read_json(d / "metadata.json"), "text": text, **store.read_json(d / "segments.json", {}),
                   "metrics": store.read_json(d / "metrics.json"), "evaluation": store.read_json(d / "evaluation.json")}
        return Response(json.dumps(payload, ensure_ascii=False, indent=2), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{tid}.json"'})
    if format == "srt":
        def ts(x):
            h, r = divmod(x, 3600)
            m, s = divmod(r, 60)
            return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
        body = "\n".join(f"{i + 1}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n" for i, s in enumerate(segs))
        return PlainTextResponse(body, headers={"Content-Disposition": f'attachment; filename="{tid}.srt"'})
    raise AppError("format must be txt | json | srt")


@router.post("/{tid}/cancel")
async def cancel(tid: str):
    return manager.cancel(tid)


@router.delete("/{tid}")
async def delete(tid: str):
    await asyncio.to_thread(store.delete_entity, "transcriptions", tid)
    return {"deleted": tid}
