"""V3 REST API for Models, Encrypted Connections & API Keys, and Processing Techniques (SCR-07)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services import connections, model_catalog, techniques

router = APIRouter(prefix="/api/v3", tags=["v3-models-connections-techniques"])


class ConnectionIn(BaseModel):
    provider: str
    name: str
    region: str = ""
    endpoint: str = ""
    auth_mode: str = "api_key"
    api_key: str | None = None
    subscription_key: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    session_token: str | None = None
    s3_bucket: str | None = None
    enabled: bool = True


class ConnectionPatch(BaseModel):
    name: str | None = None
    region: str | None = None
    endpoint: str | None = None
    auth_mode: str | None = None
    api_key: str | None = None
    subscription_key: str | None = None
    access_key_id: str | None = None
    secret_access_key: str | None = None
    session_token: str | None = None
    s3_bucket: str | None = None
    enabled: bool | None = None


class ModelCreateIn(BaseModel):
    adapter_id: str
    provider: str | None = None
    connection_id: str | None = None
    model_id: str
    version: str = "v1.0"
    display_name: str
    description: str = ""
    modes: list[str] = Field(default_factory=lambda: ["batch"])
    languages: list[str] = Field(default_factory=lambda: ["Tiếng Việt"])
    timeout_s: int = 120
    max_concurrency: int = 1
    params: dict[str, Any] = Field(default_factory=dict)
    compatible_technique_ids: list[str] | None = None
    enabled: bool = True


class ModelPatchIn(BaseModel):
    display_name: str | None = None
    model_id: str | None = None
    version: str | None = None
    description: str | None = None
    connection_id: str | None = None
    modes: list[str] | None = None
    languages: list[str] | None = None
    timeout_s: int | None = None
    max_concurrency: int | None = None
    params: dict[str, Any] | None = None
    compatible_technique_ids: list[str] | None = None
    enabled: bool | None = None


class ModelTestIn(BaseModel):
    confirm_cloud: bool = False


class TechniqueToggleIn(BaseModel):
    enabled: bool


class ComboPreviewIn(BaseModel):
    model_id: str
    selected_techniques: list[str] = Field(default_factory=list)
    combo_mode: str = "all_combinations"
    custom_combos: list[list[str]] = Field(default_factory=list)
    params_override: dict[str, dict[str, Any]] = Field(default_factory=dict)
    mode: str = "batch"
    include_raw: bool = True


# ---- Connections & API Keys (SCR-07.2)

@router.get("/connections/providers")
def get_connection_providers() -> dict[str, Any]:
    return {"providers": connections.SUPPORTED_PROVIDERS}


@router.get("/connections")
def list_connections() -> dict[str, Any]:
    return {"items": connections.list_connections()}


@router.post("/connections")
def create_connection(body: ConnectionIn) -> dict[str, Any]:
    return connections.create_connection(body.model_dump())


@router.patch("/connections/{conn_id}")
def update_connection(conn_id: str, body: ConnectionPatch) -> dict[str, Any]:
    return connections.update_connection(conn_id, body.model_dump(exclude_unset=True))


@router.delete("/connections/{conn_id}")
def delete_connection(conn_id: str) -> dict[str, Any]:
    connections.delete_connection(conn_id)
    return {"deleted": True, "id": conn_id}


@router.post("/connections/{conn_id}/test")
def test_connection(conn_id: str) -> dict[str, Any]:
    return connections.test_connection(conn_id)


# ---- Models (SCR-07.1 / 07.4 / 07.5)

@router.get("/models")
def list_models() -> dict[str, Any]:
    return {"items": model_catalog.list_models()}


@router.get("/models/{model_id}")
def get_model(model_id: str) -> dict[str, Any]:
    return model_catalog.get_model(model_id)


@router.post("/models")
def create_model(body: ModelCreateIn) -> dict[str, Any]:
    return model_catalog.create_model(body.model_dump())


@router.patch("/models/{model_id}")
def update_model(model_id: str, body: ModelPatchIn) -> dict[str, Any]:
    return model_catalog.update_model(model_id, body.model_dump(exclude_unset=True))


@router.post("/models/{model_id}/test")
def test_model(model_id: str, body: ModelTestIn) -> dict[str, Any]:
    return model_catalog.test_model_recognition(model_id, confirm_cloud=body.confirm_cloud)


# ---- Processing Techniques & Combination Preview (SCR-07.3)

@router.get("/techniques")
def list_techniques() -> dict[str, Any]:
    return {"items": techniques.list_techniques()}


@router.patch("/techniques/{tech_id}")
def toggle_technique(tech_id: str, body: TechniqueToggleIn) -> dict[str, Any]:
    return techniques.set_technique_enabled(tech_id, body.enabled)


@router.post("/combinations/preview")
def preview_combinations(body: ComboPreviewIn) -> dict[str, Any]:
    return techniques.generate_combinations(
        body.model_id,
        body.selected_techniques,
        combo_mode=body.combo_mode,
        custom_combos=body.custom_combos,
        params_override=body.params_override,
        mode=body.mode,
        include_raw=body.include_raw,
    )
