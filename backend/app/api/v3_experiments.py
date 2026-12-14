"""V3 REST API for Recognition Experiments, Audio Samples, Alignment & Reference Verification (SCR-02, SCR-06.1)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.audio.ffmpeg import decode_to_wav, probe as probe_audio
from app.core.errors import BadRequestError, NotFoundError
from app.db.database import get_conn
from app.services import experiments
from app.storage import store

router = APIRouter(prefix="/api/v3", tags=["v3-experiments"])


class SolutionIn(BaseModel):
    model_id: str
    technique_ids: list[str] = Field(default_factory=list)
    params_override: dict[str, dict[str, Any]] = Field(default_factory=dict)


class RunExperimentIn(BaseModel):
    mode: str = "upload"  # live | upload | existing
    audio_sample_id: str
    solutions: list[SolutionIn]
    confirm_cloud: bool = False
    session_id: str | None = None


class SpeakersIn(BaseModel):
    confirm_cloud: bool = False  # Gemini runs only: lets Gemini separate speakers (a paid cloud call)
    run_id: str | None = None  # one run only; default: every successful run of the session


class ReferenceIn(BaseModel):
    text: str
    status: str = "verified"  # draft | unverified | verified
    origin: str = "manual"
    notes: str = ""
    session_id: str | None = None


class AudioMetadataPatch(BaseModel):
    content_type: str | None = None
    accent: str | None = None
    environment: str | None = None
    speaker_count: str | None = None
    speaking_rate: str | None = None
    topic: str | None = None
    source_label: str | None = None


class LiveRegisterIn(BaseModel):
    recording_id: str
    filename: str | None = None
    solutions: list[dict[str, Any]] = Field(default_factory=list)


@router.post("/audio/upload")
async def upload_audio_sample(
    file: UploadFile = File(...),
    content_type: str = Form("unknown"),
    accent: str = Form("unknown"),
    environment: str = Form("unknown"),
) -> dict[str, Any]:
    import asyncio

    from app.audio.ffmpeg import ALLOWED_EXTENSIONS
    from app.core.config import get_settings
    from app.services.transcription import validate_and_normalize

    if not file.filename:
        raise BadRequestError("Thiếu tên file âm thanh.")
    name = store.safe_filename(file.filename, "audio")
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequestError(f"Định dạng '{ext or '(không rõ)'}' chưa được hỗ trợ. "
                              "Hỗ trợ: WAV, MP3, M4A, FLAC, OGG, OPUS, WEBM.")
    store.check_storage_quota()
    s = get_settings()
    uid = store.new_id()
    udir = store.entity_dir("uploads", uid, create=True)
    orig_path = udir / f"original{ext}"
    size, limit = 0, s.max_upload_mb * 1024 * 1024
    try:
        with open(orig_path, "wb") as f:
            while chunk := await file.read(1 << 20):  # stream to disk: constant memory for large files
                size += len(chunk)
                if size > limit:
                    raise BadRequestError(f"File vượt quá giới hạn {s.max_upload_mb} MB.")
                f.write(chunk)
        if size == 0:
            raise BadRequestError("File âm thanh rỗng.")
        # probe + duration limit + decode once to 16 kHz mono WAV (same path as the V2 uploader)
        info, norm_path, _ = await asyncio.to_thread(validate_and_normalize, orig_path, udir)
    except Exception:
        await asyncio.to_thread(store.delete_entity, "uploads", uid)  # never leave half-written uploads
        raise
    sample = experiments.register_audio_sample(
        source_type="upload",
        source_ref_id=uid,
        filename=name,
        original_path=str(orig_path),
        normalized_path=str(norm_path),
        duration_s=float(info.get("duration_s") or 0.0),
        sample_rate=int(info.get("sample_rate") or 16000),
        channels=int(info.get("channels") or 1),
        fmt=ext.lstrip("."),
        content_type=content_type,
        accent=accent,
        environment=environment,
        source_label="Tải lên trực tiếp",
    )
    return sample


@router.post("/audio/from-recording")
def register_from_recording(body: LiveRegisterIn) -> dict[str, Any]:
    """Register a finalized live recording as a V3 AudioSample & ExperimentSession."""
    rec_dir = store.entity_dir("recordings", body.recording_id)
    wav_path = rec_dir / "original.wav"
    if not wav_path.exists():
        raise NotFoundError(f"Không tìm thấy bản ghi âm '{body.recording_id}'.")
    info = probe_audio(wav_path).to_dict()
    sample = experiments.register_audio_sample(
        source_type="recording",
        source_ref_id=body.recording_id,
        filename=body.filename or f"live_{body.recording_id[:8]}.wav",
        original_path=str(wav_path),
        normalized_path=str(wav_path),
        duration_s=float(info.get("duration_s") or 0.0),
        sample_rate=int(info.get("sample_rate") or 16000),
        channels=int(info.get("channels") or 1),
        fmt="wav",
        source_label="Ghi âm trực tiếp",
    )
    return sample


@router.get("/audio")
def list_audio(
    evaluated_only: bool = False,
    search: str = "",
    content_type: str = "",
    accent: str = "",
    environment: str = "",
) -> dict[str, Any]:
    return {
        "items": experiments.list_audio_samples(
            evaluated_only=evaluated_only,
            search=search,
            content_type=content_type,
            accent=accent,
            environment=environment,
        )
    }


@router.get("/audio/{sample_id}")
def get_audio_detail(sample_id: str) -> dict[str, Any]:
    return experiments.get_audio_sample_detail(sample_id)


@router.patch("/audio/{sample_id}")
def patch_audio_metadata(sample_id: str, body: AudioMetadataPatch) -> dict[str, Any]:
    return experiments.update_audio_metadata(sample_id, body.model_dump(exclude_unset=True))


@router.get("/audio/{sample_id}/stream")
def stream_audio_file(sample_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT filename, normalized_path, original_path FROM audio_samples WHERE id = ?", (sample_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{sample_id}'.")
    for cand in (row["normalized_path"], row["original_path"]):
        if cand and Path(cand).exists():
            return FileResponse(cand, filename=row["filename"], media_type="audio/wav")
    raise NotFoundError("File âm thanh không tồn tại trên ổ đĩa.")


_QUALITY_CACHE: dict[tuple[str, float], dict[str, Any]] = {}


@router.get("/audio/{sample_id}/quality")
def audio_quality(sample_id: str) -> dict[str, Any]:
    """Post-recording quality report of the captured audio: level, clipping, noise, speech ratio, verdict,
    issues + suggestions, waveform envelope and speech regions (see app/audio/quality.py)."""
    from app.audio.io import read_all
    from app.audio.quality import assess

    with get_conn() as conn:
        row = conn.execute(
            "SELECT normalized_path, original_path, sample_rate FROM audio_samples WHERE id = ?", (sample_id,)
        ).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{sample_id}'.")
    path = next((Path(c) for c in (row["normalized_path"], row["original_path"]) if c and Path(c).exists()), None)
    if path is None:
        raise NotFoundError("File âm thanh không tồn tại trên ổ đĩa.")
    key = (sample_id, path.stat().st_mtime)
    if key not in _QUALITY_CACHE:
        orig_sr = None
        try:
            if row["original_path"] and Path(row["original_path"]).exists():
                orig_sr = int(probe_audio(Path(row["original_path"])).to_dict().get("sample_rate") or 0) or None
        except Exception:  # noqa: BLE001 - probing the original is informative only
            orig_sr = None
        samples, sr = read_all(path)
        _QUALITY_CACHE[key] = {"audio_sample_id": sample_id, **assess(samples, sr, original_sample_rate=orig_sr)}
    return _QUALITY_CACHE[key]


@router.post("/audio/{sample_id}/reference")
def save_reference(sample_id: str, body: ReferenceIn) -> dict[str, Any]:
    return experiments.save_reference_and_evaluate(
        sample_id,
        text=body.text,
        status=body.status,
        origin=body.origin,
        notes=body.notes,
        session_id=body.session_id,
    )


@router.get("/experiments")
def list_experiments(search: str = "", mode: str = "", status: str = "") -> dict[str, Any]:
    return {"items": experiments.list_experiment_sessions(search=search, mode=mode, status=status)}


@router.post("/experiments/run")
def run_experiment(body: RunExperimentIn) -> dict[str, Any]:
    return experiments.run_experiment_session(
        mode=body.mode,
        audio_sample_id=body.audio_sample_id,
        solutions=[s.model_dump() for s in body.solutions],
        confirm_cloud=body.confirm_cloud,
        session_id=body.session_id,
    )


@router.get("/experiments/{session_id}")
def get_experiment(session_id: str) -> dict[str, Any]:
    return experiments.get_experiment_session(session_id)


@router.post("/experiments/{session_id}/speakers", summary="Separate speakers for the runs of a session")
def split_speakers(session_id: str, body: SpeakersIn) -> dict[str, Any]:
    """Local models: Sortformer diarization aligned onto the run (free, on this machine).
    Gemini runs: Gemini separates speakers itself - only when ``confirm_cloud`` is true (paid cloud call)."""
    from app.services import speaker_split
    return speaker_split.split_session(session_id, confirm_cloud=body.confirm_cloud, only_run_id=body.run_id)


class LiveSolutionIn(BaseModel):
    target_id: str = ""
    model_id: str = ""
    technique_ids: list[str] = Field(default_factory=list)


class LivePersistIn(BaseModel):
    recording_id: str = ""
    audio_sample_id: str = ""
    solutions: list[LiveSolutionIn] = Field(default_factory=list)


@router.post("/experiments/from-recording")
def persist_live_experiment(body: LivePersistIn) -> dict[str, Any]:
    """Persist the transcripts produced live (one run per recorder target) as a 'live' ExperimentSession.

    Runs keep their true streaming kind (native_streaming / chunked_streaming); solutions whose techniques
    are not applied live must be run afterwards with POST /experiments/run and this ``session_id``."""
    return experiments.persist_live_recording_session(
        recording_id=body.recording_id,
        audio_sample_id=body.audio_sample_id,
        solutions=[s.model_dump() for s in body.solutions],
    )
