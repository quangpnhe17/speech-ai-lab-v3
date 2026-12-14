"""Model Catalog & Lifecycle service for Speech AI Lab V3 (SCR-07.1 / 07.4 / 07.5).

Combines persisted ``model_configs`` in SQLite with real runtime adapter status
from ``app.providers.registry`` and real measured performance from ``recognition_runs``.
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from app.audio.io import read_all
from app.core.errors import BadRequestError, NotFoundError
from app.db.database import get_conn, log_audit, utcnow_iso
from app.providers.registry import stt_providers
from app.providers.stt.base import STTOptions
from app.services.connections import get_connection
from app.services.techniques import list_techniques


def _provider_label(provider: str) -> str:
    return {
        "nvidia_local": "NVIDIA • Local",
        "google_ai": "Google AI",
        "azure": "Microsoft Azure",
        "aws": "Amazon Web Services",
        "vinai_local": "VinAI • Local",
        "g_group_local": "G-Group AI Lab • Local",
        "openai": "OpenAI",
        "local_custom": "Local / Custom",
    }.get(provider, provider)


def _compute_model_status(row: Any, adapters: dict[str, Any], conn_row: Any | None) -> tuple[str, str]:
    if not row["enabled"]:
        return "paused", "Mô hình đang tạm dừng."
    adapter = adapters.get(row["adapter_id"])
    if not adapter:
        return "error", f"Adapter '{row['adapter_id']}' chưa được cài đặt."
    if row["runtime_type"] == "local":
        ok, reason = adapter.is_configured()
        if ok:
            return "ready", "Mô hình sẵn sàng sử dụng trong các tính năng Thử nghiệm và Benchmark."
        return "unconfigured", reason
    if row["adapter_id"] == "openai-placeholder":
        ok, reason = adapter.is_configured()
        return "unconfigured", reason
    # Cloud model: check DB connection first, then adapter fallback
    if conn_row and conn_row["enabled"]:
        if conn_row["status"] == "connected":
            return "ready", "Đã kết nối và sẵn sàng."
        if conn_row["status"] == "configured":
            return "ready", "Đã cấu hình kết nối."
        if conn_row["status"] == "error":
            return "error", conn_row["last_error"] or "Kết nối đang gặp lỗi."
    ok, reason = adapter.is_configured()
    if not ok:
        return "unconfigured", reason
    if getattr(adapter, "capabilities", None) is not None and adapter.capabilities.native_streaming \
            and hasattr(adapter, "open_stream"):
        # A key alone does not grant Live/streaming access: verify with a no-audio session open (cached).
        h = _cached_health(adapter)
        if not h.get("ok"):
            return "error", h.get("detail") or "Không mở được phiên streaming."
    return "ready", _vi_reason(reason)


def _vi_reason(reason: str) -> str:
    """Adapters report in English; show the common readiness messages in Vietnamese on the web UI."""
    if reason.startswith("API key present"):
        return "Đã có API Key (kết nối thật được xác nhận khi bấm Kiểm tra mô hình)."
    return reason


_HEALTH_CACHE: dict[str, tuple[float, dict]] = {}
_HEALTH_TTL_S = 600.0


def _cached_health(adapter: Any) -> dict:
    import time as _t

    hit = _HEALTH_CACHE.get(adapter.id)
    if hit and _t.time() - hit[0] < _HEALTH_TTL_S:
        return hit[1]
    try:
        res = adapter.health_check()
    except Exception as exc:  # noqa: BLE001
        res = {"ok": False, "detail": f"{type(exc).__name__}: {exc}"}
    _HEALTH_CACHE[adapter.id] = (_t.time(), res)
    return res


def _measured_performance(conn: Any, model_config_id: str) -> dict[str, Any]:
    """Aggregate real measured metrics from valid completed recognition runs."""
    row = conn.execute(
        """
        SELECT
            COUNT(r.id) AS total_runs,
            AVG(r.rtf) AS avg_rtf,
            AVG(r.ttft_ms) AS avg_ttft_ms,
            AVG(r.processing_s) AS avg_processing_s,
            SUM(e.substitutions + e.deletions + e.insertions) AS total_word_errors,
            SUM(e.ref_words) AS total_ref_words,
            SUM(e.char_errors) AS total_char_errors,
            SUM(e.ref_chars) AS total_ref_chars,
            COUNT(e.id) AS eval_count
        FROM recognition_runs r
        LEFT JOIN evaluations e ON e.recognition_run_id = r.id
        WHERE r.model_config_id = ? AND r.status = 'success'
        """,
        (model_config_id,),
    ).fetchone()
    if not row or not row["total_runs"]:
        return {"has_data": False, "total_runs": 0, "eval_count": 0, "wer": None, "cer": None, "avg_rtf": None, "avg_ttft_ms": None}
    ref_w = row["total_ref_words"] or 0
    ref_c = row["total_ref_chars"] or 0
    wer = round((row["total_word_errors"] / ref_w) * 100.0, 2) if ref_w > 0 else None
    cer = round((row["total_char_errors"] / ref_c) * 100.0, 2) if ref_c > 0 else None
    return {
        "has_data": True,
        "total_runs": int(row["total_runs"]),
        "eval_count": int(row["eval_count"] or 0),
        "wer": wer,
        "cer": cer,
        "avg_rtf": round(float(row["avg_rtf"]), 3) if row["avg_rtf"] is not None else None,
        "avg_ttft_ms": round(float(row["avg_ttft_ms"]), 1) if row["avg_ttft_ms"] is not None else None,
        "avg_processing_s": round(float(row["avg_processing_s"]), 2) if row["avg_processing_s"] is not None else None,
    }


def _row_to_model_dto(conn: Any, row: Any, adapters: dict[str, Any]) -> dict[str, Any]:
    conn_row = None
    conn_public = None
    if row["connection_id"]:
        conn_row = conn.execute("SELECT * FROM connections WHERE id = ?", (row["connection_id"],)).fetchone()
        if conn_row:
            conn_public = {
                "id": conn_row["id"],
                "provider": conn_row["provider"],
                "name": conn_row["name"],
                "status": conn_row["status"],
                "region": conn_row["region"] or "",
                "masked_key": conn_row["masked_key"] or "",
            }
    status, status_reason = _compute_model_status(row, adapters, conn_row)
    adapter = adapters.get(row["adapter_id"])
    caps = adapter.capabilities.to_dict() if adapter else {}
    streaming_kind = (
        "native_streaming"
        if caps.get("native_streaming")
        else ("buffered_streaming" if caps.get("buffered_streaming") else "batch")
    )
    tech_ids = json.loads(row["compatible_techniques_json"] or "[]")
    all_techs = {t["id"]: t for t in list_techniques()}
    compat_techs = [
        {"id": tid, "short_code": all_techs[tid]["short_code"], "name": all_techs[tid]["name"]}
        for tid in tech_ids
        if tid in all_techs
    ]

    return {
        "id": row["id"],
        "provider": row["provider"],
        "provider_label": _provider_label(row["provider"]),
        "adapter_id": row["adapter_id"],
        "connection_id": row["connection_id"],
        "connection": conn_public,
        "model_id": row["model_id"],
        "version": row["version"],
        "display_name": row["display_name"],
        "description": row["description"] or "",
        "runtime_type": row["runtime_type"],
        "modes": json.loads(row["modes_json"] or '["batch"]'),
        "languages": json.loads(row["languages_json"] or '["Tiếng Việt"]'),
        "timeout_s": int(row["timeout_s"] or 120),
        "max_concurrency": int(row["max_concurrency"] or 1),
        "params": json.loads(row["params_json"] or "{}"),
        "compatible_techniques": compat_techs,
        "compatible_technique_ids": tech_ids,
        "capabilities": caps,
        "streaming_kind": streaming_kind,
        "enabled": bool(row["enabled"]),
        "status": status,
        "status_reason": status_reason,
        "last_test": json.loads(row["last_test_json"]) if row["last_test_json"] else None,
        "performance": _measured_performance(conn, row["id"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_models() -> list[dict[str, Any]]:
    adapters = stt_providers()
    with get_conn() as conn:
        rows = conn.execute(
            # ONNX Parakeet first: it is the default local runtime
            "SELECT * FROM model_configs ORDER BY CASE id WHEN 'parakeet-ctc-0.6b-vi-onnx' THEN 0 ELSE 1 END, created_at ASC"
        ).fetchall()
        return [_row_to_model_dto(conn, r, adapters) for r in rows]


def get_model(model_config_id: str) -> dict[str, Any]:
    adapters = stt_providers()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM model_configs WHERE id = ?", (model_config_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mô hình '{model_config_id}'.")
        return _row_to_model_dto(conn, row, adapters)


def create_model(payload: dict[str, Any]) -> dict[str, Any]:
    adapters = stt_providers()
    adapter_id = str(payload.get("adapter_id") or "").strip()
    if adapter_id not in adapters:
        raise BadRequestError(f"Adapter '{adapter_id}' không tồn tại. Khả dụng: {list(adapters.keys())}")
    display_name = str(payload.get("display_name") or "").strip()
    model_id = str(payload.get("model_id") or "").strip()
    if not display_name or not model_id:
        raise BadRequestError("Tên hiển thị và Model ID không được để trống.")

    adapter = adapters[adapter_id]
    conn_id = payload.get("connection_id") or None
    if conn_id:
        get_connection(conn_id)  # validates existence

    mid = str(payload.get("id") or uuid.uuid4())
    now = utcnow_iso()
    compat_ids = payload.get("compatible_technique_ids") or [t["id"] for t in list_techniques()]
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO model_configs (
                id, provider, adapter_id, connection_id, model_id, version, display_name, description,
                runtime_type, modes_json, languages_json, timeout_s, max_concurrency,
                params_json, compatible_techniques_json, enabled, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', ?, ?)
            """,
            (
                mid,
                str(payload.get("provider") or adapter.vendor.lower()),
                adapter_id,
                conn_id,
                model_id,
                str(payload.get("version") or "v1.0"),
                display_name,
                str(payload.get("description") or ""),
                adapter.provider_type,
                json.dumps(payload.get("modes") or ["batch"], ensure_ascii=False),
                json.dumps(payload.get("languages") or ["Tiếng Việt"], ensure_ascii=False),
                int(payload.get("timeout_s") or 120),
                int(payload.get("max_concurrency") or 1),
                json.dumps(payload.get("params") or {}, ensure_ascii=False),
                json.dumps(compat_ids, ensure_ascii=False),
                int(bool(payload.get("enabled", True))),
                now,
                now,
            ),
        )
        log_audit(conn, "model", mid, "create", f"Thêm mô hình {display_name} ({model_id})")
    return get_model(mid)


def update_model(model_config_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM model_configs WHERE id = ?", (model_config_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mô hình '{model_config_id}'.")
        now = utcnow_iso()
        conn.execute(
            """
            UPDATE model_configs
            SET display_name = ?, model_id = ?, version = ?, description = ?,
                connection_id = ?, modes_json = ?, languages_json = ?,
                timeout_s = ?, max_concurrency = ?, params_json = ?,
                compatible_techniques_json = ?, enabled = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                str(payload.get("display_name") or row["display_name"]).strip(),
                str(payload.get("model_id") or row["model_id"]).strip(),
                str(payload.get("version") or row["version"]).strip(),
                str(payload.get("description") if "description" in payload else (row["description"] or "")),
                payload["connection_id"] if "connection_id" in payload else row["connection_id"],
                json.dumps(payload["modes"], ensure_ascii=False) if "modes" in payload else row["modes_json"],
                json.dumps(payload["languages"], ensure_ascii=False) if "languages" in payload else row["languages_json"],
                int(payload["timeout_s"]) if "timeout_s" in payload else int(row["timeout_s"]),
                int(payload["max_concurrency"]) if "max_concurrency" in payload else int(row["max_concurrency"]),
                json.dumps(payload["params"], ensure_ascii=False) if "params" in payload else row["params_json"],
                json.dumps(payload["compatible_technique_ids"], ensure_ascii=False)
                if "compatible_technique_ids" in payload
                else row["compatible_techniques_json"],
                int(bool(payload["enabled"])) if "enabled" in payload else int(row["enabled"]),
                now,
                model_config_id,
            ),
        )
        log_audit(conn, "model", model_config_id, "update", f"Cập nhật mô hình {model_config_id}")
    return get_model(model_config_id)


def test_model_recognition(model_config_id: str, *, confirm_cloud: bool = False) -> dict[str, Any]:
    """Run a real recognition test using an existing sample audio file."""
    model = get_model(model_config_id)
    adapters = stt_providers()
    adapter = adapters.get(model["adapter_id"])
    if not adapter:
        raise BadRequestError(f"Adapter '{model['adapter_id']}' không khả dụng.")
    if model["runtime_type"] == "cloud" and not confirm_cloud:
        raise BadRequestError("Mô hình Cloud có thể phát sinh chi phí API. Vui lòng xác nhận trước khi kiểm tra.")

    # Find an existing short audio sample (prefer vivos-test or any audio_samples entry)
    sample_audio_path: Path | None = None
    sample_name = "synthetic_tone.wav"
    with get_conn() as conn:
        srow = conn.execute(
            "SELECT filename, normalized_path, original_path FROM audio_samples WHERE duration_s > 0 AND duration_s <= 15 ORDER BY duration_s ASC LIMIT 1"
        ).fetchone()
        if srow:
            for cand in (srow["normalized_path"], srow["original_path"]):
                if cand and Path(cand).exists():
                    sample_audio_path = Path(cand)
                    sample_name = srow["filename"]
                    break

    if sample_audio_path and sample_audio_path.exists():
        audio, sr = read_all(sample_audio_path)
    else:
        sr = 16000
        t = np.linspace(0, 1.0, sr, dtype=np.float32)
        audio = (0.05 * np.sin(2 * np.pi * 440 * t)).astype(np.float32)

    t0 = time.perf_counter()
    ok = False
    transcript = ""
    error_msg = None
    try:
        opts = STTOptions(language="vi", model=model["model_id"])
        res = adapter.transcribe(audio, sr, opts)
        transcript = res.text or ""
        ok = True
    except Exception as exc:  # noqa: BLE001
        error_msg = str(exc)

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    now = utcnow_iso()
    test_result = {
        "ok": ok,
        "sample_name": sample_name,
        "transcript": transcript,
        "latency_ms": latency_ms,
        "error": error_msg,
        "tested_at": now,
    }
    with get_conn() as conn:
        conn.execute(
            "UPDATE model_configs SET last_test_json = ?, status = ?, updated_at = ? WHERE id = ?",
            (json.dumps(test_result, ensure_ascii=False), "ready" if ok else "error", now, model_config_id),
        )
        log_audit(conn, "model", model_config_id, "test", f"Kiểm tra nhận diện: {'OK' if ok else 'ERROR'}")
    return test_result
