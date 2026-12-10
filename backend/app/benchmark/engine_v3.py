"""V3 Benchmark Engine (SCR-05).

Provides:
- Exact cache-key matching & reuse of compatible successful RecognitionRuns (re-scoring if reference version changed).
- Background ThreadPool orchestration independent of browser sessions.
- Pause, Resume, Cancel, Retry-Failed-Only, and Startup Crash Recovery.
- Exact corpus-level WER = sum(S+D+I) / sum(N) and CER = sum(char_err) / sum(ref_chars).
- Auto-generation of offline HTML Report upon completion.
"""
from __future__ import annotations

import json
import logging
import math
import platform
import statistics
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.db.database import get_conn, log_audit, utcnow_iso
from app.services.datasets_v3 import get_dataset_detail
from app.services.experiments import (
    _execute_single_solution,
    compute_alignment_and_metrics,
)
from app.services.model_catalog import get_model
from app.services.techniques import build_solution_spec

log = logging.getLogger(__name__)


class _RunControl:
    def __init__(self) -> None:
        self.pause_event = threading.Event()
        self.pause_event.set()  # set = running, clear = paused
        self.cancel_event = threading.Event()


_ACTIVE_CONTROLS: dict[str, _RunControl] = {}
_CONTROLS_LOCK = threading.Lock()


def _filter_dataset_samples(samples: list[dict[str, Any]], filters: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    valid: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    ct = filters.get("content_type")
    acc = filters.get("accent")
    env = filters.get("environment")
    limit = filters.get("max_samples")

    for s in samples:
        if s.get("ref_status") != "verified" or not (s.get("ref_text") or "").strip():
            excluded.append({"id": s["id"], "filename": s["filename"], "reason": "Chưa có văn bản chuẩn đã xác minh"})
            continue
        p = Path(s.get("normalized_path") or s.get("original_path") or "")
        if not p.exists():
            excluded.append({"id": s["id"], "filename": s["filename"], "reason": "Thiếu file âm thanh trên đĩa"})
            continue
        if ct and ct != "all" and s.get("content_type") != ct:
            excluded.append({"id": s["id"], "filename": s["filename"], "reason": f"Không thuộc loại nội dung '{ct}'"})
            continue
        if acc and acc != "all" and s.get("accent") != acc:
            excluded.append({"id": s["id"], "filename": s["filename"], "reason": f"Không thuộc vùng giọng '{acc}'"})
            continue
        if env and env != "all" and s.get("environment") != env:
            excluded.append({"id": s["id"], "filename": s["filename"], "reason": f"Không thuộc môi trường '{env}'"})
            continue
        valid.append(s)

    if limit and int(limit) > 0:
        valid = valid[: int(limit)]
    return valid, excluded


def _find_reusable_run(
    conn: Any,
    audio_sample_id: str,
    model_config_id: str,
    model_version: str,
    pipeline_hash: str,
    mode: str,
) -> Any | None:
    """Find a compatible successful RecognitionRun matching exact audio, model/version, pipeline_hash, and mode."""
    return conn.execute(
        """
        SELECT * FROM recognition_runs
        WHERE audio_sample_id = ?
          AND model_config_id = ?
          AND model_version = ?
          AND pipeline_hash = ?
          AND mode = ?
          AND status = 'success'
        ORDER BY created_at DESC
        LIMIT 1
        """,
        (audio_sample_id, model_config_id, model_version, pipeline_hash, mode),
    ).fetchone()


def preview_benchmark(payload: dict[str, Any]) -> dict[str, Any]:
    """Compute exact Step 3 review matrix, reusable item counts, and time/cost estimates."""
    dataset_id = payload.get("dataset_id")
    if not dataset_id:
        raise BadRequestError("Thiếu dataset_id.")
    ds = get_dataset_detail(dataset_id)
    filters = payload.get("filters") or {}
    mode = str(payload.get("mode") or "batch")
    valid_samples, excluded_samples = _filter_dataset_samples(ds["samples"], filters)
    if not valid_samples:
        raise BadRequestError("Bộ dữ liệu không có mẫu âm thanh hợp lệ nào để chạy Benchmark.")

    model_plans: list[dict[str, Any]] = payload.get("model_plans") or []
    if not model_plans:
        raise BadRequestError("Vui lòng chọn ít nhất một mô hình và cấu hình.")

    only_missing = bool(payload.get("only_missing", True))
    matrix_rows: list[dict[str, Any]] = []
    all_config_codes: list[str] = []
    per_model_reuse: list[dict[str, Any]] = []
    total_solutions = 0
    total_items = 0
    total_reused = 0
    est_cost_usd = 0.0
    total_audio_dur = sum(float(s.get("duration_s") or 5.0) for s in valid_samples)
    cloud_models: list[str] = []

    with get_conn() as conn:
        for plan in model_plans:
            mcfg = get_model(plan["model_id"])
            if mcfg["runtime_type"] == "cloud":
                cloud_models.append(mcfg["display_name"])
            sol_specs: list[dict[str, Any]] = []
            for cfg in plan.get("solutions") or [{"technique_ids": []}]:
                spec = build_solution_spec(
                    mcfg["id"],
                    cfg.get("technique_ids") or [],
                    params_override=cfg.get("params_override"),
                    mode=mode,
                )
                sol_specs.append(spec)
                if spec["config_code"] not in all_config_codes:
                    all_config_codes.append(spec["config_code"])

            total_solutions += len(sol_specs)
            model_total = len(valid_samples) * len(sol_specs)
            model_reused = 0
            if only_missing:
                for sample in valid_samples:
                    for spec in sol_specs:
                        if _find_reusable_run(conn, sample["id"], mcfg["id"], mcfg["version"], spec["pipeline_hash"], mode):
                            model_reused += 1
            model_missing = model_total - model_reused
            total_items += model_total
            total_reused += model_reused

            # Rough time & cost estimation
            if mcfg["runtime_type"] == "cloud":
                rate = {"gemini": 0.0025, "azure-speech": 0.0167, "aws-transcribe-batch": 0.024}.get(mcfg["adapter_id"], 0.01)
                ratio = model_missing / max(model_total, 1)
                est_cost_usd += (total_audio_dur / 60.0) * len(sol_specs) * ratio * rate

            matrix_rows.append(
                {
                    "model_id": mcfg["id"],
                    "display_name": mcfg["display_name"],
                    "runtime_type": mcfg["runtime_type"],
                    "status": mcfg["status"],
                    "config_codes": [s["config_code"] for s in sol_specs],
                    "solution_count": len(sol_specs),
                }
            )
            per_model_reuse.append(
                {
                    "model_id": mcfg["id"],
                    "display_name": mcfg["display_name"],
                    "total_runs": model_total,
                    "reused_runs": model_reused,
                    "missing_runs": model_missing,
                }
            )

    missing_items = total_items - total_reused
    est_seconds = round(missing_items * (total_audio_dur / max(len(valid_samples), 1)) * 0.35, 1)

    return {
        "dataset": {
            "id": ds["id"],
            "name": ds["name"],
            "version": ds["current_version"],
            "valid_samples": len(valid_samples),
            "excluded_samples": len(excluded_samples),
            "total_duration_s": round(total_audio_dur, 1),
        },
        "mode": mode,
        "config_columns": all_config_codes,
        "matrix": matrix_rows,
        "total_models": len(model_plans),
        "total_solutions": total_solutions,
        "total_items": total_items,
        "reused_items": total_reused,
        "missing_items": missing_items,
        "reuse_pct": round((total_reused / total_items) * 100.0, 1) if total_items > 0 else 0.0,
        "per_model_reuse": per_model_reuse,
        "est_seconds": est_seconds,
        "est_cost_usd": round(est_cost_usd, 4),
        "requires_cloud_confirm": len(cloud_models) > 0,
        "cloud_models": cloud_models,
    }


def start_benchmark(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a BenchmarkRun snapshot, expand all items, and launch background execution."""
    dataset_id = payload.get("dataset_id")
    if not dataset_id:
        raise BadRequestError("Thiếu dataset_id.")
    ds = get_dataset_detail(dataset_id)
    filters = payload.get("filters") or {}
    mode = str(payload.get("mode") or "batch")
    valid_samples, _ = _filter_dataset_samples(ds["samples"], filters)
    if not valid_samples:
        raise BadRequestError("Bộ dữ liệu không có mẫu âm thanh hợp lệ để chạy Benchmark.")

    model_plans: list[dict[str, Any]] = payload.get("model_plans") or []
    if not model_plans:
        raise BadRequestError("Vui lòng chọn ít nhất một mô hình.")

    options = payload.get("options") or {}
    only_missing = bool(options.get("only_missing", True))
    concurrency = max(1, min(8, int(options.get("concurrency", 2))))
    max_retries = max(0, min(5, int(options.get("max_retries", 2))))
    auto_html_report = bool(options.get("auto_html_report", True))
    confirm_cloud = bool(payload.get("confirm_cloud", False))

    expanded_solutions: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for plan in model_plans:
        mcfg = get_model(plan["model_id"])
        if mcfg["runtime_type"] == "cloud" and not confirm_cloud:
            raise BadRequestError(
                f"Benchmark sử dụng mô hình Cloud '{mcfg['display_name']}'. Vui lòng xác nhận chi phí trước khi chạy."
            )
        for cfg in plan.get("solutions") or [{"technique_ids": []}]:
            spec = build_solution_spec(
                mcfg["id"],
                cfg.get("technique_ids") or [],
                params_override=cfg.get("params_override"),
                mode=mode,
            )
            expanded_solutions.append((mcfg, spec))

    run_id = str(uuid.uuid4())
    now = utcnow_iso()
    env_info = {
        "os": platform.platform(),
        "python": platform.python_version(),
        "concurrency": concurrency,
        "resource": options.get("resource", "auto"),
    }

    plan_signature = json.dumps(
        {"filters": filters, "mode": mode, "model_plans": model_plans}, sort_keys=True, ensure_ascii=False
    )
    with get_conn() as conn:
        # Duplicate-job guard: the same plan on the same dataset version must not run twice concurrently.
        for act in conn.execute(
            "SELECT code, filter_json, mode, config_json FROM benchmark_runs "
            "WHERE dataset_id = ? AND dataset_version = ? AND status IN ('queued', 'running', 'paused', 'aggregating')",
            (ds["id"], ds["current_version"]),
        ).fetchall():
            act_cfg = json.loads(act["config_json"] or "{}")
            act_sig = json.dumps(
                {"filters": json.loads(act["filter_json"] or "{}"), "mode": act["mode"],
                 "model_plans": act_cfg.get("model_plans")},
                sort_keys=True, ensure_ascii=False,
            )
            if act_sig == plan_signature:
                raise ConflictError(f"Cấu hình này đang được chạy trong phiên {act['code']}. Hãy theo dõi phiên đó thay vì tạo trùng.")
        cnt = conn.execute("SELECT COUNT(*) FROM benchmark_runs").fetchone()[0]
        code = f"BM-{int(cnt) + 1:05d}"
        total_items = len(valid_samples) * len(expanded_solutions)
        conn.execute(
            """
            INSERT INTO benchmark_runs (
                id, code, dataset_id, dataset_version, filter_json, mode, status,
                total_items, reused_items, success_items, failed_items, running_items, pending_items, cancelled_items,
                config_json, env_json, options_json, summary_json, started_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'queued', ?, 0, 0, 0, 0, ?, 0, ?, ?, ?, '{}', ?, ?)
            """,
            (
                run_id, code, ds["id"], ds["current_version"],
                json.dumps(filters, ensure_ascii=False), mode,
                total_items, total_items,
                json.dumps(
                    {
                        "models": [p["model_id"] for p in model_plans],
                        "model_plans": model_plans,
                        "total_solutions": len(expanded_solutions),
                    },
                    ensure_ascii=False,
                ),
                json.dumps(env_info, ensure_ascii=False),
                json.dumps(
                    {
                        "only_missing": only_missing,
                        "concurrency": concurrency,
                        "max_retries": max_retries,
                        "auto_html_report": auto_html_report,
                        "resource": options.get("resource", "auto"),
                    },
                    ensure_ascii=False,
                ),
                now, now,
            ),
        )
        for sample in valid_samples:
            for mcfg, spec in expanded_solutions:
                item_id = str(uuid.uuid4())
                sol_label = f"{mcfg['display_name']} · {spec['config_label']}"
                conn.execute(
                    """
                    INSERT INTO benchmark_items (
                        id, benchmark_run_id, audio_sample_id, reference_version_id,
                        model_config_id, solution_key, solution_label, pipeline_json, pipeline_hash,
                        status, attempts
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', 0)
                    """,
                    (
                        item_id, run_id, sample["id"], sample.get("ref_id"),
                        mcfg["id"], spec["solution_key"], sol_label,
                        json.dumps(spec, ensure_ascii=False), spec["pipeline_hash"],
                    ),
                )
        log_audit(conn, "benchmark", run_id, "start", f"Khởi tạo {code} ({total_items} lượt)")

    _spawn_benchmark_worker(run_id)
    return get_benchmark_detail(run_id)


def _spawn_benchmark_worker(run_id: str) -> None:
    ctrl = _RunControl()
    with _CONTROLS_LOCK:
        if run_id in _ACTIVE_CONTROLS:
            raise ConflictError("Phiên Benchmark này đã có tiến trình đang xử lý (đang chạy hoặc tạm dừng).")
        _ACTIVE_CONTROLS[run_id] = ctrl
    t = threading.Thread(target=_run_benchmark_loop, args=(run_id, ctrl), daemon=True, name=f"bm-{run_id[:8]}")
    t.start()


def _sync_counts(conn: Any, run_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt FROM benchmark_items WHERE benchmark_run_id = ? GROUP BY status",
        (run_id,),
    ).fetchall()
    counts = {r["status"]: int(r["cnt"]) for r in rows}
    reused = counts.get("reused", 0)
    success = counts.get("success", 0)
    failed = counts.get("failed", 0)
    running = counts.get("running", 0)
    pending = counts.get("pending", 0)
    cancelled = counts.get("cancelled", 0)
    conn.execute(
        """
        UPDATE benchmark_runs
        SET reused_items = ?, success_items = ?, failed_items = ?,
            running_items = ?, pending_items = ?, cancelled_items = ?
        WHERE id = ?
        """,
        (reused, success, failed, running, pending, cancelled, run_id),
    )
    return {
        "reused": reused,
        "success": success,
        "failed": failed,
        "running": running,
        "pending": pending,
        "cancelled": cancelled,
    }


def _run_benchmark_loop(run_id: str, ctrl: _RunControl) -> None:
    try:
        with get_conn() as conn:
            bm = conn.execute("SELECT * FROM benchmark_runs WHERE id = ?", (run_id,)).fetchone()
            if not bm:
                return
            options = json.loads(bm["options_json"] or "{}")
            mode = bm["mode"]
            conn.execute("UPDATE benchmark_runs SET status = 'running' WHERE id = ?", (run_id,))

        only_missing = bool(options.get("only_missing", True))
        concurrency = max(1, min(8, int(options.get("concurrency", 2))))
        max_retries = max(0, min(5, int(options.get("max_retries", 2))))
        auto_html = bool(options.get("auto_html_report", True))

        with get_conn() as conn:
            pending_items = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM benchmark_items WHERE benchmark_run_id = ? AND status = 'pending' ORDER BY rowid ASC",
                    (run_id,),
                ).fetchall()
            ]

        def process_item(item: dict[str, Any]) -> None:
            ctrl.pause_event.wait()
            if ctrl.cancel_event.is_set():
                with get_conn() as conn:
                    conn.execute(
                        "UPDATE benchmark_items SET status = 'cancelled', finished_at = ? WHERE id = ?",
                        (utcnow_iso(), item["id"]),
                    )
                    _sync_counts(conn, run_id)
                return

            with get_conn() as conn:
                conn.execute(
                    "UPDATE benchmark_items SET status = 'running', started_at = ? WHERE id = ?",
                    (utcnow_iso(), item["id"]),
                )
                _sync_counts(conn, run_id)
                sample = conn.execute("SELECT * FROM audio_samples WHERE id = ?", (item["audio_sample_id"],)).fetchone()
                ref = conn.execute("SELECT * FROM reference_versions WHERE id = ?", (item["reference_version_id"],)).fetchone()
                if not ref:
                    ref = conn.execute(
                        "SELECT * FROM reference_versions WHERE audio_sample_id = ? AND is_active = 1",
                        (item["audio_sample_id"],),
                    ).fetchone()

            if not sample or not ref:
                with get_conn() as conn:
                    conn.execute(
                        "UPDATE benchmark_items SET status = 'failed', error_message = ?, finished_at = ? WHERE id = ?",
                        ("Thiếu mẫu âm thanh hoặc văn bản chuẩn", utcnow_iso(), item["id"]),
                    )
                    _sync_counts(conn, run_id)
                return

            mcfg = get_model(item["model_config_id"])
            spec = json.loads(item["pipeline_json"] or "{}")

            # Check reusable result
            if only_missing:
                with get_conn() as conn:
                    reusable = _find_reusable_run(
                        conn, sample["id"], mcfg["id"], mcfg["version"], item["pipeline_hash"], mode
                    )
                    if reusable:
                        # Check if evaluation for this reference version already exists; if not, re-score without STT!
                        ev = conn.execute(
                            "SELECT id FROM evaluations WHERE recognition_run_id = ? AND reference_version_id = ?",
                            (reusable["id"], ref["id"]),
                        ).fetchone()
                        if ev:
                            ev_id = ev["id"]
                        else:
                            hyp = reusable["processed_text"] or reusable["raw_text"] or ""
                            metrics = compute_alignment_and_metrics(ref["text"], hyp)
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
                                    ev_id, reusable["id"], sample["id"], ref["id"], metrics["scoring_version"],
                                    metrics["wer"], metrics["cer"], metrics["wer_strict"], metrics["cer_strict"],
                                    metrics["substitutions"], metrics["deletions"], metrics["insertions"],
                                    metrics["ref_words"], metrics["hyp_words"], metrics["char_errors"], metrics["ref_chars"],
                                    json.dumps(metrics["alignment"], ensure_ascii=False), utcnow_iso(),
                                ),
                            )
                        conn.execute(
                            """
                            UPDATE benchmark_items
                            SET status = 'reused', reused_from_run_id = ?, recognition_run_id = ?,
                                evaluation_id = ?, finished_at = ?
                            WHERE id = ?
                            """,
                            (reusable["id"], reusable["id"], ev_id, utcnow_iso(), item["id"]),
                        )
                        _sync_counts(conn, run_id)
                        return

            audio_path = Path(sample["normalized_path"] or sample["original_path"])
            attempts = 0
            last_res: dict[str, Any] = {}
            while attempts <= max_retries:
                if ctrl.cancel_event.is_set():
                    with get_conn() as conn:
                        conn.execute(
                            "UPDATE benchmark_items SET status = 'cancelled', attempts = ?, finished_at = ? WHERE id = ?",
                            (attempts, utcnow_iso(), item["id"]),
                        )
                        _sync_counts(conn, run_id)
                    return
                attempts += 1
                last_res = _execute_single_solution(
                    audio_path,
                    sample["id"],
                    mcfg,
                    spec,
                    mode=mode,
                    benchmark_run_id=run_id,
                    execution_concurrency=concurrency,
                    execution_resource=str(options.get("resource", "auto")),
                )
                if last_res.get("status") == "success":
                    break
                if attempts <= max_retries:
                    time.sleep(min(2.0 * attempts, 5.0))

            with get_conn() as conn:
                if last_res.get("status") == "success":
                    hyp = last_res.get("processed_text") or last_res.get("raw_text") or ""
                    metrics = compute_alignment_and_metrics(ref["text"], hyp)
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
                            ev_id, last_res["id"], sample["id"], ref["id"], metrics["scoring_version"],
                            metrics["wer"], metrics["cer"], metrics["wer_strict"], metrics["cer_strict"],
                            metrics["substitutions"], metrics["deletions"], metrics["insertions"],
                            metrics["ref_words"], metrics["hyp_words"], metrics["char_errors"], metrics["ref_chars"],
                            json.dumps(metrics["alignment"], ensure_ascii=False), utcnow_iso(),
                        ),
                    )
                    conn.execute(
                        """
                        UPDATE benchmark_items
                        SET status = 'success', attempts = ?, recognition_run_id = ?, evaluation_id = ?,
                            error_message = NULL, finished_at = ?
                        WHERE id = ?
                        """,
                        (attempts, last_res["id"], ev_id, utcnow_iso(), item["id"]),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE benchmark_items
                        SET status = 'failed', attempts = ?, recognition_run_id = ?,
                            error_message = ?, finished_at = ?
                        WHERE id = ?
                        """,
                        (attempts, last_res.get("id"), last_res.get("error_message") or "Lỗi nhận diện", utcnow_iso(), item["id"]),
                    )
                _sync_counts(conn, run_id)

        with ThreadPoolExecutor(max_workers=concurrency) as pool:
            futs = [pool.submit(process_item, it) for it in pending_items]
            for f in futs:
                f.result()

        # Aggregate final metrics
        with get_conn() as conn:
            conn.execute("UPDATE benchmark_runs SET status = 'aggregating' WHERE id = ?", (run_id,))
            counts = _sync_counts(conn, run_id)
            summary = _aggregate_benchmark_summary(conn, run_id)
            if ctrl.cancel_event.is_set():
                final_status = "cancelled"
            elif counts["failed"] == 0 and (counts["success"] + counts["reused"]) > 0:
                final_status = "completed"
            elif (counts["success"] + counts["reused"]) > 0:
                final_status = "partial"
            else:
                final_status = "failed"
            conn.execute(
                "UPDATE benchmark_runs SET status = ?, summary_json = ?, finished_at = ? WHERE id = ?",
                (final_status, json.dumps(summary, ensure_ascii=False), utcnow_iso(), run_id),
            )

        if auto_html:
            try:
                from app.benchmark.html_report import generate_and_save_html_report
                generate_and_save_html_report(run_id)
            except Exception as exc:  # noqa: BLE001
                log.warning("Auto HTML report generation failed for %s: %s", run_id, exc)
    finally:
        with _CONTROLS_LOCK:
            _ACTIVE_CONTROLS.pop(run_id, None)


def _aggregate_benchmark_summary(conn: Any, run_id: str) -> dict[str, Any]:
    """Compute exact corpus-level WER/CER (sum errors / sum ref words) per solution."""
    rows = conn.execute(
        """
        SELECT bi.solution_key, bi.solution_label, bi.model_config_id, bi.pipeline_json, bi.status AS item_status,
               bi.audio_sample_id, r.processing_s, r.rtf, r.ttft_ms, r.est_cost_usd, r.cpu_pct, r.ram_mb,
               r.execution_env_json, r.streaming_kind,
               a.duration_s,
               e.substitutions, e.deletions, e.insertions, e.ref_words, e.char_errors, e.ref_chars
        FROM benchmark_items bi
        LEFT JOIN recognition_runs r ON r.id = bi.recognition_run_id
        LEFT JOIN audio_samples a ON a.id = bi.audio_sample_id
        LEFT JOIN evaluations e ON e.id = bi.evaluation_id
        WHERE bi.benchmark_run_id = ?
        """,
        (run_id,),
    ).fetchall()

    bm_row = conn.execute("SELECT options_json FROM benchmark_runs WHERE id = ?", (run_id,)).fetchone()
    bm_opts = json.loads((bm_row["options_json"] if bm_row else None) or "{}")
    run_conc = int(bm_opts.get("concurrency", 1) or 1)
    run_res = str(bm_opts.get("resource", "auto") or "auto")

    by_sol: dict[str, dict[str, Any]] = {}
    total_items = len(rows)
    valid_eval_items = 0
    # per-solution, per-sample error counts, used to compare solutions on the SAME sample set only
    per_sample: dict[str, dict[str, tuple[int, int, int, int]]] = {}

    for r in rows:
        sk = r["solution_key"]
        if sk not in by_sol:
            pipe = json.loads(r["pipeline_json"] or "{}")
            by_sol[sk] = {
                "solution_key": sk,
                "solution_label": r["solution_label"],
                "model_config_id": r["model_config_id"],
                "config_code": pipe.get("config_code", "RAW"),
                "steps": pipe.get("steps") or [],
                "total": 0,
                "valid": 0,
                "failed": 0,
                "word_errors": 0,
                "ref_words": 0,
                "char_errors": 0,
                "ref_chars": 0,
                "rtfs": [],
                "ttfts": [],
                "proc_per_60s": [],
                "cpus": [],
                "cost_usd": 0.0,
                "perf_excluded": 0,
                "streaming_kinds": set(),
            }
        bucket = by_sol[sk]
        bucket["total"] += 1
        if r["item_status"] in ("success", "reused") and r["ref_words"]:
            valid_eval_items += 1
            bucket["valid"] += 1
            bucket["word_errors"] += int((r["substitutions"] or 0) + (r["deletions"] or 0) + (r["insertions"] or 0))
            bucket["ref_words"] += int(r["ref_words"] or 0)
            bucket["char_errors"] += int(r["char_errors"] or 0)
            bucket["ref_chars"] += int(r["ref_chars"] or 0)
            per_sample.setdefault(sk, {})[r["audio_sample_id"]] = (
                int((r["substitutions"] or 0) + (r["deletions"] or 0) + (r["insertions"] or 0)),
                int(r["ref_words"] or 0),
                int(r["char_errors"] or 0),
                int(r["ref_chars"] or 0),
            )
            if r["streaming_kind"]:
                bucket["streaming_kinds"].add(r["streaming_kind"])
            env = {}
            try:
                env = json.loads(r["execution_env_json"] or "{}")
            except (TypeError, ValueError):
                env = {}
            # Performance is only comparable under equivalent execution conditions: a result reused from a run
            # with different parallelism/resources keeps its accuracy but not its timing.
            perf_ok = (
                r["item_status"] == "success"
                or (int(env.get("concurrency", 0) or 0) == run_conc and str(env.get("resource", "")) == run_res)
            )
            if not perf_ok:
                bucket["perf_excluded"] += 1
            if perf_ok and r["rtf"] is not None:
                bucket["rtfs"].append(float(r["rtf"]))
                bucket["proc_per_60s"].append(float(r["rtf"]) * 60.0)
            if perf_ok and r["ttft_ms"] is not None:
                bucket["ttfts"].append(float(r["ttft_ms"]))
            if perf_ok and r["cpu_pct"] is not None:
                bucket["cpus"].append(float(r["cpu_pct"]))
            if r["est_cost_usd"] is not None:
                bucket["cost_usd"] += float(r["est_cost_usd"])
        elif r["item_status"] == "failed":
            bucket["failed"] += 1

    solutions_summary = []
    for b in by_sol.values():
        wer = round((b["word_errors"] / b["ref_words"]) * 100.0, 2) if b["ref_words"] > 0 else None
        cer = round((b["char_errors"] / b["ref_chars"]) * 100.0, 2) if b["ref_chars"] > 0 else None
        avg_rtf = round(statistics.mean(b["rtfs"]), 3) if b["rtfs"] else None
        med_sec_60 = round(statistics.median(b["proc_per_60s"]), 2) if b["proc_per_60s"] else None
        # nearest-rank p95
        _pp = sorted(b["proc_per_60s"])
        p95_sec_60 = round(_pp[max(0, math.ceil(0.95 * len(_pp)) - 1)], 2) if _pp else None
        med_ttft = round(statistics.median(b["ttfts"]), 1) if b["ttfts"] else None
        avg_cpu = round(statistics.mean(b["cpus"]), 1) if b["cpus"] else None
        cov = round((b["valid"] / b["total"]) * 100.0, 1) if b["total"] > 0 else 0.0
        solutions_summary.append(
            {
                "solution_key": b["solution_key"],
                "solution_label": b["solution_label"],
                "model_config_id": b["model_config_id"],
                "config_code": b["config_code"],
                "steps": b["steps"],
                "total": b["total"],
                "valid": b["valid"],
                "failed": b["failed"],
                "coverage_pct": cov,
                "wer": wer,
                "cer": cer,
                "word_errors": b["word_errors"],
                "ref_words": b["ref_words"],
                "avg_rtf": avg_rtf,
                "time_per_60s": med_sec_60,
                "p95_time_per_60s": p95_sec_60,
                "median_ttft_ms": med_ttft,
                "avg_cpu_pct": avg_cpu,
                "est_cost_usd": round(b["cost_usd"], 5),
                "perf_excluded": b["perf_excluded"],
                "streaming_kinds": sorted(b["streaming_kinds"]),
            }
        )

    # Fair comparison: the reference sample set is the one covered by the best-covered solution; only
    # solutions with a valid evaluation on ALL of it are ranked. Others are listed, never ranked.
    sets = {s_["solution_key"]: set(per_sample.get(s_["solution_key"], {}).keys()) for s_ in solutions_summary}
    ref_set: set[str] = max(sets.values(), key=len) if sets else set()
    common = ref_set
    all_samples = {r["audio_sample_id"] for r in rows}
    excluded_solutions = []
    for s_ in solutions_summary:
        m = per_sample.get(s_["solution_key"], {})
        if ref_set and ref_set <= sets[s_["solution_key"]]:
            we = sum(m[i][0] for i in ref_set)
            rw = sum(m[i][1] for i in ref_set)
            ce = sum(m[i][2] for i in ref_set)
            rc = sum(m[i][3] for i in ref_set)
            s_["wer_common"] = round(we / rw * 100.0, 2) if rw > 0 else None
            s_["cer_common"] = round(ce / rc * 100.0, 2) if rc > 0 else None
            s_["comparable"] = True
        else:
            s_["wer_common"] = None
            s_["cer_common"] = None
            s_["comparable"] = False
            excluded_solutions.append(
                {"solution_label": s_["solution_label"], "samples": len(sets[s_["solution_key"]] & ref_set),
                 "required": len(ref_set)}
            )

    ranked = [s for s in solutions_summary if s["wer_common"] is not None]
    ranked.sort(key=lambda s: (s["wer_common"], s["time_per_60s"] or 9999))
    for i, s_ in enumerate(ranked, start=1):
        s_["rank"] = i
    best = ranked[0] if ranked else None
    coverage_pct = round((valid_eval_items / total_items) * 100.0, 1) if total_items > 0 else 0.0
    fully_comparable = bool(all_samples) and len(common) == len(all_samples) and not excluded_solutions

    return {
        "coverage_pct": coverage_pct,
        "valid_eval_items": valid_eval_items,
        "total_items": total_items,
        "failed_items": sum(s_["failed"] for s_ in solutions_summary),
        "sample_count": len(all_samples),
        "common_sample_count": len(common),
        "fully_comparable": fully_comparable,
        "excluded_solutions": excluded_solutions,
        "ranking_basis": "all_samples" if fully_comparable else "common_samples",
        "best_wer": best["wer_common"] if best else None,
        "best_solution": best["solution_label"] if best else None,
        "solutions": solutions_summary,
    }


def pause_benchmark(run_id: str) -> dict[str, Any]:
    with _CONTROLS_LOCK:
        ctrl = _ACTIVE_CONTROLS.get(run_id)
    if not ctrl:
        raise ConflictError("Phiên Benchmark không còn đang chạy.")
    ctrl.pause_event.clear()
    with get_conn() as conn:
        conn.execute("UPDATE benchmark_runs SET status = 'paused' WHERE id = ?", (run_id,))
    return get_benchmark_detail(run_id)


def resume_benchmark(run_id: str) -> dict[str, Any]:
    with _CONTROLS_LOCK:
        ctrl = _ACTIVE_CONTROLS.get(run_id)
    if ctrl:
        ctrl.pause_event.set()
        with get_conn() as conn:
            conn.execute("UPDATE benchmark_runs SET status = 'running' WHERE id = ?", (run_id,))
    else:
        # Recover interrupted/paused benchmark by respawning worker for pending items
        with get_conn() as conn:
            row = conn.execute("SELECT status FROM benchmark_runs WHERE id = ?", (run_id,)).fetchone()
            if not row:
                raise NotFoundError(f"Không tìm thấy Benchmark '{run_id}'.")
            if row["status"] not in ("paused", "queued", "partial"):
                raise ConflictError(f"Không thể tiếp tục phiên ở trạng thái '{row['status']}'.")
        _spawn_benchmark_worker(run_id)
    return get_benchmark_detail(run_id)


def cancel_benchmark(run_id: str) -> dict[str, Any]:
    with _CONTROLS_LOCK:
        ctrl = _ACTIVE_CONTROLS.get(run_id)
    if ctrl:
        ctrl.cancel_event.set()
        ctrl.pause_event.set()
    with get_conn() as conn:
        conn.execute(
            "UPDATE benchmark_items SET status = 'cancelled', finished_at = ? WHERE benchmark_run_id = ? AND status = 'pending'",
            (utcnow_iso(), run_id),
        )
        _sync_counts(conn, run_id)
        conn.execute("UPDATE benchmark_runs SET status = 'cancelled', finished_at = ? WHERE id = ?", (utcnow_iso(), run_id))
    return get_benchmark_detail(run_id)


def retry_failed_items(run_id: str) -> dict[str, Any]:
    """Reset ONLY failed items back to pending and relaunch worker (AC-13)."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM benchmark_runs WHERE id = ?", (run_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy Benchmark '{run_id}'.")
        if row["status"] in ("running", "queued"):
            raise ConflictError("Phiên Benchmark đang chạy.")
        res = conn.execute(
            "UPDATE benchmark_items SET status = 'pending', error_message = NULL WHERE benchmark_run_id = ? AND status = 'failed'",
            (run_id,),
        )
        if res.rowcount == 0:
            raise BadRequestError("Không có lượt thất bại nào để chạy lại.")
        _sync_counts(conn, run_id)
        conn.execute("UPDATE benchmark_runs SET status = 'queued', finished_at = NULL WHERE id = ?", (run_id,))
        log_audit(conn, "benchmark", run_id, "retry_failed", f"Chạy lại {res.rowcount} lượt lỗi")
    _spawn_benchmark_worker(run_id)
    return get_benchmark_detail(run_id)


def recover_interrupted_benchmarks() -> None:
    """On backend startup, mark orphaned running items as pending and pause/recover cleanly."""
    with get_conn() as conn:
        stuck = conn.execute(
            "SELECT id FROM benchmark_runs WHERE status IN ('running', 'queued', 'aggregating')"
        ).fetchall()
        for row in stuck:
            bid = row["id"]
            conn.execute(
                "UPDATE benchmark_items SET status = 'pending' WHERE benchmark_run_id = ? AND status = 'running'",
                (bid,),
            )
            _sync_counts(conn, bid)
            conn.execute("UPDATE benchmark_runs SET status = 'paused' WHERE id = ?", (bid,))


def list_benchmarks(search: str = "", status: str = "", dataset_id: str = "") -> list[dict[str, Any]]:
    with get_conn() as conn:
        clauses = []
        params: list[Any] = []
        if search:
            clauses.append("(b.code LIKE ? OR d.name LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])
        if status and status != "all":
            clauses.append("b.status = ?")
            params.append(status)
        if dataset_id and dataset_id != "all":
            clauses.append("b.dataset_id = ?")
            params.append(dataset_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        rows = conn.execute(
            f"""
            SELECT b.*, d.name AS dataset_name
            FROM benchmark_runs b
            LEFT JOIN datasets d ON d.id = b.dataset_id
            {where}
            ORDER BY b.created_at DESC
            LIMIT 200
            """,
            params,
        ).fetchall()
        out = []
        for b in rows:
            cfg = json.loads(b["config_json"] or "{}")
            summ = json.loads(b["summary_json"] or "{}")
            total = int(b["total_items"] or 0)
            done = int(b["reused_items"] or 0) + int(b["success_items"] or 0) + int(b["failed_items"] or 0) + int(b["cancelled_items"] or 0)
            out.append(
                {
                    "id": b["id"],
                    "code": b["code"],
                    "dataset_id": b["dataset_id"],
                    "dataset_name": b["dataset_name"] or "",
                    "dataset_version": b["dataset_version"],
                    "mode": b["mode"],
                    "status": b["status"],
                    "total_items": total,
                    "reused_items": int(b["reused_items"] or 0),
                    "success_items": int(b["success_items"] or 0),
                    "failed_items": int(b["failed_items"] or 0),
                    "running_items": int(b["running_items"] or 0),
                    "pending_items": int(b["pending_items"] or 0),
                    "model_count": len(cfg.get("models") or []),
                    "solution_count": int(cfg.get("total_solutions") or 0),
                    "progress_pct": round((done / total) * 100.0, 1) if total > 0 else 0.0,
                    "coverage_pct": summ.get("coverage_pct"),
                    "best_wer": summ.get("best_wer"),
                    "best_solution": summ.get("best_solution"),
                    "has_report": bool(b["report_path"] and Path(b["report_path"]).exists()),
                    "created_at": b["created_at"],
                    "finished_at": b["finished_at"],
                }
            )
        return out


def get_benchmark_detail(run_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        b = conn.execute(
            """
            SELECT b.*, d.name AS dataset_name, d.slug AS dataset_slug
            FROM benchmark_runs b
            LEFT JOIN datasets d ON d.id = b.dataset_id
            WHERE b.id = ? OR b.code = ?
            """,
            (run_id, run_id),
        ).fetchone()
        if not b:
            raise NotFoundError(f"Không tìm thấy Benchmark '{run_id}'.")
        bid = b["id"]
        items = []
        for it in conn.execute(
            """
            SELECT bi.*, a.filename, a.duration_s, a.content_type, a.accent, a.environment,
                   rv.text AS ref_text,
                   r.raw_text, r.processed_text, r.ttft_ms, r.processing_s, r.rtf, r.est_cost_usd,
                   e.wer, e.cer, e.substitutions, e.deletions, e.insertions, e.ref_words, e.alignment_json
            FROM benchmark_items bi
            LEFT JOIN audio_samples a ON a.id = bi.audio_sample_id
            LEFT JOIN reference_versions rv ON rv.id = bi.reference_version_id
            LEFT JOIN recognition_runs r ON r.id = bi.recognition_run_id
            LEFT JOIN evaluations e ON e.id = bi.evaluation_id
            WHERE bi.benchmark_run_id = ?
            ORDER BY bi.rowid ASC
            """,
            (bid,),
        ).fetchall():
            d = dict(it)
            d["pipeline"] = json.loads(d.pop("pipeline_json", "{}") or "{}")
            d["alignment"] = json.loads(d.pop("alignment_json", "[]") or "[]")
            items.append(d)

        total = int(b["total_items"] or 0)
        done = int(b["reused_items"] or 0) + int(b["success_items"] or 0) + int(b["failed_items"] or 0) + int(b["cancelled_items"] or 0)
        return {
            "id": bid,
            "code": b["code"],
            "dataset_id": b["dataset_id"],
            "dataset_name": b["dataset_name"] or "",
            "dataset_slug": b["dataset_slug"] or "",
            "dataset_version": b["dataset_version"],
            "mode": b["mode"],
            "status": b["status"],
            "total_items": total,
            "reused_items": int(b["reused_items"] or 0),
            "success_items": int(b["success_items"] or 0),
            "failed_items": int(b["failed_items"] or 0),
            "running_items": int(b["running_items"] or 0),
            "pending_items": int(b["pending_items"] or 0),
            "cancelled_items": int(b["cancelled_items"] or 0),
            "progress_pct": round((done / total) * 100.0, 1) if total > 0 else 0.0,
            "config": json.loads(b["config_json"] or "{}"),
            "env": json.loads(b["env_json"] or "{}"),
            "options": json.loads(b["options_json"] or "{}"),
            "summary": json.loads(b["summary_json"] or "{}"),
            "has_report": bool(b["report_path"] and Path(b["report_path"]).exists()),
            "started_at": b["started_at"],
            "finished_at": b["finished_at"],
            "created_at": b["created_at"],
            "items": items,
        }
