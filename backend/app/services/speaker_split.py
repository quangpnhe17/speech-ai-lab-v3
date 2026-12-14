"""Speaker separation ("tách giọng từng người") for the runs of an experiment session.

Two methods, chosen per run:
  * ``sortformer`` (local, free): NVIDIA Streaming Sortformer finds who speaks when; the speaker turns are aligned
    onto the run's own words (or, when the engine has no word timestamps, its segments) with ``align.build_utterances``.
    The diarization of one audio sample is computed once and cached, so every model of a session shares it.
  * ``gemini`` (cloud, costs money): Gemini returns a speaker-labelled script (the same structured output the
    "Bóc băng" screen uses). Only used for Gemini runs and only when the caller confirmed cloud use.

Speaker labels are anonymous (SPEAKER_1, Người nói 1 ...): nobody is identified. The run's own transcript and WER are
never changed; the speaker view is stored next to it in ``run_speakers``.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError
from app.db.database import get_conn, utcnow_iso

log = logging.getLogger(__name__)

_GRANULARITY_NOTE = {
    "word": "Gán người nói theo từng từ (mốc thời gian của model).",
    "segment": "Model này chỉ có mốc thời gian theo đoạn, nên người nói được gán theo đoạn: ranh giới giữa hai người "
               "có thể lệch trong một đoạn.",
}


def _cache_path(audio_sample_id: str) -> Path:
    d = Path(get_settings().data_dir) / "speakers"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{audio_sample_id}.json"


def _sample_wav(audio_sample_id: str) -> Path:
    with get_conn() as conn:
        row = conn.execute("SELECT filename, original_path, normalized_path FROM audio_samples WHERE id = ?",
                           (audio_sample_id,)).fetchone()
    if not row:
        raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{audio_sample_id}'.")
    for cand in (row["normalized_path"], row["original_path"]):
        if cand and Path(cand).exists():
            return Path(cand)
    raise NotFoundError(f"File âm thanh của '{row['filename']}' không còn trên đĩa.")


def sample_turns(audio_sample_id: str, *, device: str = "cpu", refresh: bool = False) -> dict[str, Any]:
    """Speaker turns of an audio sample (Sortformer), cached on disk. Runs locally; no audio leaves the machine."""
    cache = _cache_path(audio_sample_id)
    if cache.exists() and not refresh:
        return json.loads(cache.read_text(encoding="utf-8"))
    from app.providers.registry import sortformer
    eng = sortformer()
    ok, reason = eng.is_configured()
    if not ok:
        raise AppError(f"Chưa dùng được tách người nói cục bộ: {reason}", code="not_configured", status_code=400)
    out = eng.diarize(_sample_wav(audio_sample_id), device=device)
    cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _local_split(run: dict[str, Any], turns: list[dict]) -> dict[str, Any]:
    from app.providers.diarization.align import build_utterances
    words = [w for w in (run["words"] or []) if w.get("start") is not None and w.get("end") is not None]
    segs = [s for s in (run["segments"] or []) if s.get("start") is not None and s.get("end") is not None]
    if not words and not segs:
        return {"method": "sortformer", "speakers": [], "utterances": [], "granularity": None,
                "note": "Model không trả về mốc thời gian nên không gán được người nói."}
    out = build_utterances(turns, words, segs)
    return {"method": "sortformer", "speakers": out["speakers"], "utterances": out["utterances"],
            "granularity": out["alignment_granularity"], "note": _GRANULARITY_NOTE[out["alignment_granularity"]]}


def gemini_can_split(model_id: str | None) -> bool:
    """The dedicated speech models (gemini-3.5-transcribe, gemini-transcribe-1) only transcribe: they reject JSON mode
    ("JSON mode is not enabled for this model"), which is how Gemini returns speaker-labelled turns."""
    return bool(model_id) and "transcribe" not in model_id


def _gemini_split(audio_sample_id: str, model_id: str) -> dict[str, Any]:
    from app.services import gemini_script
    res = gemini_script.run_gemini_script(audio_sample_id, model_id=model_id, enable_ffmpeg=False)
    utts = [{"start": s.get("start_s"), "end": s.get("end_s"), "speaker": s.get("speaker") or "Người nói",
             "text": s.get("text") or ""} for s in res.get("segments", [])]
    speakers = list(dict.fromkeys(u["speaker"] for u in utts))
    return {"method": "gemini", "speakers": speakers, "utterances": utts, "granularity": "turn",
            "note": f"Gemini ({res.get('model')}) tự tách lượt nói trong một lần gọi riêng; văn bản có thể khác đôi chút "
                    f"so với kết quả nhận diện ở trên.",
            "usage": res.get("usage")}


def _save(run_id: str, d: dict[str, Any]) -> None:
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO run_speakers (run_id, method, speakers_json, utterances_json, granularity, note, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(run_id) DO UPDATE SET method=excluded.method, speakers_json=excluded.speakers_json,
                 utterances_json=excluded.utterances_json, granularity=excluded.granularity, note=excluded.note,
                 created_at=excluded.created_at""",
            (run_id, d["method"], json.dumps(d["speakers"], ensure_ascii=False),
             json.dumps(d["utterances"], ensure_ascii=False), d.get("granularity"), d.get("note"), utcnow_iso()))


def get_run_speakers(conn: Any, run_id: str) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM run_speakers WHERE run_id = ?", (run_id,)).fetchone()
    if not r:
        return None
    return {"method": r["method"], "speakers": json.loads(r["speakers_json"]),
            "utterances": json.loads(r["utterances_json"]), "granularity": r["granularity"], "note": r["note"]}


def split_session(session_id: str, *, confirm_cloud: bool = False, only_run_id: str | None = None) -> dict[str, Any]:
    """Separate speakers for every successful run of a session (or one run). Returns a per-run report."""
    with get_conn() as conn:
        srow = conn.execute("SELECT audio_sample_id FROM experiment_sessions WHERE id = ?", (session_id,)).fetchone()
        if not srow:
            raise NotFoundError(f"Không tìm thấy phiên thử nghiệm '{session_id}'.")
        rows = conn.execute(
            """SELECT r.id, r.status, r.words_json, r.segments_json, r.solution_label, m.adapter_id, m.model_id
               FROM recognition_runs r LEFT JOIN model_configs m ON m.id = r.model_config_id
               WHERE r.session_id = ? ORDER BY r.created_at""", (session_id,)).fetchall()
    sample_id = srow["audio_sample_id"]
    report: list[dict[str, Any]] = []
    turns_out: dict[str, Any] | None = None
    for r in rows:
        if r["status"] != "success" or (only_run_id and r["id"] != only_run_id):
            continue
        item: dict[str, Any] = {"run_id": r["id"], "label": r["solution_label"]}
        try:
            if r["adapter_id"] == "gemini" and confirm_cloud and gemini_can_split(r["model_id"]):
                d = _gemini_split(sample_id, r["model_id"])
            else:
                if turns_out is None:
                    turns_out = sample_turns(sample_id)
                d = _local_split({"words": json.loads(r["words_json"] or "[]"),
                                  "segments": json.loads(r["segments_json"] or "[]")}, turns_out["turns"])
                if r["adapter_id"] == "gemini":
                    why = ("Model chuyên nhận diện giọng nói của Gemini không tự tách người nói được" if confirm_cloud
                           else "Chưa xác nhận dùng Cloud")
                    d["note"] = f"{why} nên dùng tách người nói cục bộ. " + (d.get("note") or "")
            _save(r["id"], d)
            item.update(ok=True, method=d["method"], speakers=len(d["speakers"]), granularity=d.get("granularity"))
        except Exception as e:  # noqa: BLE001 - one model failing must not stop the others
            log.warning("speaker split failed for %s: %s", r["id"], e)
            item.update(ok=False, error=f"{type(e).__name__}: {str(e)[:300]}")
        report.append(item)
    from app.services.experiments import get_experiment_session
    return {"report": report, "session": get_experiment_session(session_id),
            "diarization": ({"engine": turns_out.get("engine"), "device": turns_out.get("device"),
                             "processing_s": turns_out.get("processing_s"), "turns": len(turns_out["turns"])}
                            if turns_out else None)}
