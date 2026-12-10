"""V3 REST API for Datasets, Versioning, Membership & Exports (SCR-03, SCR-04)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.services import datasets_v3

router = APIRouter(prefix="/api/v3/datasets", tags=["v3-datasets"])


class DatasetCreateIn(BaseModel):
    name: str
    slug: str | None = None
    description: str = ""
    purpose: str = ""
    tags: list[str] = Field(default_factory=list)
    source_label: str = "Nội bộ Trí Đức"
    audio_sample_ids: list[str] = Field(default_factory=list)


class DatasetPatchIn(BaseModel):
    name: str | None = None
    description: str | None = None
    purpose: str | None = None
    tags: list[str] | None = None
    source_label: str | None = None


class DatasetSamplesIn(BaseModel):
    add_ids: list[str] = Field(default_factory=list)
    remove_ids: list[str] = Field(default_factory=list)
    notes: str = ""


class DatasetCloneIn(BaseModel):
    name: str | None = None


@router.get("")
def list_datasets(search: str = "", content_type: str = "", status: str = "") -> dict[str, Any]:
    return datasets_v3.list_datasets(search=search, content_type=content_type, status=status)


@router.post("")
def create_dataset(body: DatasetCreateIn) -> dict[str, Any]:
    return datasets_v3.create_dataset(body.model_dump())


@router.get("/{dataset_id}")
def get_dataset(dataset_id: str) -> dict[str, Any]:
    return datasets_v3.get_dataset_detail(dataset_id)


@router.patch("/{dataset_id}")
def update_dataset(dataset_id: str, body: DatasetPatchIn) -> dict[str, Any]:
    return datasets_v3.update_dataset(dataset_id, body.model_dump(exclude_unset=True))


@router.post("/{dataset_id}/samples")
def modify_samples(dataset_id: str, body: DatasetSamplesIn) -> dict[str, Any]:
    return datasets_v3.modify_dataset_samples(
        dataset_id, add_ids=body.add_ids, remove_ids=body.remove_ids, notes=body.notes
    )


@router.post("/{dataset_id}/clone")
def clone_dataset(dataset_id: str, body: DatasetCloneIn) -> dict[str, Any]:
    return datasets_v3.clone_dataset(dataset_id, new_name=body.name)


@router.delete("/{dataset_id}")
def delete_dataset(dataset_id: str) -> dict[str, Any]:
    datasets_v3.archive_dataset(dataset_id)
    return {"archived": True, "id": dataset_id}


@router.get("/{dataset_id}/export.csv")
def export_csv(dataset_id: str):
    fname, content = datasets_v3.export_dataset_csv(dataset_id)
    return Response(
        content=content.encode("utf-8-sig"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@router.get("/{dataset_id}/export.zip")
def export_zip(dataset_id: str):
    fname, content = datasets_v3.export_dataset_zip(dataset_id)
    return Response(
        content=content,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )
