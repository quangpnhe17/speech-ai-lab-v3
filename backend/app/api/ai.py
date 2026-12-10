"""Diarization, summarization, text-to-speech and jobs."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse

from app.api.transcriptions import require_cloud_consent, resolve_source_wav
from app.core.errors import AppError, NotFoundError
from app.jobs.manager import manager
from app.providers import registry
from app.providers.diarization.align import build_utterances, diarization_error_rate, format_utterances
from app.providers.stt.base import STTOptions
from app.providers.summarization.summarizers import SUMMARIZERS
from app.providers.tts import polly
from app.schemas.api import DiarizationCreate, SummaryCreate, TTSCreate
from app.services import cost as cost_svc
from app.services.transcription import ChunkingConfig, run_transcription
from app.storage import store

router = APIRouter(tags=["ai"])


# ------------------------------------------------------------------ diarization
@router.post("/api/diarizations", summary="Speaker diarization + alignment with ASR (job)")
async def create_diarization(body: DiarizationCreate):
    source, wav = await asyncio.to_thread(resolve_source_wav, body.source)
    asr = None
    if body.engine == "aws-transcribe":
        asr = registry.get_stt("aws-transcribe-batch")
        require_cloud_consent("cloud", body.confirm_cloud)
    elif body.engine == "pyannote":
        ok, reason = registry.pyannote().is_configured()
        if not ok:
            raise AppError(reason, code="provider_not_configured", status_code=412)
    if not body.transcription_id and body.engine != "aws-transcribe" and body.asr_provider:
        asr = registry.get_stt(body.asr_provider)
        require_cloud_consent(asr.provider_type, body.confirm_cloud)
    rttm = None
    if body.source.type == "dataset":
        from app.services.datasets import load_manifest
        it = next((i for i in load_manifest(body.source.name) if i["id"] == source["id"]), None)
        rttm = it.get("rttm") if it else None

    def task(job):
        did = job.id
        out = {"id": did, "created_at": store.now_iso(), "source": source, "engine": body.engine}
        words, segments = [], []
        if body.transcription_id:
            td = store.entity_dir("transcriptions", body.transcription_id)
            seg = store.read_json(td / "segments.json", {})
            words, segments = seg.get("words", []), seg.get("segments", [])
            out["asr"] = {"transcription_id": body.transcription_id}
        if body.engine == "aws-transcribe":
            job.report(0, 2, "Amazon Transcribe batch with speaker labels")
            res, m = run_transcription(asr, wav, STTOptions(diarization=True, max_speakers=body.max_speakers or 4),
                                       ChunkingConfig("full"), job.cancel)
            words, segments = res.words, res.segments
            turns = [{"start": s["start"], "end": s["end"], "speaker": s.get("speaker", "spk_?")} for s in res.segments]
            out["diarization"] = {"engine": "aws-transcribe", "processing_s": round(m.processing_s, 3)}
            out["asr"] = {"provider": asr.id, "processing_s": round(m.processing_s, 3),
                          "cost": cost_svc.estimate_request_cost(asr.id, res.usage)}
        else:
            if asr is not None and not words and not segments:
                job.report(0, 2, f"ASR with {asr.id}")
                res, m = run_transcription(asr, wav, STTOptions(device=body.device), ChunkingConfig("full"), job.cancel)
                words, segments = res.words, res.segments
                out["asr"] = {"provider": asr.id, "processing_s": round(m.processing_s, 3)}
            job.cancel.raise_if_cancelled()
            job.report(1, 2, f"diarization with {body.engine}")
            eng = registry.sortformer() if body.engine == "sortformer" else registry.pyannote()
            kw = {"max_speakers": body.max_speakers} if body.engine == "pyannote" else {}
            d = eng.diarize(wav, device=body.device, **kw)
            turns = d.pop("turns")
            out["diarization"] = d
        aligned = build_utterances(turns, words, segments)
        out.update(aligned)
        if rttm:
            out["evaluation"] = {"reference": "dataset rttm (approximate, from channel VAD)",
                                 **(diarization_error_rate(rttm, turns) or {"available": False})}
        dd = store.entity_dir("diarizations", did, create=True)
        store.write_json(dd / "result.json", out)
        store.write_text(dd / "transcript_by_speaker.txt", format_utterances(aligned["utterances"]))
        store.write_json(dd / "metadata.json", {"id": did, "created_at": out["created_at"], "source": source,
                                                "engine": body.engine, "speakers": aligned["speakers"],
                                                "utterances": len(aligned["utterances"])})
        job.report(2, 2, "done")
        return {"diarization_id": did}

    pool = "cloud" if body.engine == "aws-transcribe" else "local"
    return manager.submit("diarization", task, params=body.model_dump(), pool=pool).to_dict()


@router.get("/api/diarizations")
async def list_diarizations():
    return store.list_entities("diarizations")


@router.get("/api/diarizations/{did}")
async def get_diarization(did: str):
    return store.read_json(store.entity_dir("diarizations", did) / "result.json")


@router.get("/api/diarizations/{did}/export", response_class=PlainTextResponse)
async def export_diarization(did: str, show_speaker: bool = True):
    r = store.read_json(store.entity_dir("diarizations", did) / "result.json")
    return PlainTextResponse(format_utterances(r["utterances"], show_speaker),
                             headers={"Content-Disposition": f'attachment; filename="diarization_{did}.txt"'})


# ------------------------------------------------------------------ summaries
def _summary_input(body: SummaryCreate) -> tuple[str, dict]:
    if body.text:
        return body.text, {"type": "text"}
    if body.diarization_id:
        r = store.read_json(store.entity_dir("diarizations", body.diarization_id) / "result.json")
        return format_utterances(r["utterances"]), {"type": "diarization", "id": body.diarization_id}
    if body.transcription_id:
        d = store.entity_dir("transcriptions", body.transcription_id)
        return (d / "transcript.txt").read_text("utf-8"), {"type": "transcription", "id": body.transcription_id}
    if body.recording_id:
        d = store.entity_dir("recordings", body.recording_id)
        p = d / "transcript.txt"
        if not p.exists():
            raise AppError("Recording transcript not ready", code="not_ready", status_code=409)
        return p.read_text("utf-8"), {"type": "recording", "id": body.recording_id}
    raise AppError("Provide text, transcription_id, recording_id or diarization_id")


@router.post("/api/summaries", summary="Summarize a transcript (Gemini / Bedrock, structured output)")
async def create_summary(body: SummaryCreate):
    s = SUMMARIZERS[body.provider]
    ok, reason = s.is_configured()
    if not ok:
        raise AppError(f"{body.provider}: {reason}", code="provider_not_configured", status_code=412)
    require_cloud_consent("cloud", body.confirm_cloud)
    text, source = await asyncio.to_thread(_summary_input, body)

    def task(job):
        job.report(0, 1, f"summarizing with {body.provider}")
        r = s.summarize(text, model=body.model, max_direct_chars=body.max_direct_chars,
                        extra_instructions=body.extra_instructions)
        r["cost"] = cost_svc.estimate_request_cost("gemini" if body.provider == "gemini" else "bedrock", r["usage"],
                                                   model=r["model"])
        sid = job.id
        d = store.entity_dir("summaries", sid, create=True)
        rec = {"id": sid, "created_at": store.now_iso(), "source": source, "transcript_chars": len(text), **r}
        store.write_json(d / "result.json", rec)
        store.write_json(d / "metadata.json", {k: rec[k] for k in ("id", "created_at", "source", "provider", "model",
                                                                     "latency_s", "mode")})
        job.report(1, 1, "done")
        return {"summary_id": sid}

    return manager.submit("summary", task, params=body.model_dump(exclude={"text"}), pool="cloud").to_dict()


@router.get("/api/summaries")
async def list_summaries():
    return store.list_entities("summaries")


@router.get("/api/summaries/{sid}")
async def get_summary(sid: str):
    return store.read_json(store.entity_dir("summaries", sid) / "result.json")


# ------------------------------------------------------------------ TTS (Polly)
@router.get("/api/tts/voices", summary="Live list of Polly voices (DescribeVoices)")
async def voices(engine: str | None = None):
    ok, reason = polly.is_configured()
    if not ok:
        raise AppError(reason, code="provider_not_configured", status_code=412)
    v = await asyncio.to_thread(polly.list_voices, engine)
    return {"voices": v, "vietnamese_supported": any(x["language_code"].startswith("vi") for x in v)}


@router.post("/api/tts", summary="Synthesize speech with Amazon Polly")
async def tts(body: TTSCreate):
    require_cloud_consent("cloud", body.confirm_cloud)
    audio, info = await asyncio.to_thread(polly.synthesize, body.text, body.voice_id, body.engine, body.output_format)
    tid = store.new_id()
    d = store.entity_dir("tts", tid, create=True)
    ext = "mp3" if body.output_format == "mp3" else "ogg"
    (d / f"audio.{ext}").write_bytes(audio)
    meta = {"id": tid, "created_at": store.now_iso(), "text": body.text, **info, "file": f"audio.{ext}",
            "cost": cost_svc.estimate_request_cost("polly", {"engine": body.engine, "characters": info["characters"]})}
    store.write_json(d / "metadata.json", meta)
    return meta


@router.get("/api/tts")
async def list_tts():
    return store.list_entities("tts")


@router.get("/api/tts/{tid}/audio")
async def tts_audio(tid: str):
    d = store.entity_dir("tts", tid)
    meta = store.read_json(d / "metadata.json")
    return FileResponse(d / meta["file"], media_type=meta.get("content_type") or "audio/mpeg", filename=f"tts_{tid}.{meta['file'].split('.')[-1]}")


# ------------------------------------------------------------------ jobs
@router.get("/api/jobs/{job_id}", tags=["jobs"])
async def get_job(job_id: str):
    return manager.get(job_id)


@router.post("/api/jobs/{job_id}/cancel", tags=["jobs"])
async def cancel_job(job_id: str):
    return manager.cancel(job_id)


@router.websocket("/ws/jobs/{job_id}")
async def ws_job(ws: WebSocket, job_id: str):
    await ws.accept()
    try:
        q = manager.subscribe(job_id)
    except NotFoundError:
        try:
            await ws.send_json(manager.get(job_id))
        except NotFoundError:
            await ws.send_json({"error": {"code": "not_found", "message": "job not found"}})
        await ws.close()
        return
    try:
        await ws.send_json(manager.get(job_id))
        while True:
            data = await q.get()
            await ws.send_json(data)
            if data["status"] in ("completed", "failed", "cancelled"):
                break
    except WebSocketDisconnect:
        pass
    finally:
        manager.unsubscribe(job_id, q)
        try:
            await ws.close()
        except Exception:  # noqa: BLE001
            pass
