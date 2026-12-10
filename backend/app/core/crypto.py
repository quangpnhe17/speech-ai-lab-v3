"""Credential encryption, secret masking/redaction, and endpoint SSRF validation.

Encryption key is kept separate from the SQLite database: either from the
``LAB_ENCRYPTION_KEY`` environment variable or a dedicated key file
``{DATA_DIR}/.master.key``. Secrets are never returned to the frontend or
written to logs/reports.
"""
from __future__ import annotations

import ipaddress
import json
import os
import socket
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import BadRequestError


def _load_or_create_master_key() -> bytes:
    env_key = os.environ.get("LAB_ENCRYPTION_KEY", "").strip()
    if env_key:
        return env_key.encode("utf-8")
    key_path = Path(get_settings().data_dir) / ".master.key"
    key_path.parent.mkdir(parents=True, exist_ok=True)
    if key_path.exists():
        raw = key_path.read_bytes().strip()
        if raw:
            return raw
    key = Fernet.generate_key()
    key_path.write_bytes(key)
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass
    return key


def _fernet() -> Fernet:
    return Fernet(_load_or_create_master_key())


def encrypt_credentials(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return _fernet().encrypt(raw).decode("ascii")


def decrypt_credentials(token: str | None) -> dict[str, Any]:
    if not token:
        return {}
    try:
        raw = _fernet().decrypt(token.encode("ascii"))
        data = json.loads(raw.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, ValueError, TypeError):
        return {}


def mask_secret(value: str | None) -> str:
    if not value:
        return ""
    s = str(value).strip()
    if len(s) <= 4:
        return "••••"
    if len(s) <= 10:
        return f"{s[:2]}••••{s[-2:]}"
    return f"{s[:4]}••••••{s[-4:]}"


def redact_text(text: str, secrets: Iterable[str]) -> str:
    out = text
    for sec in secrets:
        if sec and len(sec) >= 4:
            out = out.replace(sec, "[REDACTED]")
    return out


def validate_endpoint_url(url: str | None, *, allow_local: bool = False) -> str | None:
    """Validate custom provider endpoint URLs with SSRF guardrails."""
    if not url:
        return None
    u = url.strip()
    parsed = urlparse(u)
    if parsed.scheme not in ("https", "http"):
        raise BadRequestError("Endpoint URL must use http or https scheme.")
    if not allow_local and parsed.scheme != "https":
        raise BadRequestError("Cloud provider custom endpoints must use https.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise BadRequestError("Endpoint URL must include a valid hostname.")

    if not allow_local:
        if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local") or host.endswith(".internal"):
            raise BadRequestError(f"Blocked internal/local endpoint host '{host}' (SSRF protection).")
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                raise BadRequestError(f"Blocked non-public IP address '{host}' (SSRF protection).")
        except ValueError:
            # Hostname: resolve best-effort if DNS available, block link-local/metadata IPs
            try:
                infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
                for info in infos:
                    addr = info[4][0]
                    ip = ipaddress.ip_address(addr)
                    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                        raise BadRequestError(f"Endpoint host '{host}' resolved to blocked address (SSRF protection).")
            except socket.gaierror:
                # Offline/sandboxed environment: allow syntactically valid public HTTPS hostname
                pass
    return u
