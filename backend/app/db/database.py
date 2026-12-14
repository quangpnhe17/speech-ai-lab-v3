"""SQLite database management, schema migrations, and non-destructive legacy sync.

Stores Speech AI Lab V3 entities in ``{DATA_DIR}/lab_v3.db`` using WAL mode.
Existing JSON/filesystem data in ``{DATA_DIR}`` is never deleted or overwritten;
on startup, existing datasets are synced read-only into SQLite so they are
immediately available in V3 screens.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.core.config import get_settings

log = logging.getLogger(__name__)
_INIT_LOCK = threading.RLock()
_INITIALIZED_PATHS: set[str] = set()


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def db_path() -> Path:
    p = Path(get_settings().data_dir) / "lab_v3.db"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    path = db_path()
    ensure_db_initialized()
    conn = sqlite3.connect(str(path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS connections (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    name TEXT NOT NULL,
    region TEXT DEFAULT '',
    endpoint TEXT DEFAULT '',
    auth_mode TEXT DEFAULT 'api_key',
    encrypted_credentials TEXT DEFAULT '',
    masked_key TEXT DEFAULT '',
    status TEXT DEFAULT 'unconfigured',
    last_checked_at TEXT,
    last_error TEXT,
    enabled INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS model_configs (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    adapter_id TEXT NOT NULL,
    connection_id TEXT REFERENCES connections(id) ON DELETE SET NULL,
    model_id TEXT NOT NULL,
    version TEXT NOT NULL DEFAULT 'v1.0',
    display_name TEXT NOT NULL,
    description TEXT DEFAULT '',
    runtime_type TEXT NOT NULL DEFAULT 'local',
    modes_json TEXT NOT NULL DEFAULT '["batch"]',
    languages_json TEXT NOT NULL DEFAULT '["vi-VN"]',
    timeout_s INTEGER DEFAULT 120,
    max_concurrency INTEGER DEFAULT 2,
    params_json TEXT NOT NULL DEFAULT '{}',
    compatible_techniques_json TEXT NOT NULL DEFAULT '[]',
    enabled INTEGER DEFAULT 1,
    status TEXT DEFAULT 'ready',
    last_test_json TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audio_samples (
    id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_ref_id TEXT DEFAULT '',
    filename TEXT NOT NULL,
    original_path TEXT NOT NULL,
    normalized_path TEXT DEFAULT '',
    sha256 TEXT DEFAULT '',
    duration_s REAL DEFAULT 0.0,
    sample_rate INTEGER DEFAULT 16000,
    channels INTEGER DEFAULT 1,
    format TEXT DEFAULT 'wav',
    content_type TEXT DEFAULT 'unknown',
    accent TEXT DEFAULT 'unknown',
    environment TEXT DEFAULT 'unknown',
    speaker_count TEXT DEFAULT '1',
    speaking_rate TEXT DEFAULT 'unknown',
    topic TEXT DEFAULT '',
    source_label TEXT DEFAULT '',
    evaluated INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audio_samples_sha ON audio_samples(sha256);
CREATE INDEX IF NOT EXISTS idx_audio_samples_eval ON audio_samples(evaluated);

CREATE TABLE IF NOT EXISTS reference_versions (
    id TEXT PRIMARY KEY,
    audio_sample_id TEXT NOT NULL REFERENCES audio_samples(id) ON DELETE CASCADE,
    version INTEGER NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    origin TEXT NOT NULL DEFAULT 'manual',
    notes TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ref_audio ON reference_versions(audio_sample_id);

CREATE TABLE IF NOT EXISTS experiment_sessions (
    id TEXT PRIMARY KEY,
    code TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'live',
    audio_sample_id TEXT REFERENCES audio_samples(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    eval_status TEXT NOT NULL DEFAULT 'not_evaluated',
    selected_models_json TEXT NOT NULL DEFAULT '[]',
    configs_json TEXT NOT NULL DEFAULT '[]',
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recognition_runs (
    id TEXT PRIMARY KEY,
    session_id TEXT REFERENCES experiment_sessions(id) ON DELETE SET NULL,
    benchmark_run_id TEXT,
    audio_sample_id TEXT NOT NULL REFERENCES audio_samples(id) ON DELETE CASCADE,
    model_config_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT 'v1.0',
    solution_key TEXT NOT NULL,
    solution_label TEXT NOT NULL DEFAULT '',
    pipeline_json TEXT NOT NULL DEFAULT '{}',
    pipeline_hash TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT 'batch',
    streaming_kind TEXT NOT NULL DEFAULT 'batch',
    status TEXT NOT NULL DEFAULT 'pending',
    raw_text TEXT DEFAULT '',
    processed_text TEXT DEFAULT '',
    segments_json TEXT DEFAULT '[]',
    words_json TEXT DEFAULT '[]',
    ttft_ms REAL,
    finalization_ms REAL,
    processing_s REAL,
    rtf REAL,
    cpu_pct REAL,
    ram_mb REAL,
    gpu_pct REAL,
    vram_mb REAL,
    est_cost_usd REAL,
    error_code TEXT,
    error_message TEXT,
    execution_env_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rec_cache ON recognition_runs(audio_sample_id, model_config_id, pipeline_hash, mode, status);
CREATE INDEX IF NOT EXISTS idx_rec_session ON recognition_runs(session_id);
CREATE INDEX IF NOT EXISTS idx_rec_benchmark ON recognition_runs(benchmark_run_id);

CREATE TABLE IF NOT EXISTS run_speakers (
    run_id TEXT PRIMARY KEY REFERENCES recognition_runs(id) ON DELETE CASCADE,
    method TEXT NOT NULL,
    speakers_json TEXT NOT NULL,
    utterances_json TEXT NOT NULL,
    granularity TEXT,
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluations (
    id TEXT PRIMARY KEY,
    recognition_run_id TEXT NOT NULL REFERENCES recognition_runs(id) ON DELETE CASCADE,
    audio_sample_id TEXT NOT NULL REFERENCES audio_samples(id) ON DELETE CASCADE,
    reference_version_id TEXT NOT NULL REFERENCES reference_versions(id) ON DELETE CASCADE,
    scoring_version TEXT NOT NULL DEFAULT 'vi-nfc-syllable-v1',
    wer REAL,
    cer REAL,
    wer_strict REAL,
    cer_strict REAL,
    substitutions INTEGER DEFAULT 0,
    deletions INTEGER DEFAULT 0,
    insertions INTEGER DEFAULT 0,
    ref_words INTEGER DEFAULT 0,
    hyp_words INTEGER DEFAULT 0,
    char_errors INTEGER DEFAULT 0,
    ref_chars INTEGER DEFAULT 0,
    alignment_json TEXT DEFAULT '[]',
    punct_metrics_json TEXT DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_eval_run ON evaluations(recognition_run_id);

CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY,
    slug TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    purpose TEXT DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    source_label TEXT DEFAULT '',
    is_standard INTEGER DEFAULT 0,
    current_version TEXT NOT NULL DEFAULT 'v1.0',
    archived INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dataset_versions (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    version TEXT NOT NULL,
    notes TEXT DEFAULT '',
    changes_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS dataset_memberships (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    dataset_version TEXT NOT NULL,
    audio_sample_id TEXT NOT NULL REFERENCES audio_samples(id) ON DELETE CASCADE,
    added_at TEXT NOT NULL,
    UNIQUE(dataset_id, dataset_version, audio_sample_id)
);

CREATE INDEX IF NOT EXISTS idx_ds_mem ON dataset_memberships(dataset_id, dataset_version);

CREATE TABLE IF NOT EXISTS benchmark_runs (
    id TEXT PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    dataset_id TEXT NOT NULL REFERENCES datasets(id),
    dataset_version TEXT NOT NULL,
    filter_json TEXT NOT NULL DEFAULT '{}',
    mode TEXT NOT NULL DEFAULT 'batch',
    status TEXT NOT NULL DEFAULT 'draft',
    total_items INTEGER DEFAULT 0,
    reused_items INTEGER DEFAULT 0,
    success_items INTEGER DEFAULT 0,
    failed_items INTEGER DEFAULT 0,
    running_items INTEGER DEFAULT 0,
    pending_items INTEGER DEFAULT 0,
    cancelled_items INTEGER DEFAULT 0,
    config_json TEXT NOT NULL DEFAULT '{}',
    env_json TEXT NOT NULL DEFAULT '{}',
    options_json TEXT NOT NULL DEFAULT '{}',
    summary_json TEXT NOT NULL DEFAULT '{}',
    report_path TEXT DEFAULT '',
    started_at TEXT,
    finished_at TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS benchmark_items (
    id TEXT PRIMARY KEY,
    benchmark_run_id TEXT NOT NULL REFERENCES benchmark_runs(id) ON DELETE CASCADE,
    audio_sample_id TEXT NOT NULL REFERENCES audio_samples(id),
    reference_version_id TEXT,
    model_config_id TEXT NOT NULL,
    solution_key TEXT NOT NULL,
    solution_label TEXT NOT NULL DEFAULT '',
    pipeline_json TEXT NOT NULL DEFAULT '{}',
    pipeline_hash TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER DEFAULT 0,
    reused_from_run_id TEXT,
    recognition_run_id TEXT,
    evaluation_id TEXT,
    error_message TEXT,
    started_at TEXT,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_bm_items_run ON benchmark_items(benchmark_run_id);

CREATE TABLE IF NOT EXISTS audit_logs (
    id TEXT PRIMARY KEY,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    action TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
"""


DEFAULT_MODELS: list[dict[str, Any]] = [
    {
        "id": "gipformer1.5-68m-rnnt",
        "provider": "g_group_local",
        "adapter_id": "gipformer1.5-68m-rnnt",
        "model_id": "g-group-ai-lab/gipformer1.5-68M-rnnt",
        "version": "1.5-68M",
        "display_name": "Gipformer 1.5 68M RNN-T",
        "description": "Mô hình Zipformer RNN-T 68M tối ưu cho tiếng Việt (sherpa-onnx int8), chạy nội bộ nhẹ và nhanh.",
        "runtime_type": "local",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt"],
        "timeout_s": 120,
        "max_concurrency": 1,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "chunk_overlap",
            "transcript_postprocess",
        ],
    },
    {
        "id": "openai-placeholder",
        "provider": "openai",
        "adapter_id": "openai-placeholder",
        "model_id": "gpt-4o-transcribe",
        "version": "placeholder",
        "display_name": "OpenAI STT (Placeholder)",
        "description": "Placeholder cấu hình API Key OpenAI (chưa bật gọi nhận diện trực tiếp).",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 2,
        "enabled": 0,
        "compatible_techniques": [],
    },
    {
        # Same checkpoint as "parakeet-ctc-0.6b-vi", run on ONNX Runtime (exported by
        # scripts/export_parakeet_onnx.py; transcripts verified identical to the PyTorch/NeMo path).
        "id": "parakeet-ctc-0.6b-vi-onnx",
        "provider": "nvidia_local",
        "adapter_id": "parakeet-ctc-0.6b-vi-onnx",
        "model_id": "nvidia/parakeet-ctc-0.6b-Vietnamese",
        "version": "v1.0-onnx",
        "display_name": "Parakeet Vietnamese (ONNX)",
        "description": "Parakeet CTC 0.6B tiếng Việt chạy bằng ONNX Runtime (không cần NeMo/PyTorch khi suy luận), "
                       "cùng trọng số với bản PyTorch.",
        "runtime_type": "local",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt"],
        "timeout_s": 120,
        "max_concurrency": 1,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "chunk_overlap",
            "transcript_postprocess",
        ],
    },
    {
        # Baseline of the current Trí Đức system (Phase 1): Gemini generateContent on FIXED 10 s chunks.
        # Fixed on purpose — it reproduces production behaviour as the comparison baseline.
        "id": "triduc-phase1",
        "provider": "google_ai",
        "adapter_id": "gemini",
        "model_id": "gemini-3.5-flash-lite",
        "version": "phase1",
        "display_name": "TriDuc Phase 1",
        "description": "Baseline hệ thống Trí Đức giai đoạn 1: gửi audio cho Gemini theo đoạn cố định 10 giây "
                       "(streaming mô phỏng). Cấu hình cố định để làm mốc so sánh.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt"],
        "timeout_s": 120,
        "max_concurrency": 3,
        "params": {
            "fixed_chunk_seconds": 10,
            "live": {"strategy": "fixed", "chunk_seconds": 10, "partials": False},
        },
        "compatible_techniques": [],  # fixed baseline: RAW only
    },
    {
        "id": "gemini-live",
        "provider": "google_ai",
        "adapter_id": "gemini-live",
        "model_id": "gemini-3.5-transcribe-live",
        "version": "live",
        "display_name": "Gemini Live",
        "description": "Streaming thực qua Gemini Live API: audio gửi liên tục, chữ tạm thời và chữ chốt trả về "
                       "theo thời gian thực. Cần API key được cấp quyền Live API.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 2,
        "compatible_techniques": [],
    },
    {
        "id": "parakeet-ctc-0.6b-vi",
        "provider": "nvidia_local",
        "adapter_id": "parakeet-ctc-0.6b-vi",
        "model_id": "nvidia/parakeet-ctc-0.6b-Vietnamese",
        "version": "v1.0",
        "display_name": "Parakeet Vietnamese (PyTorch)",
        "description": "Mô hình mã nguồn mở NVIDIA NeMo tối ưu cho nhận diện tiếng Việt, chạy nội bộ trên CPU/GPU.",
        "runtime_type": "local",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt"],
        "timeout_s": 120,
        "max_concurrency": 1,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "chunk_overlap",
            "transcript_postprocess",
        ],
    },
    {
        "id": "gemini",
        "provider": "google_ai",
        "adapter_id": "gemini",
        "model_id": "gemini-3.5-flash-lite",
        "version": "v3.5",
        "display_name": "Gemini 3.5 Flash Lite",
        "description": "Mô hình AI đa phương thức của Google, nhận diện tiếng Việt độ chính xác cao qua API Cloud.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 3,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "chunk_overlap",
            "transcript_postprocess",
        ],
    },
    {
        "id": "gemini-3.5-transcribe",
        "provider": "google_ai",
        "adapter_id": "gemini",
        "model_id": "gemini-3.5-transcribe",
        "version": "v3.5",
        "display_name": "Gemini 3.5 Transcribe",
        "description": "Model chuyên nhận diện giọng nói của Google (cùng API Gemini), dùng để so sánh với Gemini 3.5 Flash Lite.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 3,
        "compatible_techniques": ["denoise_spectral", "audio_normalize", "vad_chunking", "chunk_overlap",
                                  "transcript_postprocess"],
    },
    {
        "id": "gemini-transcribe-1",
        "provider": "google_ai",
        "adapter_id": "gemini",
        "model_id": "gemini-transcribe-1",
        "version": "v1",
        "display_name": "Gemini Transcribe 1",
        "description": "Model chuyên nhận diện giọng nói thế hệ mới của Google (cùng API Gemini).",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 3,
        "compatible_techniques": ["denoise_spectral", "audio_normalize", "vad_chunking", "chunk_overlap",
                                  "transcript_postprocess"],
    },
    {
        "id": "gemini-3.8-flash",
        "provider": "google_ai",
        "adapter_id": "gemini",
        "model_id": "gemini-3.8-flash",
        "version": "v3.8",
        "display_name": "Gemini 3.8 Flash",
        "description": "Gemini 3.8 Flash đa năng của Google (cùng API Gemini), dùng để so sánh với các model chuyên STT.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English", "Đa ngôn ngữ"],
        "timeout_s": 120,
        "max_concurrency": 3,
        "compatible_techniques": ["denoise_spectral", "audio_normalize", "vad_chunking", "chunk_overlap",
                                  "transcript_postprocess"],
    },
    {
        "id": "azure-speech",
        "provider": "azure",
        "adapter_id": "azure-speech",
        "model_id": "azure-stt-vi-VN",
        "version": "v1.0",
        "display_name": "Azure Speech",
        "description": "Dịch vụ nhận diện giọng nói Microsoft Azure Speech-to-Text hỗ trợ tiếng Việt (vi-VN).",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English"],
        "timeout_s": 120,
        "max_concurrency": 4,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "transcript_postprocess",
        ],
    },
    {
        "id": "aws-transcribe-batch",
        "provider": "aws",
        "adapter_id": "aws-transcribe-batch",
        "model_id": "amazon-transcribe-vi-VN",
        "version": "v1.0",
        "display_name": "Amazon Transcribe",
        "description": "Dịch vụ nhận diện giọng nói AWS Transcribe hỗ trợ Batch (S3) và Streaming HTTP/2 tiếng Việt.",
        "runtime_type": "cloud",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt", "English"],
        "timeout_s": 300,
        "max_concurrency": 4,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "transcript_postprocess",
        ],
    },
    {
        "id": "phowhisper",
        "provider": "vinai_local",
        "adapter_id": "phowhisper",
        "model_id": "vinai/PhoWhisper-small",
        "version": "v1.0",
        "display_name": "PhoWhisper",
        "description": "Mô hình Whisper tinh chỉnh riêng cho tiếng Việt bởi VinAI, chạy nội bộ CPU/GPU.",
        "runtime_type": "local",
        "modes": ["streaming", "batch"],
        "languages": ["Tiếng Việt"],
        "timeout_s": 180,
        "max_concurrency": 1,
        "compatible_techniques": [
            "denoise_spectral",
            "audio_normalize",
            "vad_chunking",
            "chunk_overlap",
            "transcript_postprocess",
        ],
    },
]


def ensure_db_initialized() -> None:
    path = str(db_path())
    if path in _INITIALIZED_PATHS:
        return
    with _INIT_LOCK:
        if path in _INITIALIZED_PATHS:
            return
        conn = sqlite3.connect(path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            conn.executescript(SCHEMA_SQL)
            now = utcnow_iso()
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (1, ?)",
                (now,),
            )
            _seed_default_models(conn, now)
            _sync_legacy_datasets(conn, now)
            conn.commit()
            _INITIALIZED_PATHS.add(path)
        finally:
            conn.close()


def reset_init_cache() -> None:
    """Used by tests when DATA_DIR changes between test runs."""
    with _INIT_LOCK:
        _INITIALIZED_PATHS.clear()


def _seed_default_models(conn: sqlite3.Connection, now: str) -> None:
    from app.core.config import get_settings

    # Several Gemini models are compared side by side, so the original one needs a name that says which model it is.
    conn.execute("UPDATE model_configs SET display_name = 'Gemini 3.5 Flash Lite' "
                 "WHERE id = 'gemini' AND display_name = 'Gemini' AND model_id = 'gemini-3.5-flash-lite'")
    for m in DEFAULT_MODELS:
        exists = conn.execute("SELECT 1 FROM model_configs WHERE id = ?", (m["id"],)).fetchone()
        if exists:
            continue
        if m["id"] == "gemini-live":
            m = {**m, "model_id": (get_settings().gemini_live_model or m["model_id"]).strip()}
        if m["id"] in ("gemini", "triduc-phase1"):
            # Seed with the model configured for this deployment (GEMINI_STT_MODEL), not a hardcoded id
            # that the provider may retire; afterwards it is edited on the web (Mô hình & kỹ thuật).
            gm = (get_settings().gemini_stt_model or m["model_id"]).strip()
            m = {**m, "model_id": gm}
        conn.execute(
            """
            INSERT INTO model_configs (
                id, provider, adapter_id, model_id, version, display_name, description,
                runtime_type, modes_json, languages_json, timeout_s, max_concurrency,
                params_json, compatible_techniques_json, enabled, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                m["id"],
                m["provider"],
                m["adapter_id"],
                m["model_id"],
                m["version"],
                m["display_name"],
                m["description"],
                m["runtime_type"],
                json.dumps(m["modes"], ensure_ascii=False),
                json.dumps(m["languages"], ensure_ascii=False),
                m["timeout_s"],
                m["max_concurrency"],
                json.dumps(m.get("params") or {}, ensure_ascii=False),
                json.dumps(m["compatible_techniques"], ensure_ascii=False),
                int(m.get("enabled", 1)),
                "ready" if m["runtime_type"] == "local" else "unconfigured",
                now,
                now,
            ),
        )


def _sync_legacy_datasets(conn: sqlite3.Connection, now: str) -> None:
    """Non-destructively register existing disk datasets in data/datasets/* into SQLite."""
    ds_root = Path(get_settings().data_dir) / "datasets"
    if not ds_root.exists():
        return
    for ds_dir in sorted(ds_root.iterdir()):
        if not ds_dir.is_dir():
            continue
        meta_path = ds_dir / "dataset.json"
        manifest_path = ds_dir / "manifest.jsonl"
        if not meta_path.exists() and not manifest_path.exists():
            continue
        slug = ds_dir.name
        row = conn.execute("SELECT id, current_version FROM datasets WHERE slug = ?", (slug,)).fetchone()
        if row:
            continue
        meta: dict[str, Any] = {}
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                meta = {}
        ds_id = str(uuid.uuid4())
        name = meta.get("title") or meta.get("name") or slug
        desc = meta.get("description") or ""
        tags = meta.get("tags") or ([meta["category"]] if meta.get("category") else [])
        is_std = 1 if meta.get("builtin") or slug.startswith("vivos") else 0
        version = "v1.0"
        conn.execute(
            """
            INSERT INTO datasets (
                id, slug, name, description, purpose, tags_json, source_label,
                is_standard, current_version, archived, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                ds_id,
                slug,
                name,
                desc,
                meta.get("purpose", "Nghiên cứu Benchmark STT tiếng Việt"),
                json.dumps(tags, ensure_ascii=False),
                meta.get("source", "Local Dataset"),
                is_std,
                version,
                now,
                now,
            ),
        )
        conn.execute(
            """
            INSERT INTO dataset_versions (id, dataset_id, version, notes, changes_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                ds_id,
                version,
                "Đồng bộ tự động từ thư mục dataset hiện có",
                json.dumps({"added": 0, "removed": 0, "sync": True}, ensure_ascii=False),
                now,
            ),
        )
        if not manifest_path.exists():
            continue
        added = 0
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            audio_rel = item.get("audio_filepath") or ""
            audio_p = Path(audio_rel)
            if not audio_p.is_absolute():
                audio_p = (ds_dir / audio_rel).resolve()
            if not audio_p.exists():
                continue
            sha = item.get("sha256") or ""
            if not sha:
                h = hashlib.sha256()
                try:
                    h.update(audio_p.read_bytes())
                    sha = h.hexdigest()
                except OSError:
                    sha = str(uuid.uuid4())
            existing_sample = conn.execute(
                "SELECT id FROM audio_samples WHERE sha256 = ? AND original_path = ?",
                (sha, str(audio_p)),
            ).fetchone()
            if existing_sample:
                sample_id = existing_sample["id"]
            else:
                sample_id = str(uuid.uuid4())
                ref_text = (item.get("text") or "").strip()
                has_verified = bool(ref_text)
                conn.execute(
                    """
                    INSERT INTO audio_samples (
                        id, source_type, source_ref_id, filename, original_path, normalized_path,
                        sha256, duration_s, sample_rate, channels, format, content_type, accent,
                        environment, speaker_count, speaking_rate, topic, source_label, evaluated, created_at
                    ) VALUES (?, 'dataset_import', ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, 'normal', '', ?, ?, ?)
                    """,
                    (
                        sample_id,
                        item.get("id") or audio_p.stem,
                        audio_p.name,
                        str(audio_p),
                        str(audio_p),
                        sha,
                        float(item.get("duration") or 0.0),
                        int(item.get("sample_rate") or 16000),
                        audio_p.suffix.lstrip(".") or "wav",
                        item.get("category") or "read_speech",
                        item.get("accent") or "north",
                        item.get("environment") or "quiet",
                        str(item.get("speakers") or "1"),
                        slug,
                        1 if has_verified else 0,
                        now,
                    ),
                )
                if ref_text:
                    conn.execute(
                        """
                        INSERT INTO reference_versions (
                            id, audio_sample_id, version, text, status, origin, notes, is_active, created_at
                        ) VALUES (?, ?, 1, ?, 'verified', 'dataset_manifest', 'Imported from manifest', 1, ?)
                        """,
                        (str(uuid.uuid4()), sample_id, ref_text, now),
                    )
            conn.execute(
                """
                INSERT OR IGNORE INTO dataset_memberships (id, dataset_id, dataset_version, audio_sample_id, added_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (str(uuid.uuid4()), ds_id, version, sample_id, now),
            )
            added += 1
        conn.execute(
            "UPDATE dataset_versions SET changes_json = ? WHERE dataset_id = ? AND version = ?",
            (json.dumps({"added": added, "removed": 0, "sync": True}, ensure_ascii=False), ds_id, version),
        )


def log_audit(conn: sqlite3.Connection, entity_type: str, entity_id: str, action: str, summary: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_logs (id, entity_type, entity_id, action, summary, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (str(uuid.uuid4()), entity_type, entity_id, action, summary, utcnow_iso()),
    )
