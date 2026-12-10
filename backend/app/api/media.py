"""Uploads and recordings."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, File, UploadFile, WebSocket
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from app.audio.ffmpeg import ALLOWED_EXTENSIONS
from app.core.config import get_settings
from app.core.errors import AppError
from app.recording.session import SESSIONS, _safe as _safe_id, handle_ws, recording_audio_path
from app.services.transcription import validate_and_normalize
from app.storage import store

router = APIRouter(tags=["media"])
MEDIA_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4", ".flac": "audio/flac",
               ".ogg": "audio/ogg", ".webm": "audio/webm", ".opus": "audio/ogg"}


# ------------------------------------------------------------------ uploads
@router.post("/api/uploads", tags=["uploads"], summary="Upload an audio file (MP3/WAV/M4A/FLAC/OGG)")
async def upload(file: UploadFile = File(...)):
    s = get_settings()
    name = store.safe_filename(file.filename or "audio")
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
                       code="unsupported_format", status_code=415)
    store.check_storage_quota()
    uid = store.new_id()
    d = store.entity_dir("uploads", uid, create=True)
    stored = f"original{ext}"
    size, limit = 0, s.max_upload_mb * 1024 * 1024
    try:
        with open(d / stored, "wb") as f:
            while chunk := await file.read(1 << 20):  # stream to disk, constant memory
                size += len(chunk)
                if size > limit:
                    raise AppError(f"File larger than MAX_UPLOAD_MB={s.max_upload_mb}", code="file_too_large",
                                   status_code=413)
                f.write(chunk)
        if size == 0:
            raise AppError("Empty file", code="invalid_audio")
        info, _, decode_s = await asyncio.to_thread(validate_and_normalize, d / stored, d)
    except Exception:
        await asyncio.to_thread(store.delete_entity, "uploads", uid)
        raise
    meta = {"id": uid, "created_at": store.now_iso(), "filename": name, "stored_name": stored, "ext": ext,
            "size_bytes": size, "audio": info, "normalized": {"file": "normalized_16k.wav", "sample_rate": 16000,
                                                              "channels": 1, "decode_s": round(decode_s, 3)}}
    store.write_json(d / "metadata.json", meta)
    return meta


@router.get("/api/uploads", tags=["uploads"])
async def list_uploads():
    return store.list_entities("uploads")


@router.get("/api/uploads/{upload_id}", tags=["uploads"])
async def get_upload(upload_id: str):
    return store.read_json(store.entity_dir("uploads", upload_id) / "metadata.json")


@router.get("/api/uploads/{upload_id}/audio", tags=["uploads"], summary="Original uploaded file")
async def upload_audio(upload_id: str, normalized: bool = False):
    d = store.entity_dir("uploads", upload_id)
    meta = store.read_json(d / "metadata.json")
    if normalized:
        return FileResponse(d / "normalized_16k.wav", media_type="audio/wav", filename=f"{upload_id}_16k.wav")
    return FileResponse(d / meta["stored_name"], media_type=MEDIA_TYPES.get(meta["ext"], "application/octet-stream"),
                        filename=meta["filename"])


@router.delete("/api/uploads/{upload_id}", tags=["uploads"])
async def delete_upload(upload_id: str):
    await asyncio.to_thread(store.delete_entity, "uploads", upload_id)
    return {"deleted": upload_id}


# ------------------------------------------------------------------ recordings
class RecordingCreate(BaseModel):
    name: str | None = None


@router.post("/api/recordings", tags=["recordings"], summary="Create a recording id; then stream via WS")
async def create_recording(body: RecordingCreate | None = None):
    store.check_storage_quota()
    rid = store.new_id()
    d = store.entity_dir("recordings", rid, create=True)
    meta = {"id": rid, "created_at": store.now_iso(), "status": "created",
            "name": (body.name if body and body.name else None) or f"Recording {store.now_iso()[:19]}",
            "ws_url": f"/ws/recordings/{rid}"}
    store.write_json(d / "metadata.json", meta)
    return meta


@router.get("/api/recordings", tags=["recordings"])
async def list_recordings():
    return store.list_entities("recordings")


@router.get("/api/recordings/{recording_id}", tags=["recordings"])
async def get_recording(recording_id: str):
    d = store.entity_dir("recordings", recording_id)
    meta = store.read_json(d / "metadata.json", {})
    meta["live"] = recording_id in SESSIONS
    meta["transcript"] = store.read_json(d / "transcript.json")
    return meta


@router.get("/api/recordings/{recording_id}/audio", tags=["recordings"], summary="Download/play the full WAV")
async def recording_audio(recording_id: str):
    return FileResponse(recording_audio_path(recording_id), media_type="audio/wav", filename=f"recording_{recording_id}.wav")


@router.get("/api/recordings/{recording_id}/transcript", tags=["recordings"], response_class=PlainTextResponse)
async def recording_transcript(recording_id: str, timestamps: bool = True):
    d = store.entity_dir("recordings", recording_id)
    data = store.read_json(d / "transcript.json", {"segments": []})
    if not timestamps:
        return " ".join(s["text"] for s in data["segments"] if s.get("text"))
    return "\n".join(f"[{_ts(s['start'])} - {_ts(s['end'])}] {s['text']}" for s in data["segments"] if s.get("text"))


class RecordingEvaluate(BaseModel):
    reference_text: str


@router.post("/api/recordings/{recording_id}/evaluate", tags=["recordings"],
             summary="WER/CER of every engine of a finished live session against a reference typed by a person")
async def evaluate_recording(recording_id: str, body: RecordingEvaluate):
    from app.benchmark.accuracy import full_evaluation
    if recording_id in SESSIONS:
        raise AppError("Recording is still live; stop it first", code="conflict", status_code=409)
    d = store.entity_dir("recordings", recording_id)
    meta = store.read_json(d / "metadata.json", {})
    ref = body.reference_text.strip()
    if not ref:
        raise AppError("Reference transcript is empty", code="invalid_request", status_code=400)
    out = {}
    for t in meta.get("targets") or []:
        summ = store.read_json(d / "targets" / _safe_id(t["id"]) / "summary.json", {})
        status = summ.get("status") or t.get("status")
        if status in ("ineligible",) or summ.get("transcript") is None:
            out[t["id"]] = {"available": False, "reason": f"engine did not run ({status})"}
            continue
        out[t["id"]] = full_evaluation(ref, summ.get("transcript") or "")
    result = {"recording_id": recording_id, "reference": ref, "created_at": store.now_iso(), "targets": out}
    store.write_json(d / "evaluation.json", result)
    return result


@router.delete("/api/recordings/{recording_id}", tags=["recordings"])
async def delete_recording(recording_id: str):
    if recording_id in SESSIONS:
        raise AppError("Recording is live; stop it first", code="conflict", status_code=409)
    await asyncio.to_thread(store.delete_entity, "recordings", recording_id)
    return {"deleted": recording_id}


@router.websocket("/ws/recordings/{recording_id}")
async def ws_recording(ws: WebSocket, recording_id: str):
    await handle_ws(ws, recording_id)


def _ts(x: float) -> str:
    m, s = divmod(x, 60)
    return f"{int(m):02d}:{s:05.2f}"
