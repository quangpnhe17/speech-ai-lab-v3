"""Encrypted Provider Connections & API Key management service.

Secrets are encrypted at rest with Fernet (``app.core.crypto``) and NEVER
returned in API responses, logs, or reports. Changing a key takes effect
immediately at runtime without restarting the backend.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from typing import Any

from app.core.crypto import (
    decrypt_credentials,
    encrypt_credentials,
    mask_secret,
    validate_endpoint_url,
)
from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.db.database import get_conn, log_audit, utcnow_iso

SUPPORTED_PROVIDERS = {
    "google_ai": {
        "label": "Google AI (Gemini)",
        "auth_modes": ["api_key"],
        "requires_region": False,
        "allow_local_endpoint": False,
    },
    "azure": {
        "label": "Microsoft Azure Speech",
        "auth_modes": ["api_key"],
        "requires_region": True,
        "allow_local_endpoint": False,
    },
    "aws": {
        "label": "Amazon Web Services (Transcribe)",
        "auth_modes": ["iam_chain", "access_key"],
        "requires_region": True,
        "allow_local_endpoint": False,
    },
    "openai": {
        "label": "OpenAI",
        "auth_modes": ["api_key"],
        "requires_region": False,
        "allow_local_endpoint": False,
    },
    "local_custom": {
        "label": "Local / Custom Endpoint",
        "auth_modes": ["none", "api_key"],
        "requires_region": False,
        "allow_local_endpoint": True,
    },
}


def _row_to_public(row: Any, model_count: int = 0) -> dict[str, Any]:
    return {
        "id": row["id"],
        "provider": row["provider"],
        "provider_label": SUPPORTED_PROVIDERS.get(row["provider"], {}).get("label", row["provider"]),
        "name": row["name"],
        "region": row["region"] or "",
        "endpoint": row["endpoint"] or "",
        "auth_mode": row["auth_mode"] or "api_key",
        "masked_key": row["masked_key"] or "",
        "has_credentials": bool(row["encrypted_credentials"]) or row["auth_mode"] == "iam_chain",
        "status": row["status"] or "unconfigured",
        "last_checked_at": row["last_checked_at"],
        "last_error": row["last_error"],
        "enabled": bool(row["enabled"]),
        "model_count": model_count,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def list_connections() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM connections ORDER BY created_at DESC").fetchall()
        counts = {
            r["connection_id"]: r["cnt"]
            for r in conn.execute(
                "SELECT connection_id, COUNT(*) AS cnt FROM model_configs WHERE connection_id IS NOT NULL GROUP BY connection_id"
            ).fetchall()
        }
        return [_row_to_public(r, counts.get(r["id"], 0)) for r in rows]


def get_connection(conn_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM connections WHERE id = ?", (conn_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy kết nối '{conn_id}'.")
        cnt = conn.execute(
            "SELECT COUNT(*) FROM model_configs WHERE connection_id = ?", (conn_id,)
        ).fetchone()[0]
        return _row_to_public(row, cnt)


def get_active_credentials(provider: str, connection_id: str | None = None) -> dict[str, Any] | None:
    """Internal backend-only helper returning decrypted credentials for runtime adapters."""
    with get_conn() as conn:
        if connection_id:
            row = conn.execute(
                "SELECT * FROM connections WHERE id = ? AND enabled = 1", (connection_id,)
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM connections WHERE provider = ? AND enabled = 1 ORDER BY updated_at DESC LIMIT 1",
                (provider,),
            ).fetchone()
        if not row:
            return None
        creds = decrypt_credentials(row["encrypted_credentials"])
        creds["region"] = row["region"] or creds.get("region") or ""
        creds["endpoint"] = row["endpoint"] or creds.get("endpoint") or ""
        creds["auth_mode"] = row["auth_mode"] or "api_key"
        return creds


def create_connection(payload: dict[str, Any]) -> dict[str, Any]:
    provider = str(payload.get("provider") or "").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise BadRequestError(f"Provider '{provider}' không được hỗ trợ.")
    spec = SUPPORTED_PROVIDERS[provider]
    name = str(payload.get("name") or "").strip()
    if not name:
        raise BadRequestError("Tên kết nối không được để trống.")

    region = str(payload.get("region") or "").strip()
    endpoint = validate_endpoint_url(
        payload.get("endpoint"), allow_local=bool(spec["allow_local_endpoint"])
    ) or ""
    auth_mode = str(payload.get("auth_mode") or spec["auth_modes"][0]).strip()
    if auth_mode not in spec["auth_modes"]:
        raise BadRequestError(f"Chế độ xác thực '{auth_mode}' không hợp lệ cho {provider}.")

    raw_creds: dict[str, str] = {}
    for field in ("api_key", "subscription_key", "access_key_id", "secret_access_key", "session_token", "s3_bucket"):
        val = payload.get(field)
        if val is not None and str(val).strip():
            raw_creds[field] = str(val).strip()

    primary_secret = (
        raw_creds.get("api_key")
        or raw_creds.get("subscription_key")
        or raw_creds.get("access_key_id")
        or ""
    )
    masked = mask_secret(primary_secret) if primary_secret else ("IAM Credential Chain" if auth_mode == "iam_chain" else "")
    enc = encrypt_credentials(raw_creds) if raw_creds else ""

    cid = str(uuid.uuid4())
    now = utcnow_iso()
    status = "configured" if (enc or auth_mode in ("iam_chain", "none")) else "unconfigured"
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO connections (
                id, provider, name, region, endpoint, auth_mode,
                encrypted_credentials, masked_key, status, enabled, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
            """,
            (cid, provider, name, region, endpoint, auth_mode, enc, masked, status, now, now),
        )
        # Auto-link unassigned models of this provider
        conn.execute(
            "UPDATE model_configs SET connection_id = ?, updated_at = ? WHERE provider = ? AND connection_id IS NULL",
            (cid, now, provider),
        )
        log_audit(conn, "connection", cid, "create", f"Tạo kết nối {name} ({provider})")
    return get_connection(cid)


def update_connection(conn_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM connections WHERE id = ?", (conn_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy kết nối '{conn_id}'.")
        spec = SUPPORTED_PROVIDERS.get(row["provider"], {"allow_local_endpoint": False})
        name = str(payload.get("name") or row["name"]).strip()
        region = str(payload.get("region") if "region" in payload else (row["region"] or "")).strip()
        endpoint = row["endpoint"] or ""
        if "endpoint" in payload:
            endpoint = validate_endpoint_url(
                payload.get("endpoint"), allow_local=bool(spec.get("allow_local_endpoint"))
            ) or ""
        auth_mode = str(payload.get("auth_mode") or row["auth_mode"] or "api_key").strip()
        enabled = int(bool(payload["enabled"])) if "enabled" in payload else int(row["enabled"])

        existing_creds = decrypt_credentials(row["encrypted_credentials"])
        updated_creds = dict(existing_creds)
        creds_changed = False
        for field in ("api_key", "subscription_key", "access_key_id", "secret_access_key", "session_token", "s3_bucket"):
            if field in payload and payload[field] is not None and str(payload[field]).strip():
                updated_creds[field] = str(payload[field]).strip()
                creds_changed = True

        enc = encrypt_credentials(updated_creds) if (creds_changed or existing_creds) else ""
        primary_secret = (
            updated_creds.get("api_key")
            or updated_creds.get("subscription_key")
            or updated_creds.get("access_key_id")
            or ""
        )
        masked = mask_secret(primary_secret) if primary_secret else (row["masked_key"] or "")
        now = utcnow_iso()
        conn.execute(
            """
            UPDATE connections
            SET name = ?, region = ?, endpoint = ?, auth_mode = ?,
                encrypted_credentials = ?, masked_key = ?, enabled = ?, updated_at = ?
            WHERE id = ?
            """,
            (name, region, endpoint, auth_mode, enc, masked, enabled, now, conn_id),
        )
        log_audit(conn, "connection", conn_id, "update", f"Cập nhật kết nối {name}")
    return get_connection(conn_id)


def delete_connection(conn_id: str) -> None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM connections WHERE id = ?", (conn_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy kết nối '{conn_id}'.")
        # Check if any active benchmark is using models linked to this connection
        active_bm = conn.execute(
            """
            SELECT COUNT(*) FROM benchmark_runs b
            JOIN benchmark_items bi ON bi.benchmark_run_id = b.id
            JOIN model_configs m ON m.id = bi.model_config_id
            WHERE m.connection_id = ? AND b.status IN ('queued', 'running', 'paused')
            """,
            (conn_id,),
        ).fetchone()[0]
        if active_bm > 0:
            raise ConflictError("Không thể xóa kết nối đang được sử dụng bởi phiên Benchmark đang chạy.")
        conn.execute("UPDATE model_configs SET connection_id = NULL WHERE connection_id = ?", (conn_id,))
        conn.execute("DELETE FROM connections WHERE id = ?", (conn_id,))
        log_audit(conn, "connection", conn_id, "delete", f"Xóa kết nối {row['name']}")


def test_connection(conn_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM connections WHERE id = ?", (conn_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy kết nối '{conn_id}'.")
        provider = row["provider"]
        creds = decrypt_credentials(row["encrypted_credentials"])
        region = row["region"] or ""
        endpoint = row["endpoint"] or ""
        auth_mode = row["auth_mode"] or "api_key"

    t0 = time.perf_counter()
    ok = False
    category = "ok"
    message = ""

    try:
        if provider == "google_ai":
            api_key = creds.get("api_key") or os.environ.get("GEMINI_API_KEY") or ""
            if not api_key:
                category, message = "auth", "Chưa nhập Google AI API Key."
            else:
                url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"
                req = urllib.request.Request(url, method="GET")
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if resp.status == 200:
                        ok, category, message = True, "ok", "Kết nối Google AI (Gemini) thành công."
        elif provider == "azure":
            key = creds.get("api_key") or creds.get("subscription_key") or ""
            if not key or not (region or endpoint):
                category, message = "auth", "Cần Azure Speech Key và Region hoặc Endpoint."
            else:
                url = f"{endpoint.rstrip('/')}/sts/v1.0/issueToken" if endpoint else f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken"
                req = urllib.request.Request(
                    url, data=b"", method="POST",
                    headers={"Ocp-Apim-Subscription-Key": key, "Content-Length": "0"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if resp.status == 200:
                        ok, category, message = True, "ok", f"Kết nối Azure Speech ({region or 'custom'}) thành công."
        elif provider == "aws":
            import boto3
            kwargs: dict[str, Any] = {"region_name": region or "ap-southeast-1"}
            if auth_mode == "access_key":
                if not creds.get("access_key_id") or not creds.get("secret_access_key"):
                    category, message = "auth", "Cần AWS Access Key ID và Secret Access Key."
                else:
                    kwargs["aws_access_key_id"] = creds["access_key_id"]
                    kwargs["aws_secret_access_key"] = creds["secret_access_key"]
                    if creds.get("session_token"):
                        kwargs["aws_session_token"] = creds["session_token"]
            if not message:
                sts = boto3.client("sts", **kwargs)
                ident = sts.get_caller_identity()
                ok, category = True, "ok"
                message = f"Xác thực AWS thành công (Account {str(ident.get('Account', ''))[-4:].rjust(12, '*')}, region {kwargs['region_name']})."
        elif provider == "openai":
            api_key = creds.get("api_key") or ""
            if not api_key:
                category, message = "auth", "Chưa nhập OpenAI API Key."
            else:
                req = urllib.request.Request(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    if resp.status == 200:
                        ok, category, message = True, "ok", "Kết nối OpenAI API thành công."
        else:
            if not endpoint:
                ok, category, message = True, "ok", "Kết nối Local nội bộ sẵn sàng."
            else:
                req = urllib.request.Request(endpoint, method="GET")
                with urllib.request.urlopen(req, timeout=8) as resp:
                    ok, category, message = resp.status < 500, "ok", f"Endpoint phản hồi HTTP {resp.status}."
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            category, message = "auth", f"Xác thực thất bại (HTTP {exc.code}): API Key hoặc quyền không hợp lệ."
        elif exc.code == 429:
            category, message = "quota", "Vượt quá giới hạn quota (HTTP 429)."
        elif exc.code == 404:
            category, message = "unsupported", "Endpoint hoặc Model không được hỗ trợ (HTTP 404)."
        else:
            category, message = "network", f"Lỗi phản hồi từ provider (HTTP {exc.code})."
    except Exception as exc:  # noqa: BLE001
        category, message = "network", f"Lỗi kết nối: {type(exc).__name__}."

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    now = utcnow_iso()
    new_status = "connected" if ok else "error"
    with get_conn() as conn:
        conn.execute(
            "UPDATE connections SET status = ?, last_checked_at = ?, last_error = ?, updated_at = ? WHERE id = ?",
            (new_status, now, None if ok else message, now, conn_id),
        )
        if ok:
            conn.execute(
                "UPDATE model_configs SET status = 'ready', updated_at = ? WHERE connection_id = ? AND status = 'unconfigured'",
                (now, conn_id),
            )
        log_audit(conn, "connection", conn_id, "test", f"Kiểm tra kết nối: {new_status} ({category})")

    return {
        "connection_id": conn_id,
        "ok": ok,
        "status": new_status,
        "category": category,
        "message": message,
        "latency_ms": latency_ms,
        "checked_at": now,
    }
