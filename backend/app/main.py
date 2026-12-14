"""Speech AI Benchmark Lab - FastAPI application (modular monolith)."""
from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager

# Keep third-party telemetry off and Hugging Face caches in a predictable place.
os.environ.setdefault("PYANNOTE_METRICS_ENABLED", "0")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
from app.core.config import get_settings  # noqa: E402

get_settings()  # exports HF_HOME before any Hugging Face import

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api import (  # noqa: E402
    ai,
    benchmarks,
    datasets,
    media,
    models,
    system,
    transcriptions,
    v3_benchmarks,
    v3_dashboard,
    v3_datasets,
    v3_experiments,
    v3_gemini_script,
    v3_models,
)
from app.benchmark.engine_v3 import recover_interrupted_benchmarks  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.errors import ErrorEnvelopeDoc, install_error_handlers  # noqa: E402
from app.db.database import ensure_db_initialized  # noqa: E402
from app.jobs.manager import manager  # noqa: E402
from app.storage import store  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("nemo_logger", "nemo", "numba", "matplotlib", "httpx", "botocore", "urllib3"):
    logging.getLogger(noisy).setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.ensure_layout()
    ensure_db_initialized()
    recover_interrupted_benchmarks()
    manager.bind_loop(asyncio.get_running_loop())
    manager.recover()
    s = get_settings()
    logging.getLogger("app").info("data_dir=%s ffmpeg=%s models_dir=%s", s.data_dir, s.ffmpeg_path, s.models_dir)
    yield
    from app.recording.session import SESSIONS
    for sess in list(SESSIONS.values()):
        try:
            await sess.stop()
        except Exception:  # noqa: BLE001
            pass


app = FastAPI(
    title="Speech AI Benchmark Lab API",
    version="0.1.0",
    description="Vietnamese Speech-to-Text research, benchmark and demo API. Errors use the envelope "
                '`{"error": {"code", "message", "details"}}`.',
    lifespan=lifespan,
    responses={400: {"model": ErrorEnvelopeDoc}, 404: {"model": ErrorEnvelopeDoc}, 409: {"model": ErrorEnvelopeDoc},
               412: {"model": ErrorEnvelopeDoc}, 500: {"model": ErrorEnvelopeDoc}},
)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origin_list, allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])
install_error_handlers(app)
for r in (
    system.router,
    models.router,
    media.router,
    transcriptions.router,
    benchmarks.router,
    datasets.router,
    v3_models.router,
    v3_experiments.router,
    v3_gemini_script.router,
    v3_datasets.router,
    v3_benchmarks.router,
    v3_dashboard.router,
):
    app.include_router(r)
if get_settings().enable_deferred_features:
    app.include_router(ai.router)
else:  # deferred modules (summary / diarization / TTS) hidden: only the generic job endpoints stay mounted
    from fastapi import APIRouter as _R
    _jobs = _R()
    _jobs.routes.extend(r for r in ai.router.routes if getattr(r, "path", "").startswith(("/api/jobs", "/ws/jobs")))
    app.include_router(_jobs)
