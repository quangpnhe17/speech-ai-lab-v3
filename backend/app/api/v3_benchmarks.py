"""V3 REST API for Benchmark Wizard, Execution Control, Results & Offline HTML Reports (SCR-05)."""
from __future__ import annotations

import csv
import io
import json
from typing import Any

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

from app.benchmark import engine_v3, html_report

router = APIRouter(prefix="/api/v3/benchmarks", tags=["v3-benchmarks"])


class BenchmarkPlanIn(BaseModel):
    dataset_id: str
    filters: dict[str, Any] = Field(default_factory=dict)
    mode: str = "batch"  # batch | replay
    model_plans: list[dict[str, Any]]
    options: dict[str, Any] = Field(default_factory=dict)
    only_missing: bool = True
    confirm_cloud: bool = False


@router.get("")
def list_benchmarks(search: str = "", status: str = "", dataset_id: str = "") -> dict[str, Any]:
    return {"items": engine_v3.list_benchmarks(search=search, status=status, dataset_id=dataset_id)}


@router.post("/preview")
def preview_benchmark(body: BenchmarkPlanIn) -> dict[str, Any]:
    return engine_v3.preview_benchmark(body.model_dump())


@router.post("")
def start_benchmark(body: BenchmarkPlanIn) -> dict[str, Any]:
    return engine_v3.start_benchmark(body.model_dump())


@router.get("/{run_id}")
def get_benchmark(run_id: str) -> dict[str, Any]:
    return engine_v3.get_benchmark_detail(run_id)


@router.post("/{run_id}/pause")
def pause_benchmark(run_id: str) -> dict[str, Any]:
    return engine_v3.pause_benchmark(run_id)


@router.post("/{run_id}/resume")
def resume_benchmark(run_id: str) -> dict[str, Any]:
    return engine_v3.resume_benchmark(run_id)


@router.post("/{run_id}/cancel")
def cancel_benchmark(run_id: str) -> dict[str, Any]:
    return engine_v3.cancel_benchmark(run_id)


@router.post("/{run_id}/retry-failed")
def retry_failed(run_id: str) -> dict[str, Any]:
    return engine_v3.retry_failed_items(run_id)


@router.post("/{run_id}/report/regenerate")
def regenerate_report(run_id: str) -> dict[str, Any]:
    fname, path = html_report.generate_and_save_html_report(run_id)
    return {"generated": True, "filename": fname, "size_bytes": path.stat().st_size}


@router.get("/{run_id}/report.html")
def download_html_report(run_id: str, download: bool = False):
    fname, doc = html_report.render_html_report(run_id)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{fname}"'
    return HTMLResponse(content=doc, headers=headers)


@router.get("/{run_id}/export.json")
def export_json(run_id: str):
    bm = engine_v3.get_benchmark_detail(run_id)
    fname = f"benchmark_{bm['code']}.json"
    return Response(
        content=json.dumps(bm, ensure_ascii=False, indent=2).encode("utf-8"),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/{run_id}/export.csv")
def export_csv(run_id: str):
    bm = engine_v3.get_benchmark_detail(run_id)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["filename", "solution", "status", "wer", "cer", "rtf", "ttft_ms", "processing_s", "error_message"])
    for it in bm.get("items") or []:
        w.writerow([
            it.get("filename"), it.get("solution_label"), it.get("status"),
            it.get("wer"), it.get("cer"), it.get("rtf"), it.get("ttft_ms"),
            it.get("processing_s"), it.get("error_message") or "",
        ])
    fname = f"benchmark_{bm['code']}.csv"
    return Response(
        content=buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
