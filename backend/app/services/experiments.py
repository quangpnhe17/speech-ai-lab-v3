"""V3 Experiments, Audio Sample Pool, Reference Versioning & Word Alignment Service.

Implements SCR-02 & SCR-06.1 backend logic:
- Single audio source distributed across multiple model × configuration solutions.
- Algorithmic word-level alignment (S/D/I/Equal) using ``jiwer`` for red/green inline diff.
- Versioned reference transcripts (draft / unverified / verified) with re-scoring.
- Strict gating: an audio sample can enter the evaluated repository or a dataset
  only when it has a verified reference and at least one valid evaluation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
import unicodedata
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import jiwer
import numpy as np
import psutil

from app.audio.io import read_all
from app.audio.segmentation import SegmentationConfig, plan as plan_segmentation
from app.core.errors import BadRequestError, NotFoundError
from app.db.database import get_conn, log_audit, utcnow_iso
from app.providers.registry import stt_providers
from app.providers.stt.base import STTOptions
from app.services.model_catalog import get_model
from app.services.techniques import apply_audio_pipeline, build_solution_spec
from app.transcript.processing import PostprocessConfig, formatted_text, merge as merge_chunks, paragraphs as make_paragraphs, process as process_transcript

SCORING_VERSION = "vi-nfc-syllable-v1"
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)


def _normalize_vi_tokens(text: str) -> list[str]:
    nfc = unicodedata.normalize("NFC", text or "").lower()
    cleaned = _PUNCT_RE.sub(" ", nfc)
    return [tok for tok in cleaned.split() if tok]


def _normalize_vi_chars(text: str) -> str:
    return " ".join(_normalize_vi_tokens(text))


def compute_alignment_and_metrics(reference_text: str, hypothesis_text: str) -> dict[str, Any]:
    """Compute exact Vietnamese WER, CER, S/D/I counts and word-level alignment tokens."""
    ref_raw_tokens = unicodedata.normalize("NFC", reference_text or "").split()
    hyp_raw_tokens = unicodedata.normalize("NFC", hypothesis_text or "").split()

    ref_norm = _normalize_vi_tokens(reference_text)
    hyp_norm = _normalize_vi_tokens(hypothesis_text)

    if not ref_norm:
        return {
            "scoring_version": SCORING_VERSION,
            "wer": None,
            "cer": None,
            "wer_strict": None,
            "cer_strict": None,
            "substitutions": 0,
            "deletions": 0,
            "insertions": len(hyp_norm),
            "ref_words": 0,
            "hyp_words": len(hyp_norm),
            "char_errors": len(_normalize_vi_chars(hypothesis_text).replace(" ", "")),
            "ref_chars": 0,
            "alignment": [{"op": "insert", "hyp": w, "ref": ""} for w in hyp_raw_tokens],
        }

    # Build aligned token list from normalized strings while preserving readable tokens
    ref_str = " ".join(ref_norm)
    hyp_str = " ".join(hyp_norm) if hyp_norm else ""

    if not hyp_norm:
        subs, dels, ins = 0, len(ref_norm), 0
        alignment = [{"op": "delete", "hyp": "", "ref": w} for w in ref_raw_tokens]
    else:
        out = jiwer.process_words(ref_str, hyp_str)
        subs = int(out.substitutions)
        dels = int(out.deletions)
        ins = int(out.insertions)

        # Map normalized indices back to display tokens where lengths match, else use normalized tokens
        use_raw_ref = len(ref_raw_tokens) == len(ref_norm)
        use_raw_hyp = len(hyp_raw_tokens) == len(hyp_norm)
        disp_ref = ref_raw_tokens if use_raw_ref else ref_norm
        disp_hyp = hyp_raw_tokens if use_raw_hyp else hyp_norm

        alignment = []
        for chunk in out.alignments[0]:
            t = chunk.type
            r_slice = disp_ref[chunk.ref_start_idx : chunk.ref_end_idx]
            h_slice = disp_hyp[chunk.hyp_start_idx : chunk.hyp_end_idx]
            if t == "equal":
                for r_w, h_w in zip(r_slice, h_slice):
                    alignment.append({"op": "equal", "hyp": h_w, "ref": r_w})
            elif t == "substitute":
                # Pair words one-to-one so each wrong word shows its exact green correction above it
                for idx in range(max(len(r_slice), len(h_slice))):
                    r_w = r_slice[idx] if idx < len(r_slice) else ""
                    h_w = h_slice[idx] if idx < len(h_slice) else ""
                    if r_w and h_w:
                        alignment.append({"op": "replace", "hyp": h_w, "ref": r_w})
                    elif r_w:
                        alignment.append({"op": "delete", "hyp": "", "ref": r_w})
                    elif h_w:
                        alignment.append({"op": "insert", "hyp": h_w, "ref": ""})
            elif t == "delete":
                for r_w in r_slice:
                    alignment.append({"op": "delete", "hyp": "", "ref": r_w})
            elif t == "insert":
                for h_w in h_slice:
                    alignment.append({"op": "insert", "hyp": h_w, "ref": ""})

    ref_words = len(ref_norm)
    wer = round(((subs + dels + ins) / ref_words) * 100.0, 2)

    # Character error rate (CER)
    ref_c_str = _normalize_vi_chars(reference_text)
    hyp_c_str = _normalize_vi_chars(hypothesis_text)
    ref_chars = len(ref_c_str.replace(" ", ""))
    if ref_chars > 0:
        if hyp_c_str:
            cout = jiwer.process_characters(ref_c_str, hyp_c_str)
            c_err = int(cout.substitutions + cout.deletions + cout.insertions)
        else:
            c_err = ref_chars
        cer = round((c_err / ref_chars) * 100.0, 2)
    else:
        c_err = 0
        cer = None

    # Strict WER/CER (preserving case & punctuation)
    ref_strict = " ".join(ref_raw_tokens)
    hyp_strict = " ".join(hyp_raw_tokens)
    if ref_raw_tokens and hyp_raw_tokens:
        sout = jiwer.process_words(ref_strict, hyp_strict)
        wer_strict = round(((sout.substitutions + sout.deletions + sout.insertions) / len(ref_raw_tokens)) * 100.0, 2)
        scout = jiwer.process_characters(ref_strict, hyp_strict)
        cer_strict = round(
            ((scout.substitutions + scout.deletions + scout.insertions) / max(len(ref_strict), 1)) * 100.0, 2
        )
    else:
        wer_strict = wer
        cer_strict = cer

    return {
        "scoring_version": SCORING_VERSION,
        "wer": wer,
        "cer": cer,
        "wer_strict": wer_strict,
        "cer_strict": cer_strict,
        "substitutions": subs,
        "deletions": dels,
        "insertions": ins,
        "ref_words": ref_words,
        "hyp_words": len(hyp_norm),
        "char_errors": c_err,
        "ref_chars": ref_chars,
        "alignment": alignment,
    }


def register_audio_sample(
    *,
    source_type: str,
    source_ref_id: str,
    filename: str,
    original_path: str,
    normalized_path: str = "",
    duration_s: float = 0.0,
    sample_rate: int = 16000,
    channels: int = 1,
    fmt: str = "wav",
    content_type: str = "unknown",
    accent: str = "unknown",
    environment: str = "unknown",
    source_label: str = "",
) -> dict[str, Any]:
    p = Path(normalized_path or original_path)
    sha = ""
    if p.exists():
        sha = hashlib.sha256(p.read_bytes()).hexdigest()
    now = utcnow_iso()
    with get_conn() as conn:
        if source_ref_id:
            existing = conn.execute(
                "SELECT * FROM audio_samples WHERE source_type = ? AND source_ref_id = ?",
                (source_type, source_ref_id),
            ).fetchone()
            if existing:
                return dict(existing)
        sid = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO audio_samples (
                id, source_type, source_ref_id, filename, original_path, normalized_path,
                sha256, duration_s, sample_rate, channels, format, content_type, accent,
                environment, speaker_count, speaking_rate, topic, source_label, evaluated, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '1', 'unknown', '', ?, 0, ?)
            """,
            (
                sid, source_type, source_ref_id, filename, original_path, normalized_path or original_path,
                sha, float(duration_s), int(sample_rate), int(channels), fmt,
                content_type, accent, environment, source_label, now,
            ),
        )
        row = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (sid,)).fetchone()
        return dict(row)


def list_audio_samples(
    *,
    evaluated_only: bool = False,
    search: str = "",
    content_type: str = "",
    accent: str = "",
    environment: str = "",
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        clauses = []
        params: list[Any] = []
        if evaluated_only:
            clauses.append("a.evaluated = 1")
        if search:
            clauses.append("(a.filename LIKE ? OR a.source_label LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        if content_type and content_type != "all":
            clauses.append("a.content_type = ?")
            params.append(content_type)
        if accent and accent != "all":
            clauses.append("a.accent = ?")
            params.append(accent)
        if environment and environment != "all":
            clauses.append("a.environment = ?")
            params.append(environment)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"""
            SELECT a.*,
                   rv.id AS active_ref_id, rv.version AS ref_version, rv.text AS ref_text, rv.status AS ref_status,
                   (SELECT COUNT(*) FROM recognition_runs r WHERE r.audio_sample_id = a.id AND r.status = 'success') AS run_count
            FROM audio_samples a
            LEFT JOIN reference_versions rv ON rv.audio_sample_id = a.id AND rv.is_active = 1
            {where}
            ORDER BY a.created_at DESC
            LIMIT 500
            """,
            params,
        ).fetchall()
        out = []
        for r in rows:
            ds_rows = conn.execute(
                """
                SELECT DISTINCT d.id, d.name, d.current_version
                FROM dataset_memberships dm
                JOIN datasets d ON d.id = dm.dataset_id AND d.current_version = dm.dataset_version
                WHERE dm.audio_sample_id = ? AND d.archived = 0
                """,
                (r["id"],),
            ).fetchall()
            item = dict(r)
            item["evaluated"] = bool(r["evaluated"])
            item["datasets"] = [dict(d) for d in ds_rows]
            out.append(item)
        return out


def get_audio_sample_detail(sample_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (sample_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{sample_id}'.")
        refs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM reference_versions WHERE audio_sample_id = ? ORDER BY version DESC",
                (sample_id,),
            ).fetchall()
        ]
        runs = []
        for rr in conn.execute(
            "SELECT * FROM recognition_runs WHERE audio_sample_id = ? ORDER BY created_at DESC",
            (sample_id,),
        ).fetchall():
            rd = dict(rr)
            ev = conn.execute(
                "SELECT * FROM evaluations WHERE recognition_run_id = ? ORDER BY created_at DESC LIMIT 1",
                (rr["id"],),
            ).fetchone()
            rd["evaluation"] = _format_eval(ev) if ev else None
            rd["pipeline"] = json.loads(rd.pop("pipeline_json", "{}") or "{}")
            rd["segments"] = json.loads(rd.pop("segments_json", "[]") or "[]")
            runs.append(rd)
        datasets = [
            dict(d)
            for d in conn.execute(
                """
                SELECT DISTINCT d.id, d.name, d.current_version
                FROM dataset_memberships dm
                JOIN datasets d ON d.id = dm.dataset_id AND d.current_version = dm.dataset_version
                WHERE dm.audio_sample_id = ? AND d.archived = 0
                """,
                (sample_id,),
            ).fetchall()
        ]
        benchmarks = [
            dict(b)
            for b in conn.execute(
                """
                SELECT DISTINCT b.id, b.code, b.dataset_version, b.status, b.created_at
                FROM benchmark_items bi
                JOIN benchmark_runs b ON b.id = bi.benchmark_run_id
                WHERE bi.audio_sample_id = ?
                ORDER BY b.created_at DESC
                """,
                (sample_id,),
            ).fetchall()
        ]
        out = dict(row)
        out["evaluated"] = bool(row["evaluated"])
        out["references"] = refs
        out["active_reference"] = next((r for r in refs if r["is_active"]), None)
        out["runs"] = runs
        out["datasets"] = datasets
        out["benchmarks"] = benchmarks
        return out


def update_audio_metadata(sample_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (sample_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{sample_id}'.")
        allowed = ("content_type", "accent", "environment", "speaker_count", "speaking_rate", "topic", "source_label")
        sets = []
        vals = []
        for k in allowed:
            if k in payload and payload[k] is not None:
                sets.append(f"{k} = ?")
                vals.append(str(payload[k]))
        if sets:
            vals.append(sample_id)
            conn.execute(f"UPDATE audio_samples SET {', '.join(sets)} WHERE id = ?", vals)
    return get_audio_sample_detail(sample_id)


def _format_eval(ev: Any) -> dict[str, Any]:
    d = dict(ev)
    d["alignment"] = json.loads(d.pop("alignment_json", "[]") or "[]")
    d["punct_metrics"] = json.loads(d.pop("punct_metrics_json", "{}") or "{}")
    return d


def save_reference_and_evaluate(
    audio_sample_id: str,
    *,
    text: str,
    status: str = "verified",
    origin: str = "manual",
    notes: str = "",
    session_id: str | None = None,
) -> dict[str, Any]:
    """Create a new ReferenceVersion and evaluate all recognition runs of this audio."""
    clean_text = (text or "").strip()
    if not clean_text:
        raise BadRequestError("Văn bản chuẩn không được để trống.")
    if status not in ("draft", "unverified", "verified"):
        raise BadRequestError(f"Trạng thái văn bản chuẩn không hợp lệ: '{status}'.")

    now = utcnow_iso()
    with get_conn() as conn:
        sample = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (audio_sample_id,)).fetchone()
        if not sample:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{audio_sample_id}'.")

        max_ver = conn.execute(
            "SELECT COALESCE(MAX(version), 0) FROM reference_versions WHERE audio_sample_id = ?",
            (audio_sample_id,),
        ).fetchone()[0]
        new_ver = int(max_ver) + 1
        conn.execute(
            "UPDATE reference_versions SET is_active = 0 WHERE audio_sample_id = ?",
            (audio_sample_id,),
        )
        ref_id = str(uuid.uuid4())
        conn.execute(
            """
            INSERT INTO reference_versions (
                id, audio_sample_id, version, text, status, origin, notes, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (ref_id, audio_sample_id, new_ver, clean_text, status, origin, notes, now),
        )

        # Evaluate only when status == 'verified' (per MD §6 & AC-04/05)
        evals_created = []
        if status == "verified":
            if session_id:
                run_rows = conn.execute(
                    "SELECT * FROM recognition_runs WHERE session_id = ? AND status = 'success'",
                    (session_id,),
                ).fetchall()
            else:
                run_rows = conn.execute(
                    "SELECT * FROM recognition_runs WHERE audio_sample_id = ? AND benchmark_run_id IS NULL AND status = 'success'",
                    (audio_sample_id,),
                ).fetchall()
            for rr in run_rows:
                hyp = rr["processed_text"] or rr["raw_text"] or ""
                metrics = compute_alignment_and_metrics(clean_text, hyp)
                ev_id = str(uuid.uuid4())
                conn.execute(
                    """
                    INSERT INTO evaluations (
                        id, recognition_run_id, audio_sample_id, reference_version_id, scoring_version,
                        wer, cer, wer_strict, cer_strict, substitutions, deletions, insertions,
                        ref_words, hyp_words, char_errors, ref_chars, alignment_json, punct_metrics_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)
                    """,
                    (
                        ev_id, rr["id"], audio_sample_id, ref_id, metrics["scoring_version"],
                        metrics["wer"], metrics["cer"], metrics["wer_strict"], metrics["cer_strict"],
                        metrics["substitutions"], metrics["deletions"], metrics["insertions"],
                        metrics["ref_words"], metrics["hyp_words"], metrics["char_errors"], metrics["ref_chars"],
                        json.dumps(metrics["alignment"], ensure_ascii=False), now,
                    ),
                )
                evals_created.append({"evaluation_id": ev_id, "recognition_run_id": rr["id"], **metrics})

            if evals_created:
                conn.execute("UPDATE audio_samples SET evaluated = 1 WHERE id = ?", (audio_sample_id,))
            if session_id:
                new_eval_state = "evaluated" if evals_created else "verified"
                conn.execute(
                    "UPDATE experiment_sessions SET eval_status = ?, updated_at = ? WHERE id = ?",
                    (new_eval_state, now, session_id),
                )
        elif session_id:
            conn.execute(
                "UPDATE experiment_sessions SET eval_status = ?, updated_at = ? WHERE id = ?",
                ("draft" if status == "draft" else "not_evaluated", now, session_id),
            )
        log_audit(conn, "reference", ref_id, "save", f"Lưu reference v{new_ver} ({status}) cho audio {audio_sample_id}")

    return {
        "reference": {
            "id": ref_id,
            "audio_sample_id": audio_sample_id,
            "version": new_ver,
            "text": clean_text,
            "status": status,
            "origin": origin,
            "notes": notes,
            "is_active": True,
            "created_at": now,
        },
        "evaluations": evals_created,
        "can_add_to_dataset": status == "verified" and len(evals_created) > 0,
    }


def _execute_single_solution(
    audio_path: Path,
    audio_sample_id: str,
    model_cfg: dict[str, Any],
    solution_spec: dict[str, Any],
    *,
    mode: str = "batch",
    session_id: str | None = None,
    benchmark_run_id: str | None = None,
    execution_concurrency: int = 1,
    execution_resource: str = "auto",
) -> dict[str, Any]:
    """Run one (model × pipeline) solution on an audio file and persist RecognitionRun.

    ``execution_concurrency``/``execution_resource`` are stored with the run so that performance metrics
    are only reused under equivalent execution conditions (isolated vs. parallel)."""
    adapters = stt_providers()
    adapter = adapters.get(model_cfg["adapter_id"])
    run_id = str(uuid.uuid4())
    now = utcnow_iso()
    # File-based execution never uses a provider's native streaming API. "replay" feeds the file to the
    # engine chunk by chunk in real-time order (simulated streaming); everything else is a single batch call.
    streaming_kind = "chunked_streaming" if mode == "replay" else "batch"
    solution_label = f"{model_cfg['display_name']} · {solution_spec['config_label']}"

    if not adapter:
        err = f"Adapter '{model_cfg['adapter_id']}' không khả dụng."
        return _persist_failed_run(
            run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg, solution_spec,
            solution_label, mode, streaming_kind, "adapter_missing", err, now,
        )

    ok, reason = adapter.is_configured()
    if not ok:
        return _persist_failed_run(
            run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg, solution_spec,
            solution_label, mode, streaming_kind, "not_configured", reason, now,
        )

    # Load local weights BEFORE timing: cold start is a one-off cost, not per-file processing time.
    if hasattr(adapter, "ensure_loaded"):
        try:
            adapter.ensure_loaded(None)
        except Exception as exc:  # noqa: BLE001
            return _persist_failed_run(
                run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg, solution_spec,
                solution_label, mode, streaming_kind, "model_load_error", str(exc)[:500], now,
            )
    t_start = time.perf_counter()
    proc = psutil.Process(os.getpid())
    mem_before = proc.memory_info().rss / (1024 * 1024)
    try:
        samples, sr = read_all(audio_path)
        duration_s = float(len(samples) / max(sr, 1))
        steps = solution_spec.get("steps") or []
        processed_audio, audio_meta = apply_audio_pipeline(samples, sr, steps)

        # Segmentation if vad_chunking or chunk_overlap is enabled
        step_ids = {s["id"]: s.get("params") or {} for s in steps}
        has_vad = "vad_chunking" in step_ids
        has_overlap = "chunk_overlap" in step_ids
        has_post = "transcript_postprocess" in step_ids

        opts = STTOptions(language="vi", model=model_cfg["model_id"])
        ttft_ms = None
        finalization_ms: float | None = None
        replay = mode == "replay"
        # Model-level fixed chunking (e.g. "TriDuc Phase 1" = Gemini on hard 10 s cuts) is part of the model
        # definition itself, applied on every path; chunking techniques C/D are not offered for such models.
        fixed_chunk_s = float((model_cfg.get("params") or {}).get("fixed_chunk_seconds") or 0)
        if has_vad or has_overlap or replay or fixed_chunk_s > 0:
            if has_vad or has_overlap:
                seg_strategy = "hybrid" if (has_vad and has_overlap) else ("silero_vad" if has_vad else "overlap")
                max_chunk_s = float(step_ids.get("vad_chunking", {}).get("max_chunk_s", 25))
                overlap_s = float(step_ids.get("chunk_overlap", {}).get("overlap_s", 2.0)) if has_overlap else 0.0
            elif fixed_chunk_s > 0:
                seg_strategy = "fixed"
                max_chunk_s = fixed_chunk_s
                overlap_s = 0.0
            else:
                # Replay without a chunking technique: the same adaptive cut the live recorder uses.
                from app.core.config import get_settings

                seg_strategy = "adaptive"
                max_chunk_s = float(get_settings().live_chunk_seconds)
                overlap_s = 0.0
            seg_cfg = SegmentationConfig(
                strategy=seg_strategy,
                chunk_seconds=max_chunk_s,
                max_segment_s=max_chunk_s,
                overlap_seconds=overlap_s,
            )
            chunks, _ = plan_segmentation(processed_audio, sr, seg_cfg, duration=duration_s)
            chunk_results = []
            chunk_infer_s: list[float] = []
            for ch in chunks:
                a_idx = max(0, int(round(ch.start_s * sr)))
                b_idx = min(len(processed_audio), int(round(ch.end_s * sr)))
                clip = processed_audio[a_idx:b_idx]
                if clip.size == 0:
                    continue
                c0 = time.perf_counter()
                res = adapter.transcribe(clip, sr, opts)
                c_inf = time.perf_counter() - c0
                chunk_infer_s.append(c_inf)
                if ttft_ms is None:
                    if replay:
                        # Real-time replay: the first final can only exist after the chunk's audio has
                        # arrived (end_s of audio) plus the engine time for that chunk.
                        ttft_ms = round((ch.end_s + c_inf) * 1000.0, 1)
                    else:
                        ttft_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
                chunk_results.append((ch, res.to_dict()))
            if replay and chunk_infer_s:
                # Mean wait between the end of a chunk's audio and its final transcript.
                finalization_ms = round(sum(chunk_infer_s) / len(chunk_infer_s) * 1000.0, 1)
            merge_strat = step_ids.get("chunk_overlap", {}).get("merge_strategy", "overlap_align") if has_overlap else "concat"
            if has_post:
                p_params = step_ids["transcript_postprocess"]
                post_cfg = PostprocessConfig(
                    merge=merge_strat,
                    repair_boundaries=bool(p_params.get("repair_boundaries", True)),
                    paragraphs=bool(p_params.get("paragraphs", True)),
                    paragraph_pause_s=float(p_params.get("paragraph_pause_s", 1.8)),
                )
                post_out = process_transcript(chunk_results, post_cfg)
                raw_text = post_out["raw_text"]
                processed_text = post_out["formatted_text"]
                segments = post_out["segments"]
                words = post_out["words"]
            else:
                raw_text, words, segments = merge_chunks(chunk_results, strategy=merge_strat)
                processed_text = raw_text
        else:
            res = adapter.transcribe(processed_audio, sr, opts)
            ttft_ms = round((time.perf_counter() - t_start) * 1000.0, 1)
            raw_text = res.text or ""
            segments = res.segments or []
            words = res.words or []
            if has_post:
                p_params = step_ids["transcript_postprocess"]
                paras = make_paragraphs(
                    raw_text,
                    words if words else None,
                    pause_s=float(p_params.get("paragraph_pause_s", 1.8)),
                ) if p_params.get("paragraphs", True) else [{"text": raw_text}]
                processed_text = formatted_text(paras)
            else:
                processed_text = raw_text

        processing_s = round(time.perf_counter() - t_start, 3)
        rtf = round(processing_s / max(duration_s, 0.01), 3)
        cpu_pct = round(psutil.cpu_percent(interval=None), 1)
        ram_mb = round(max(proc.memory_info().rss / (1024 * 1024), mem_before), 1)
        est_cost = _estimate_run_cost(model_cfg["adapter_id"], duration_s, model_cfg["model_id"])

        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO recognition_runs (
                    id, session_id, benchmark_run_id, audio_sample_id, model_config_id, provider_id,
                    model_version, solution_key, solution_label, pipeline_json, pipeline_hash,
                    mode, streaming_kind, status, raw_text, processed_text, segments_json, words_json,
                    ttft_ms, finalization_ms, processing_s, rtf, cpu_pct, ram_mb, gpu_pct, vram_mb,
                    est_cost_usd, execution_env_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'success', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?)
                """,
                (
                    run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg["id"], model_cfg["adapter_id"],
                    model_cfg["version"], solution_spec["solution_key"], solution_label,
                    json.dumps(solution_spec, ensure_ascii=False), solution_spec["pipeline_hash"],
                    mode, streaming_kind, raw_text, processed_text,
                    json.dumps(segments, ensure_ascii=False), json.dumps(words, ensure_ascii=False),
                    ttft_ms,
                    finalization_ms if finalization_ms is not None else round(processing_s * 1000.0, 1),
                    processing_s, rtf, cpu_pct, ram_mb,
                    est_cost,
                    json.dumps(
                        {
                            "runtime": model_cfg["runtime_type"],
                            "streaming_kind": streaming_kind,
                            "concurrency": int(execution_concurrency or 1),
                            "resource": execution_resource or "auto",
                            **audio_meta,
                        }
                    ),
                    now,
                ),
            )
        return {
            "id": run_id,
            "status": "success",
            "model_config_id": model_cfg["id"],
            "solution_key": solution_spec["solution_key"],
            "solution_label": solution_label,
            "raw_text": raw_text,
            "processed_text": processed_text,
            "ttft_ms": ttft_ms,
            "processing_s": processing_s,
            "rtf": rtf,
            "est_cost_usd": est_cost,
            "streaming_kind": streaming_kind,
        }
    except Exception as exc:  # noqa: BLE001
        return _persist_failed_run(
            run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg, solution_spec,
            solution_label, mode, streaming_kind, "inference_error", str(exc)[:500], now,
        )


def _persist_failed_run(
    run_id: str,
    session_id: str | None,
    benchmark_run_id: str | None,
    audio_sample_id: str,
    model_cfg: dict[str, Any],
    solution_spec: dict[str, Any],
    solution_label: str,
    mode: str,
    streaming_kind: str,
    err_code: str,
    err_msg: str,
    now: str,
) -> dict[str, Any]:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO recognition_runs (
                id, session_id, benchmark_run_id, audio_sample_id, model_config_id, provider_id,
                model_version, solution_key, solution_label, pipeline_json, pipeline_hash,
                mode, streaming_kind, status, error_code, error_message, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'failed', ?, ?, ?)
            """,
            (
                run_id, session_id, benchmark_run_id, audio_sample_id, model_cfg["id"], model_cfg["adapter_id"],
                model_cfg["version"], solution_spec["solution_key"], solution_label,
                json.dumps(solution_spec, ensure_ascii=False), solution_spec["pipeline_hash"],
                mode, streaming_kind, err_code, err_msg, now,
            ),
        )
    return {
        "id": run_id,
        "status": "failed",
        "model_config_id": model_cfg["id"],
        "solution_key": solution_spec["solution_key"],
        "solution_label": solution_label,
        "error_code": err_code,
        "error_message": err_msg,
    }


_FLAT_RATE_GEMINI_MODELS = {"gemini-3.5-flash-lite"}  # the only Gemini model the flat rate below was set for


def _estimate_run_cost(adapter_id: str, duration_s: float, model_id: str | None = None) -> float | None:
    if adapter_id == "gemini" and model_id and model_id not in _FLAT_RATE_GEMINI_MODELS:
        return None  # no verified price for this model: unknown, never a made-up number
    rates_per_min = {
        "gemini": 0.0025,
        "azure-speech": 0.0167,
        "aws-transcribe-batch": 0.024,
        "aws-transcribe-streaming": 0.024,
    }
    rate = rates_per_min.get(adapter_id, 0.0)
    return round((duration_s / 60.0) * rate, 6)


def run_experiment_session(
    *,
    mode: str,
    audio_sample_id: str,
    solutions: list[dict[str, Any]],
    confirm_cloud: bool = False,
    session_id: str | None = None,
) -> dict[str, Any]:
    """Run one or more (model × technique_ids) solutions on the same audio source."""
    if not solutions:
        raise BadRequestError("Vui lòng chọn ít nhất một mô hình trước khi bắt đầu nhận diện.")

    with get_conn() as conn:
        sample = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (audio_sample_id,)).fetchone()
        if not sample:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{audio_sample_id}'.")
        audio_path = Path(sample["normalized_path"] or sample["original_path"])
        if not audio_path.exists():
            raise BadRequestError("File âm thanh gốc không còn tồn tại trên đĩa.")

    resolved_tasks: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for sol in solutions:
        mcfg = get_model(sol["model_id"])
        if mcfg["runtime_type"] == "cloud" and not confirm_cloud:
            raise BadRequestError(
                f"Mô hình Cloud '{mcfg['display_name']}' có thể phát sinh chi phí. Vui lòng xác nhận trước khi chạy."
            )
        spec = build_solution_spec(
            mcfg["id"],
            sol.get("technique_ids") or [],
            params_override=sol.get("params_override"),
            mode="batch" if mode == "upload" else mode,
        )
        resolved_tasks.append((mcfg, spec))

    now = utcnow_iso()
    if not session_id:
        session_id = str(uuid.uuid4())
        with get_conn() as conn:
            cnt = conn.execute("SELECT COUNT(*) FROM experiment_sessions").fetchone()[0]
            code = f"EXP-{int(cnt) + 1:05d}"
            conn.execute(
                """
                INSERT INTO experiment_sessions (
                    id, code, mode, audio_sample_id, status, eval_status,
                    selected_models_json, configs_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 'running', 'not_evaluated', ?, ?, ?, ?)
                """,
                (
                    session_id, code, mode, audio_sample_id,
                    json.dumps([m["id"] for m, _ in resolved_tasks]),
                    json.dumps([s for _, s in resolved_tasks], ensure_ascii=False),
                    now, now,
                ),
            )

    results: list[dict[str, Any]] = []
    # Run solutions concurrently where safe; isolate failures so one failed model never stops others (AC-03)
    max_workers = min(4, len(resolved_tasks))
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = [
            pool.submit(
                _execute_single_solution,
                audio_path,
                audio_sample_id,
                mcfg,
                spec,
                mode="batch" if mode == "upload" else mode,
                session_id=session_id,
            )
            for mcfg, spec in resolved_tasks
        ]
        for fut in as_completed(futs):
            results.append(fut.result())

    successes = sum(1 for r in results if r["status"] == "success")
    final_status = "completed" if successes == len(results) else ("partial" if successes > 0 else "failed")

    # Auto-score if audio sample already has a verified active reference
    with get_conn() as conn:
        active_ref = conn.execute(
            "SELECT * FROM reference_versions WHERE audio_sample_id = ? AND is_active = 1 AND status = 'verified'",
            (audio_sample_id,),
        ).fetchone()
        eval_status = "not_evaluated"
        if active_ref and successes > 0:
            for r in results:
                if r["status"] != "success":
                    continue
                metrics = compute_alignment_and_metrics(active_ref["text"], r["processed_text"] or r["raw_text"] or "")
                conn.execute(
                    """
                    INSERT INTO evaluations (
                        id, recognition_run_id, audio_sample_id, reference_version_id, scoring_version,
                        wer, cer, wer_strict, cer_strict, substitutions, deletions, insertions,
                        ref_words, hyp_words, char_errors, ref_chars, alignment_json, punct_metrics_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)
                    """,
                    (
                        str(uuid.uuid4()), r["id"], audio_sample_id, active_ref["id"], metrics["scoring_version"],
                        metrics["wer"], metrics["cer"], metrics["wer_strict"], metrics["cer_strict"],
                        metrics["substitutions"], metrics["deletions"], metrics["insertions"],
                        metrics["ref_words"], metrics["hyp_words"], metrics["char_errors"], metrics["ref_chars"],
                        json.dumps(metrics["alignment"], ensure_ascii=False), utcnow_iso(),
                    ),
                )
            conn.execute("UPDATE audio_samples SET evaluated = 1 WHERE id = ?", (audio_sample_id,))
            eval_status = "evaluated"
        conn.execute(
            "UPDATE experiment_sessions SET status = ?, eval_status = ?, updated_at = ? WHERE id = ?",
            (final_status, eval_status, utcnow_iso(), session_id),
        )

    return get_experiment_session(session_id)


def list_experiment_sessions(search: str = "", mode: str = "", status: str = "") -> list[dict[str, Any]]:
    with get_conn() as conn:
        clauses = []
        params: list[Any] = []
        if search:
            clauses.append("(s.code LIKE ? OR a.filename LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        if mode and mode != "all":
            clauses.append("s.mode = ?")
            params.append(mode)
        if status and status != "all":
            clauses.append("s.status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"""
            SELECT s.*, a.filename, a.duration_s, a.evaluated
            FROM experiment_sessions s
            LEFT JOIN audio_samples a ON a.id = s.audio_sample_id
            {where}
            ORDER BY s.created_at DESC
            LIMIT 200
            """,
            params,
        ).fetchall()
        out = []
        for r in rows:
            runs = conn.execute(
                """
                SELECT r.id, r.solution_label, r.status, r.rtf, r.ttft_ms, e.wer, e.cer
                FROM recognition_runs r
                LEFT JOIN evaluations e ON e.recognition_run_id = r.id
                WHERE r.session_id = ?
                ORDER BY r.created_at ASC
                """,
                (r["id"],),
            ).fetchall()
            wers = [x["wer"] for x in runs if x["wer"] is not None]
            d = dict(r)
            d["evaluated"] = bool(r["evaluated"])
            d["run_count"] = len(runs)
            d["models_summary"] = [x["solution_label"] for x in runs]
            d["best_wer"] = min(wers) if wers else None
            out.append(d)
        return out


def get_experiment_session(session_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM experiment_sessions WHERE id = ?", (session_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy phiên thử nghiệm '{session_id}'.")
        sample = None
        active_ref = None
        datasets = []
        if row["audio_sample_id"]:
            srow = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (row["audio_sample_id"],)).fetchone()
            if srow:
                sample = dict(srow)
                sample["evaluated"] = bool(srow["evaluated"])
            rrow = conn.execute(
                "SELECT * FROM reference_versions WHERE audio_sample_id = ? AND is_active = 1",
                (row["audio_sample_id"],),
            ).fetchone()
            if rrow:
                active_ref = dict(rrow)
            datasets = [
                dict(d)
                for d in conn.execute(
                    """
                    SELECT DISTINCT d.id, d.name, d.current_version
                    FROM dataset_memberships dm
                    JOIN datasets d ON d.id = dm.dataset_id AND d.current_version = dm.dataset_version
                    WHERE dm.audio_sample_id = ? AND d.archived = 0
                    """,
                    (row["audio_sample_id"],),
                ).fetchall()
            ]
        runs = []
        for rr in conn.execute(
            "SELECT * FROM recognition_runs WHERE session_id = ? ORDER BY created_at ASC",
            (session_id,),
        ).fetchall():
            rd = dict(rr)
            rd["pipeline"] = json.loads(rd.pop("pipeline_json", "{}") or "{}")
            rd["segments"] = json.loads(rd.pop("segments_json", "[]") or "[]")
            rd["words"] = json.loads(rd.pop("words_json", "[]") or "[]")
            rd["execution_env"] = json.loads(rd.pop("execution_env_json", "{}") or "{}")
            ev = conn.execute(
                "SELECT * FROM evaluations WHERE recognition_run_id = ? ORDER BY created_at DESC LIMIT 1",
                (rr["id"],),
            ).fetchone()
            rd["evaluation"] = _format_eval(ev) if ev else None
            from app.services.speaker_split import get_run_speakers
            rd["speakers"] = get_run_speakers(conn, rr["id"])
            runs.append(rd)

        has_valid_eval = any(r["evaluation"] is not None for r in runs)
        can_add = bool(active_ref and active_ref.get("status") == "verified" and has_valid_eval)

        return {
            "id": row["id"],
            "code": row["code"],
            "mode": row["mode"],
            "status": row["status"],
            "eval_status": row["eval_status"],
            "audio_sample": sample,
            "active_reference": active_ref,
            "runs": runs,
            "datasets": datasets,
            "can_add_to_dataset": can_add,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }


# ---------------------------------------------------------------------------------------------------------
# Live recording -> persisted experiment session (SCR-02.1 "Ghi âm trực tiếp")
# ---------------------------------------------------------------------------------------------------------
# Techniques the live recorder genuinely applies, per target mode. Chunked (local/simulated) targets run
# PreprocessConfig on every segment (B) and PostprocessConfig when joining finals (E). Native streaming
# targets send raw PCM straight to the provider stream and keep provider finals verbatim: nothing applies.
LIVE_APPLIED_TECHNIQUES: dict[str, frozenset[str]] = {
    "chunked": frozenset({"audio_normalize", "transcript_postprocess"}),
    "native_streaming": frozenset(),
}


def _live_safe_name(k: str) -> str:
    # Same rule as app.recording.session._safe (kept local to avoid importing the recorder runtime).
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in k)[:60] or "target"


def _insert_evaluation_row(conn: Any, run_id: str, audio_sample_id: str, ref_row: Any, hyp: str) -> None:
    metrics = compute_alignment_and_metrics(ref_row["text"], hyp)
    conn.execute(
        """
        INSERT INTO evaluations (
            id, recognition_run_id, audio_sample_id, reference_version_id, scoring_version,
            wer, cer, wer_strict, cer_strict, substitutions, deletions, insertions,
            ref_words, hyp_words, char_errors, ref_chars, alignment_json, punct_metrics_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)
        """,
        (
            str(uuid.uuid4()), run_id, audio_sample_id, ref_row["id"], metrics["scoring_version"],
            metrics["wer"], metrics["cer"], metrics["wer_strict"], metrics["cer_strict"],
            metrics["substitutions"], metrics["deletions"], metrics["insertions"],
            metrics["ref_words"], metrics["hyp_words"], metrics["char_errors"], metrics["ref_chars"],
            json.dumps(metrics["alignment"], ensure_ascii=False), utcnow_iso(),
        ),
    )


def persist_live_recording_session(
    *,
    recording_id: str,
    audio_sample_id: str,
    solutions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create a 'live' ExperimentSession whose RecognitionRuns are the transcripts produced *during* the
    recording (one per live target), read from ``data/recordings/{id}/targets/{safe_id}/summary.json``.

    Nothing is re-run here: a target that failed or produced no text is stored as a failed run with its
    reason. ``technique_ids`` must only contain techniques the live pipeline really applied for that
    target's mode (see LIVE_APPLIED_TECHNIQUES); other techniques must be run as Batch afterwards."""
    from app.storage import store

    if not str(recording_id or "").strip() or not str(audio_sample_id or "").strip():
        raise BadRequestError("Thiếu 'recording_id' hoặc 'audio_sample_id'.")
    if not isinstance(solutions, list) or not solutions:
        raise BadRequestError("Danh sách giải pháp trực tiếp không được để trống.")
    seen_targets: set[str] = set()
    for sol in solutions:
        tid = str((sol or {}).get("target_id") or "").strip()
        if not tid or len(tid) > 120 or not str(sol.get("model_id") or "").strip():
            raise BadRequestError("Mỗi giải pháp cần có 'target_id' và 'model_id'.")
        if tid in seen_targets:
            raise BadRequestError(f"target_id '{tid}' bị trùng lặp.")
        seen_targets.add(tid)
        if not isinstance(sol.get("technique_ids") or [], list):
            raise BadRequestError("'technique_ids' phải là danh sách.")

    rec_dir = store.entity_dir("recordings", recording_id)  # 400 invalid id / 404 unknown recording
    if not (rec_dir / "original.wav").exists():
        raise NotFoundError(f"Bản ghi âm '{recording_id}' chưa hoàn tất (thiếu original.wav).")

    with get_conn() as conn:
        sample = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (audio_sample_id,)).fetchone()
        if not sample:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{audio_sample_id}'.")
        if sample["source_ref_id"] and sample["source_ref_id"] != recording_id:
            raise BadRequestError("Mẫu âm thanh không thuộc bản ghi âm này.")
    duration_s = float(sample["duration_s"] or 0.0)

    prepared: list[dict[str, Any]] = []
    for sol in solutions:
        target_id = str(sol["target_id"]).strip()
        try:
            mcfg = get_model(str(sol["model_id"]))
        except NotFoundError as exc:
            raise BadRequestError(str(exc)) from exc
        tdir = rec_dir / "targets" / _live_safe_name(target_id)
        summary = store.read_json(tdir / "summary.json", None)
        finals_doc = store.read_json(tdir / "finals.json", None) or {}
        live_mode = (summary or {}).get("mode") or (finals_doc.get("target") or {}).get("mode") or "chunked"
        if live_mode not in LIVE_APPLIED_TECHNIQUES:
            live_mode = "chunked"
        tech_ids = [str(t) for t in (sol.get("technique_ids") or [])]
        not_live = [t for t in tech_ids if t not in LIVE_APPLIED_TECHNIQUES[live_mode]]
        if not_live:
            raise BadRequestError(
                f"Kỹ thuật {', '.join(not_live)} không được áp dụng khi ghi âm trực tiếp ({live_mode}) "
                f"cho '{mcfg['display_name']}'. Hãy chạy giải pháp này ở chế độ Batch."
            )
        spec = build_solution_spec(mcfg["id"], tech_ids, mode="streaming")
        prepared.append({"target_id": target_id, "model": mcfg, "spec": spec, "summary": summary,
                         "finals": finals_doc, "live_mode": live_mode, "tech_ids": tech_ids})

    now = utcnow_iso()
    session_id = str(uuid.uuid4())
    with get_conn() as conn:
        cnt = conn.execute("SELECT COUNT(*) FROM experiment_sessions").fetchone()[0]
        code = f"EXP-{int(cnt) + 1:05d}"
        conn.execute(
            """
            INSERT INTO experiment_sessions (
                id, code, mode, audio_sample_id, status, eval_status,
                selected_models_json, configs_json, created_at, updated_at
            ) VALUES (?, ?, 'live', ?, 'running', 'not_evaluated', ?, ?, ?, ?)
            """,
            (
                session_id, code, audio_sample_id,
                json.dumps([p["model"]["id"] for p in prepared]),
                json.dumps([p["spec"] for p in prepared], ensure_ascii=False),
                now, now,
            ),
        )

    results: list[dict[str, Any]] = []
    for p in prepared:
        mcfg, spec, summary = p["model"], p["spec"], p["summary"]
        streaming_kind = "native_streaming" if p["live_mode"] == "native_streaming" else "chunked_streaming"
        solution_label = f"{mcfg['display_name']} · {spec['config_label']}"
        run_id = str(uuid.uuid4())
        if summary is None:
            results.append(_persist_failed_run(
                run_id, session_id, None, audio_sample_id, mcfg, spec, solution_label, "live", streaming_kind,
                "live_result_missing", f"Không tìm thấy kết quả trực tiếp của target '{p['target_id']}'.", now,
            ))
            continue
        raw_text = str(summary.get("transcript") or "").strip()
        has_post = "transcript_postprocess" in p["tech_ids"]
        processed_text = (str(summary.get("formatted") or "").strip() or raw_text) if has_post else raw_text
        t_status = summary.get("status")
        if t_status in ("failed", "ineligible") or not raw_text:
            errs = summary.get("errors") or []
            reason = summary.get("reason") or (errs[0].get("message") if errs and isinstance(errs[0], dict) else None)
            if t_status in ("failed", "ineligible"):
                code_, msg = "live_target_failed", reason or "Mô hình lỗi trong khi ghi âm trực tiếp."
            else:
                code_, msg = "empty_transcript", reason or "Không nhận diện được lời nói nào trong khi ghi âm."
            results.append(_persist_failed_run(
                run_id, session_id, None, audio_sample_id, mcfg, spec, solution_label, "live", streaming_kind,
                code_, str(msg)[:500], now,
            ))
            continue

        segments: list[dict[str, Any]] = []
        words: list[dict[str, Any]] = []
        for f in p["finals"].get("segments") or []:
            if f.get("silence") or f.get("failed"):
                continue
            text = f.get("display_text") if has_post else f.get("raw_text")
            text = text or f.get("text") or ""
            if not text:
                continue
            segments.append({"start": f.get("start", 0.0), "end": f.get("end", 0.0), "text": text,
                             "raw_text": f.get("raw_text") or f.get("text") or "",
                             "latency_s": f.get("latency_s")})
            words.extend(f.get("words") or [])

        ttff = summary.get("time_to_first_final_s")
        ttft_ms = round(float(ttff) * 1000.0, 1) if ttff is not None else None
        lat_mean = (summary.get("latency") or {}).get("mean_s")
        finalization_ms = round(float(lat_mean) * 1000.0, 1) if lat_mean is not None else None
        processing_s = summary.get("inference_s")
        rtf = summary.get("rtf")
        target_desc = p["finals"].get("target") or {}
        env = {
            "runtime": mcfg["runtime_type"],
            "streaming_kind": streaming_kind,
            "source": "live_recording",
            "recording_id": recording_id,
            "target_id": p["target_id"],
            "live_mode": p["live_mode"],
            "device": summary.get("device"),
            "live": summary.get("live"),
            "live_preprocessing": target_desc.get("preprocessing"),
            "live_postprocessing": target_desc.get("postprocessing"),
            "cold_start_s": summary.get("cold_start_s"),
            "processed_audio_s": summary.get("processed_audio_s"),
            "realtime": summary.get("realtime"),
            "partials": summary.get("partials"),
        }
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO recognition_runs (
                    id, session_id, benchmark_run_id, audio_sample_id, model_config_id, provider_id,
                    model_version, solution_key, solution_label, pipeline_json, pipeline_hash,
                    mode, streaming_kind, status, raw_text, processed_text, segments_json, words_json,
                    ttft_ms, finalization_ms, processing_s, rtf, est_cost_usd, execution_env_json, created_at
                ) VALUES (?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, 'live', ?, 'success', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, session_id, audio_sample_id, mcfg["id"], mcfg["adapter_id"], mcfg["version"],
                    spec["solution_key"], solution_label, json.dumps(spec, ensure_ascii=False), spec["pipeline_hash"],
                    streaming_kind, raw_text, processed_text,
                    json.dumps(segments, ensure_ascii=False), json.dumps(words, ensure_ascii=False),
                    ttft_ms, finalization_ms,
                    float(processing_s) if processing_s is not None else None,
                    float(rtf) if rtf is not None else None,
                    _estimate_run_cost(mcfg["adapter_id"], duration_s, mcfg["model_id"]),
                    json.dumps(env, ensure_ascii=False), now,
                ),
            )
        results.append({"id": run_id, "status": "success", "raw_text": raw_text, "processed_text": processed_text})

    successes = sum(1 for r in results if r["status"] == "success")
    final_status = "completed" if successes == len(results) else ("partial" if successes > 0 else "failed")
    with get_conn() as conn:
        active_ref = conn.execute(
            "SELECT * FROM reference_versions WHERE audio_sample_id = ? AND is_active = 1 AND status = 'verified'",
            (audio_sample_id,),
        ).fetchone()
        eval_status = "not_evaluated"
        if active_ref and successes > 0:
            for r in results:
                if r["status"] == "success":
                    _insert_evaluation_row(conn, r["id"], audio_sample_id, active_ref,
                                           r["processed_text"] or r["raw_text"] or "")
            conn.execute("UPDATE audio_samples SET evaluated = 1 WHERE id = ?", (audio_sample_id,))
            eval_status = "evaluated"
        conn.execute(
            "UPDATE experiment_sessions SET status = ?, eval_status = ?, updated_at = ? WHERE id = ?",
            (final_status, eval_status, utcnow_iso(), session_id),
        )
        log_audit(conn, "experiment_session", session_id, "live_persist",
                  f"Lưu {len(results)} kết quả ghi âm trực tiếp từ bản ghi {recording_id}")
    return get_experiment_session(session_id)
