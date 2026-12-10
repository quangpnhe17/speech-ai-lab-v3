"""Test datasets: audio samples + versioned reference transcripts (see app/services/datasets.py)."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.errors import AppError
from app.services import datasets as ds
from app.storage import store

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


class DatasetIn(BaseModel):
    name: str = Field(..., description="folder name: a-z 0-9 - _")
    title: str | None = None
    description: str | None = None
    category: str | None = None
    source: str | None = None
    license: str | None = None
    consent: str | None = Field(None, description="how permission to use the recording was obtained")
    notes: str | None = None


class DatasetPatch(BaseModel):
    title: str | None = None
    description: str | None = None
    category: str | None = None
    source: str | None = None
    license: str | None = None
    consent: str | None = None
    notes: str | None = None


class ItemFields(BaseModel):
    name: str | None = None
    description: str | None = None
    accent: str | None = None
    speaker_count: int | None = Field(None, ge=1, le=50)
    recording_conditions: str | None = None
    categories: list[str] | None = None
    language: str | None = "vi"
    source: str | None = None
    license: str | None = None
    consent: str | None = None
    notes: str | None = None


class ItemCreate(ItemFields):
    upload_id: str | None = None
    recording_id: str | None = None
    item_id: str | None = None
    reference_text: str | None = None
    reference_status: str = "unverified"


class ReferenceVersionIn(BaseModel):
    text: str = Field(..., min_length=1)
    status: str = "unverified"
    origin: str = "human"
    note: str | None = None


class ReferenceStatusIn(BaseModel):
    version: int
    status: str
    activate: bool = False


@router.get("", summary="Datasets with item counts and reference coverage")
async def list_all():
    return await asyncio.to_thread(ds.list_datasets)


@router.get("/categories")
async def categories():
    return {"categories": ds.CATEGORIES, "reference_statuses": ds.REF_STATUSES, "reference_origins": ds.REF_ORIGINS}


@router.post("", summary="Create an empty dataset")
async def create(body: DatasetIn):
    return await asyncio.to_thread(ds.create_dataset, body.name, body.title, body.description, body.category,
                                   body.source, body.license, body.consent, body.notes)


@router.get("/{name}")
async def get(name: str):
    return await asyncio.to_thread(ds.get_dataset, name)


@router.patch("/{name}")
async def patch(name: str, body: DatasetPatch):
    return await asyncio.to_thread(ds.update_dataset, name, body.model_dump(exclude_unset=True))


@router.post("/{name}/items", summary="Add an uploaded file or a finished recording as a test item (audio is copied)")
async def add_item(name: str, body: ItemCreate):
    if bool(body.upload_id) == bool(body.recording_id):
        raise AppError("give exactly one of upload_id / recording_id")
    if body.upload_id:
        d = store.entity_dir("uploads", body.upload_id)
        meta = store.read_json(d / "metadata.json", {})
        src = d / meta["stored_name"]
        origin = {"type": "upload", "id": body.upload_id, "filename": meta.get("filename")}
        default_name = meta.get("filename")
    else:
        d = store.entity_dir("recordings", body.recording_id)
        src = d / "original.wav"
        if not src.exists():
            raise AppError("Recording not finalized", code="not_ready", status_code=409)
        meta = store.read_json(d / "metadata.json", {})
        origin = {"type": "recording", "id": body.recording_id}
        default_name = meta.get("name")
    fields = body.model_dump(include=set(ds.ITEM_FIELDS))
    fields["name"] = fields.get("name") or default_name
    return await asyncio.to_thread(ds.add_item, name, src, item_id=body.item_id, fields=fields,
                                   reference_text=body.reference_text, reference_status=body.reference_status,
                                   origin=origin)


@router.get("/{name}/items/{item_id}")
async def get_item(name: str, item_id: str):
    return await asyncio.to_thread(ds.get_item, name, item_id)


@router.patch("/{name}/items/{item_id}")
async def patch_item(name: str, item_id: str, body: ItemFields):
    return await asyncio.to_thread(ds.update_item, name, item_id, body.model_dump(exclude_unset=True))


@router.delete("/{name}/items/{item_id}", summary="Delete an item (requires confirm=true)")
async def delete_item(name: str, item_id: str, confirm: bool = False):
    if not confirm:
        raise AppError("Deleting a test item removes its audio and references. Pass confirm=true.",
                       code="confirmation_required", status_code=412)
    return await asyncio.to_thread(ds.delete_item, name, item_id)


@router.get("/{name}/items/{item_id}/audio", summary="Play the original audio of an item")
async def item_audio(name: str, item_id: str, original: bool = True):
    p = await asyncio.to_thread(ds.item_audio_path, name, item_id, original)
    return FileResponse(p, filename=p.name)


@router.get("/{name}/items/{item_id}/references", summary="All reference versions (append-only)")
async def references(name: str, item_id: str):
    return await asyncio.to_thread(ds.get_references, name, item_id)


@router.post("/{name}/items/{item_id}/references", summary="Add a new reference version (never overwrites)")
async def add_reference(name: str, item_id: str, body: ReferenceVersionIn):
    return await asyncio.to_thread(ds.add_reference_version, name, item_id, body.text, status=body.status,
                                   origin=body.origin, note=body.note)


@router.post("/{name}/items/{item_id}/references/status", summary="Mark a version verified/unverified or activate it")
async def reference_status(name: str, item_id: str, body: ReferenceStatusIn):
    return await asyncio.to_thread(ds.set_reference_status, name, item_id, body.version, body.status, body.activate)
