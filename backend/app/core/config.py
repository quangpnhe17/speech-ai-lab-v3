"""Application configuration.

Secrets (API keys, AWS credentials, HF token) are read only from environment variables / .env and
are never returned to the frontend. Non-secret user preferences that can be edited from the
Settings screen are stored in ``{DATA_DIR}/settings.json`` (see ``runtime_settings``).
"""
from __future__ import annotations

import glob
import os
import shutil
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"),), env_prefix="", extra="ignore", case_sensitive=False
    )

    app_name: str = "Speech AI Benchmark Lab"
    data_dir: Path = PROJECT_DIR / "data"
    models_dir: Path = BACKEND_DIR / "models"
    configs_dir: Path = BACKEND_DIR / "configs"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    ffmpeg_path: str | None = None
    ffprobe_path: str | None = None

    # Limits
    max_upload_mb: int = 500
    max_audio_minutes: int = 120
    max_inference_workers: int = 1  # local model inference threads (1 = no contention)
    max_cloud_workers: int = 4
    local_gpu_exclusive: bool = True  # only one local model resident on CUDA at a time
    storage_limit_gb: float = 20.0

    # Live recording
    live_sample_rate: int = 16000
    live_chunk_seconds: float = 10.0
    live_queue_max: int = 4
    live_partial_interval_seconds: float = 2.0
    live_reconnect_grace_seconds: float = 60.0
    live_finish_timeout_seconds: float = 300.0  # per target, after Stop: a stuck engine is marked failed

    # Parakeet / local
    parakeet_model_id: str = "nvidia/parakeet-ctc-0.6b-Vietnamese"
    parakeet_checkpoint_file: str = "parakeet-ctc-0.6b-vi.nemo"
    parakeet_chunk_seconds: float = 30.0  # long-audio internal chunking
    hf_token: str | None = None
    hf_home: str | None = None  # Hugging Face cache dir (exported to HF_HOME at startup)
    # Temporary files (NeMo extracts the 2.4 GB .nemo checkpoint here on every load). Kept on the project drive,
    # not on the system drive's %TEMP%.
    tmp_dir: Path = BACKEND_DIR / ".tmp"

    # Google Gemini
    gemini_api_key: str | None = None
    gemini_stt_model: str = "gemini-3.5-flash-lite"
    gemini_live_model: str = "gemini-3.5-transcribe-live"  # Live API (native streaming) model
    gemini_summary_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 120.0
    gemini_max_retries: int = 3

    # AWS
    aws_region: str = "ap-southeast-1"
    aws_profile: str | None = None
    aws_s3_bucket: str | None = None
    aws_s3_prefix: str = "speech-ai-benchmark-lab/"
    aws_cleanup: bool = True
    bedrock_model_id: str = "apac.amazon.nova-lite-v1:0"

    # Safety: cloud providers are only called from explicit user actions.
    allow_cloud: bool = True

    # V3 scope: summarization, diarization and TTS are deferred. Their code is kept but their API routes are not
    # mounted and their models are not listed unless this flag is set (no resources used while hidden).
    enable_deferred_features: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


def _find_binary(name: str, explicit: str | None) -> str | None:
    if explicit and Path(explicit).exists():
        return explicit
    found = shutil.which(name)
    if found:
        return found
    # winget (Gyan.FFmpeg) installs into the user's package folder; PATH may not be refreshed yet.
    local = os.environ.get("LOCALAPPDATA")
    if local:
        hits = glob.glob(os.path.join(local, "Microsoft", "WinGet", "Packages", "*FFmpeg*", "*", "bin", f"{name}.exe"))
        if hits:
            return sorted(hits)[-1]
    return None


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.data_dir = Path(s.data_dir).resolve()
    s.models_dir = Path(s.models_dir).resolve()
    s.ffmpeg_path = _find_binary("ffmpeg", s.ffmpeg_path)
    s.ffprobe_path = _find_binary("ffprobe", s.ffprobe_path)
    if s.hf_home:
        os.environ.setdefault("HF_HOME", s.hf_home)
    import tempfile
    s.tmp_dir = Path(s.tmp_dir).resolve()
    s.tmp_dir.mkdir(parents=True, exist_ok=True)
    for var in ("TMP", "TEMP", "TMPDIR"):
        os.environ[var] = str(s.tmp_dir)
    tempfile.tempdir = str(s.tmp_dir)
    return s
