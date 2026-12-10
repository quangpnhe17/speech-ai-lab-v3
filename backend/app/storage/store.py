"""Local filesystem storage. No database in v1.

Layout (under DATA_DIR): recordings/, uploads/, transcriptions/, benchmarks/, summaries/,
diarizations/, tts/, jobs/. Every entity lives in ``{kind}/{uuid}/``; ids are validated as UUIDs so
user input can never escape the data directory (path traversal protection).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError

KINDS = ("recordings", "uploads", "transcriptions", "benchmarks", "summaries", "diarizations", "tts", "jobs")
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_SAFE_NAME_RE = re.compile(r"[^\w.\- ]+", re.UNICODE)
_lock = threading.RLock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id() -> str:
    return str(uuid.uuid4())


def validate_id(entity_id: str) -> str:
    if not isinstance(entity_id, str) or not _UUID_RE.match(entity_id):
        raise AppError("Invalid id format (UUID expected)", code="invalid_id", status_code=400)
    return entity_id


def safe_filename(name: str, default: str = "file") -> str:
    """Strip directories and dangerous characters from a client supplied filename."""
    base = os.path.basename((name or "").replace("\\", "/"))
    base = _SAFE_NAME_RE.sub("_", base).strip(" .")
    return (base or default)[:120]


def data_dir() -> Path:
    return get_settings().data_dir


def ensure_layout() -> None:
    for k in KINDS:
        (data_dir() / k).mkdir(parents=True, exist_ok=True)


def entity_dir(kind: str, entity_id: str, create: bool = False) -> Path:
    if kind not in KINDS:
        raise ValueError(kind)
    validate_id(entity_id)
    p = (data_dir() / kind / entity_id).resolve()
    if data_dir() not in p.parents:
        raise AppError("Path escapes data dir", code="invalid_path")
    if create:
        p.mkdir(parents=True, exist_ok=True)
    elif not p.is_dir():
        raise NotFoundError(f"{kind[:-1]} {entity_id} not found")
    return p


def write_json(path: Path, obj: Any) -> None:
    """Atomic JSON write (tmp file + replace) so readers never see a half written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2, default=str)
        with _lock:
            os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def read_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def list_entities(kind: str, meta_file: str = "metadata.json", limit: int = 200) -> list[dict]:
    base = data_dir() / kind
    if not base.is_dir():
        return []
    out = []
    for d in base.iterdir():
        if d.is_dir() and _UUID_RE.match(d.name):
            meta = read_json(d / meta_file)
            if meta:
                out.append(meta)
    out.sort(key=lambda m: m.get("created_at", ""), reverse=True)
    return out[:limit]


def delete_entity(kind: str, entity_id: str) -> None:
    p = entity_dir(kind, entity_id)
    shutil.rmtree(p)


def dir_size_bytes(p: Path) -> int:
    total = 0
    for root, _, files in os.walk(p):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                pass
    return total


def storage_usage() -> dict:
    usage = {k: dir_size_bytes(data_dir() / k) for k in KINDS}
    total = sum(usage.values())
    limit = int(get_settings().storage_limit_gb * 1024 ** 3)
    return {"by_kind_bytes": usage, "total_bytes": total, "limit_bytes": limit,
            "free_disk_bytes": shutil.disk_usage(data_dir()).free}


def check_storage_quota(extra_bytes: int = 0) -> None:
    u = storage_usage()
    if u["total_bytes"] + extra_bytes > u["limit_bytes"]:
        raise AppError("Storage limit reached. Delete old recordings/benchmarks or raise STORAGE_LIMIT_GB.",
                       code="storage_limit", status_code=507, details=u)


def cleanup_older_than(kind: str, days: int) -> list[str]:
    """Delete entities of ``kind`` created more than ``days`` days ago. Returns deleted ids."""
    deleted = []
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    base = data_dir() / kind
    for d in base.iterdir() if base.is_dir() else []:
        if d.is_dir() and _UUID_RE.match(d.name) and d.stat().st_mtime < cutoff:
            shutil.rmtree(d, ignore_errors=True)
            deleted.append(d.name)
    return deleted
