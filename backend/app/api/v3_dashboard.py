"""V3 REST API for the 5-Tab Research Overview Dashboard (SCR-01)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.services import dashboard

router = APIRouter(prefix="/api/v3/dashboard", tags=["v3-dashboard"])


@router.get("")
def get_dashboard(
    dataset_id: str = "",
    dataset_version: str = "",
    content_type: str = "",
    environment: str = "",
    accent: str = "",
    mode: str = "",
    model_id: str = "",
    config_code: str = "",
    metric: str = "wer",
    baseline_model_id: str = "",
    max_time_60s: float | None = None,
    infra: str = "all",
    goal: str = "balanced",
) -> dict[str, Any]:
    return dashboard.get_dashboard_data(
        dataset_id=dataset_id,
        dataset_version=dataset_version,
        content_type=content_type,
        environment=environment,
        accent=accent,
        mode=mode,
        model_id=model_id,
        config_code=config_code,
        metric=metric,
        baseline_model_id=baseline_model_id,
        max_time_60s=max_time_60s,
        infra=infra,
        goal=goal,
    )


@router.get("/resources")
def get_resource_profile(w_acc: float = 0.4, w_ram: float = 0.3, w_time: float = 0.3) -> dict[str, Any]:
    from app.services import resource_profile
    return resource_profile.get_resource_profile(w_acc, w_ram, w_time)
