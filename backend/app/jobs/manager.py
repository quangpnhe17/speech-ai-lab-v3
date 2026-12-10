"""In-process job manager with bounded worker pools.

* Heavy work runs in ThreadPoolExecutors (never on the event loop).
* ``local`` pool: max_inference_workers (default 1) so local models do not compete for CPU/GPU.
* ``cloud`` pool: max_cloud_workers for I/O-bound API calls.
* Progress is reported only by the task itself (``job.report(done, total, message)``) - never faked.
* Cancellation is cooperative through ``CancelToken``; the task checks it between chunks/steps.
* Job metadata is persisted to data/jobs/{id}/job.json so results survive restarts (running jobs
  found at startup are marked ``interrupted``).
"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from app.core.config import get_settings
from app.core.errors import AppError, NotFoundError, classify_exception
from app.providers.stt.base import CancelToken
from app.storage import store

log = logging.getLogger(__name__)
TERMINAL = {"completed", "failed", "cancelled", "interrupted"}


@dataclass
class Job:
    id: str
    kind: str
    status: str = "queued"
    progress: dict = field(default_factory=lambda: {"done": None, "total": None, "message": None})
    created_at: str = field(default_factory=store.now_iso)
    started_at: str | None = None
    completed_at: str | None = None
    error: dict | None = None
    result_ref: dict | None = None
    params: dict = field(default_factory=dict)
    cancel: CancelToken = field(default_factory=CancelToken, repr=False)
    _listeners: list = field(default_factory=list, repr=False)

    def to_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "status": self.status, "progress": self.progress,
                "created_at": self.created_at, "started_at": self.started_at, "completed_at": self.completed_at,
                "error": self.error, "result_ref": self.result_ref, "params": self.params}

    def report(self, done: int | float | None = None, total: int | float | None = None, message: str | None = None,
               **extra) -> None:
        if done is not None:
            self.progress["done"] = done
        if total is not None:
            self.progress["total"] = total
        if message is not None:
            self.progress["message"] = message
        self.progress.update(extra)
        manager.persist(self)
        manager.notify(self)


class JobManager:
    def __init__(self) -> None:
        s = get_settings()
        self.local_pool = ThreadPoolExecutor(max_workers=max(1, s.max_inference_workers), thread_name_prefix="local-inf")
        self.cloud_pool = ThreadPoolExecutor(max_workers=max(1, s.max_cloud_workers), thread_name_prefix="cloud-io")
        self.jobs: dict[str, Job] = {}
        self.loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def recover(self) -> None:
        for meta in store.list_entities("jobs", "job.json", limit=10000):
            if meta.get("status") not in TERMINAL:
                meta["status"] = "interrupted"
                meta["error"] = {"code": "interrupted", "message": "Backend restarted while job was running"}
                store.write_json(store.entity_dir("jobs", meta["id"]) / "job.json", meta)
        # benchmark runs whose job died with the previous process
        for meta in store.list_entities("benchmarks", limit=10000):
            if meta.get("status") in ("queued", "running"):
                meta["status"] = "interrupted"
                store.write_json(store.entity_dir("benchmarks", meta["id"]) / "metadata.json", meta)

    def persist(self, job: Job) -> None:
        store.write_json(store.entity_dir("jobs", job.id, create=True) / "job.json", job.to_dict())

    def notify(self, job: Job) -> None:
        if not self.loop:
            return
        data = job.to_dict()
        for q in list(job._listeners):
            self.loop.call_soon_threadsafe(_put_nowait_latest, q, data)

    def subscribe(self, job_id: str) -> asyncio.Queue:
        job = self.get_live(job_id)
        q: asyncio.Queue = asyncio.Queue(maxsize=16)
        job._listeners.append(q)
        return q

    def unsubscribe(self, job_id: str, q: asyncio.Queue) -> None:
        job = self.jobs.get(job_id)
        if job and q in job._listeners:
            job._listeners.remove(q)

    def submit(self, kind: str, fn: Callable[[Job], Any], *, params: dict | None = None, pool: str = "local",
               on_done: Callable[[Job, Any], dict | None] | None = None) -> Job:
        job = Job(id=store.new_id(), kind=kind, params=params or {})
        with self._lock:
            self.jobs[job.id] = job
        self.persist(job)
        executor = self.local_pool if pool == "local" else self.cloud_pool

        def run():
            if job.cancel.cancelled:
                job.status = "cancelled"
                job.completed_at = store.now_iso()
                self.persist(job)
                self.notify(job)
                return
            job.status, job.started_at = "running", store.now_iso()
            self.persist(job)
            self.notify(job)
            t0 = time.perf_counter()
            try:
                result = fn(job)
                if on_done:
                    job.result_ref = on_done(job, result)
                elif isinstance(result, dict):
                    job.result_ref = result
                job.status = "completed"
            except AppError as e:
                job.status = "cancelled" if e.code == "cancelled" else "failed"
                job.error = {"code": e.code, "message": e.message, "details": e.details}
            except Exception as e:  # noqa: BLE001
                log.exception("job %s failed", job.id)
                job.status = "failed"
                job.error = {"code": classify_exception(e), "message": f"{type(e).__name__}: {e}",
                             "details": traceback.format_exc(limit=4)}
            job.completed_at = store.now_iso()
            job.progress["elapsed_s"] = round(time.perf_counter() - t0, 3)
            self.persist(job)
            self.notify(job)

        executor.submit(run)
        return job

    def get_live(self, job_id: str) -> Job:
        store.validate_id(job_id)
        job = self.jobs.get(job_id)
        if not job:
            raise NotFoundError(f"job {job_id} not active")
        return job

    def get(self, job_id: str) -> dict:
        store.validate_id(job_id)
        if job_id in self.jobs:
            return self.jobs[job_id].to_dict()
        meta = store.read_json(store.data_dir() / "jobs" / job_id / "job.json")
        if not meta:
            raise NotFoundError(f"job {job_id} not found")
        return meta

    def cancel(self, job_id: str) -> dict:
        job = self.get_live(job_id)
        if job.status in TERMINAL:
            return job.to_dict()
        job.cancel.cancel()
        if job.status == "queued":
            job.status = "cancelled"
            job.completed_at = store.now_iso()
        job.progress["message"] = "cancellation requested"
        self.persist(job)
        self.notify(job)
        return job.to_dict()


def _put_nowait_latest(q: asyncio.Queue, item: Any) -> None:
    """Status updates: if a slow listener's queue is full drop the OLDEST status (latest state wins)."""
    if q.full():
        try:
            q.get_nowait()
        except asyncio.QueueEmpty:
            pass
    q.put_nowait(item)


manager = JobManager()
