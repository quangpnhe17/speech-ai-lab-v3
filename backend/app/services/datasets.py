"""Test datasets on local disk (no database).

Layout ``data/datasets/{name}/``:
  dataset.json              metadata (title, description, category, source, license/consent, notes, ...)
  manifest.jsonl            one item per line (NeMo-style): id, audio_filepath (relative), duration, text, ...
  audio/                    audio files (originals copied in, never modified) + ``{id}.16k.wav`` when converted
  references/{item}.json    reference transcript VERSIONS: {"active": n, "versions": [{version, text, status,
                            origin, created_at, note}]}. Versions are append-only: a correction is a new version.

``text`` in the manifest always mirrors the ACTIVE reference version, so V2 code and old benchmark runs keep
working. Reference status: ``verified`` (checked by a person against the audio), ``unverified`` (typed/imported
but not checked), ``draft`` (machine generated - NEVER used as ground truth; WER is not computed against it).
Items of the prepared corpora (VIVOS) start with version 1 = corpus transcript, status ``verified`` with origin
``corpus`` (verified by the corpus authors, not by this lab).
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
from pathlib import Path

from app.core.errors import AppError, NotFoundError
from app.storage import store

_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_\-]{0,63}$")
_ITEM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-.]{0,127}$")
_lock = threading.RLock()
REF_STATUSES = ("verified", "unverified", "draft")
REF_ORIGINS = ("human", "corpus", "imported", "ai_draft")
CATEGORIES = ("read_speech", "spontaneous", "conversation_2", "conversation_multi", "discussion", "accent_north",
              "accent_central", "accent_south", "code_switching", "noisy", "long_silence", "overlap_speech",
              "proper_names", "terminology", "long_form", "other")
ITEM_FIELDS = ("name", "description", "accent", "speaker_count", "recording_conditions", "categories", "language",
               "source", "license", "consent", "notes")


def datasets_dir() -> Path:
    p = store.data_dir() / "datasets"
    p.mkdir(parents=True, exist_ok=True)
    return p


def validate_name(name: str) -> str:
    if not _NAME_RE.match(name or ""):
        raise AppError("Invalid dataset name (a-z, 0-9, '-', '_'; max 64)", code="invalid_id")
    return name


def _dir(name: str) -> Path:
    validate_name(name)
    d = datasets_dir() / name
    if not (d / "manifest.jsonl").exists():
        raise NotFoundError(f"dataset {name} not found")
    return d


def _read_manifest_raw(d: Path) -> list[dict]:
    items = []
    with open(d / "manifest.jsonl", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                items.append(json.loads(line))
    return items


def _write_manifest(d: Path, items: list[dict]) -> None:
    tmp = d / ".manifest.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    tmp.replace(d / "manifest.jsonl")


def load_manifest(name: str) -> list[dict]:
    d = _dir(name)
    items = _read_manifest_raw(d)
    for it in items:
        it["audio_filepath"] = str((d / it["audio_filepath"]).resolve())
        ref = _ref_doc(d, it["id"], it)
        active = _active(ref)
        it["reference_status"] = active["status"] if active else "none"
        it["reference_version"] = active["version"] if active else None
        it["reference_origin"] = active["origin"] if active else None
    return items


def list_datasets() -> list[dict]:
    out = []
    for d in sorted(datasets_dir().iterdir()):
        if (d / "manifest.jsonl").exists():
            info = store.read_json(d / "dataset.json", {})
            items = load_manifest(d.name)
            out.append({**info, "name": d.name, "items": len(items),
                        "total_duration_s": round(sum(float(i.get("duration") or 0) for i in items), 1),
                        "with_reference": sum(1 for i in items if i.get("text")),
                        "verified_references": sum(1 for i in items if i["reference_status"] == "verified"),
                        "with_rttm": sum(1 for i in items if i.get("rttm"))})
    return out


def get_dataset(name: str) -> dict:
    d = _dir(name)
    info = store.read_json(d / "dataset.json", {})
    items = load_manifest(name)
    for it in items:
        it["audio_filepath"] = Path(it["audio_filepath"]).name  # do not leak absolute paths to the client
    return {**info, "name": name, "items": items}


def create_dataset(name: str, title: str | None = None, description: str | None = None, category: str | None = None,
                   source: str | None = None, license: str | None = None, consent: str | None = None,
                   notes: str | None = None) -> dict:
    validate_name(name)
    d = datasets_dir() / name
    with _lock:
        if d.exists():
            raise AppError(f"dataset {name} already exists", code="conflict", status_code=409)
        (d / "audio").mkdir(parents=True)
        info = {"title": title or name, "description": description, "category": category, "source": source or "user",
                "license": license, "consent": consent, "notes": notes, "created_at": store.now_iso(),
                "user_created": True}
        store.write_json(d / "dataset.json", info)
        _write_manifest(d, [])
    return {**info, "name": name}


def update_dataset(name: str, patch: dict) -> dict:
    d = _dir(name)
    with _lock:
        info = store.read_json(d / "dataset.json", {})
        for k in ("title", "description", "category", "source", "license", "consent", "notes"):
            if k in patch:
                info[k] = patch[k]
        info["updated_at"] = store.now_iso()
        store.write_json(d / "dataset.json", info)
    return {**info, "name": name}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def add_item(name: str, src_audio: Path, *, item_id: str | None = None, fields: dict | None = None,
             reference_text: str | None = None, reference_status: str = "unverified",
             reference_origin: str = "human", origin: dict | None = None) -> dict:
    """Copy an audio file into the dataset (original kept as-is) and register it with real probed metadata."""
    from app.audio.ffmpeg import decode_to_wav, probe
    d = _dir(name)
    item_id = item_id or store.new_id()[:12]
    if not _ITEM_RE.match(item_id):
        raise AppError("invalid item id", code="invalid_id")
    with _lock:
        items = _read_manifest_raw(d)
        if any(i["id"] == item_id for i in items):
            raise AppError(f"item {item_id} already exists", code="conflict", status_code=409)
        ext = src_audio.suffix.lower() or ".wav"
        dst = d / "audio" / f"{item_id}{ext}"
        shutil.copy2(src_audio, dst)
        info = probe(dst)
        audio_rel = f"audio/{dst.name}"
        # inference copy: 16 kHz mono PCM WAV, unless the original already is exactly that
        if not (ext == ".wav" and info.sample_rate == 16000 and info.channels == 1 and info.codec == "pcm_s16le"):
            conv = d / "audio" / f"{item_id}.16k.wav"
            decode_to_wav(dst, conv, sample_rate=16000)
            audio_rel = f"audio/{conv.name}"
        it = {"id": item_id, "audio_filepath": audio_rel, "original_file": f"audio/{dst.name}",
              "duration": info.duration_s, "text": None, "audio_sha256": sha256_file(dst),
              "format": info.format_name, "codec": info.codec, "sample_rate": info.sample_rate,
              "channels": info.channels, "added_at": store.now_iso(), "origin": origin or {}}
        for k in ITEM_FIELDS:
            if fields and fields.get(k) is not None:
                it[k] = fields[k]
        items.append(it)
        _write_manifest(d, items)
    if reference_text and reference_text.strip():
        add_reference_version(name, item_id, reference_text, status=reference_status, origin=reference_origin,
                              note="initial reference")
    return get_item(name, item_id)


def get_item(name: str, item_id: str) -> dict:
    for it in get_dataset(name)["items"]:
        if it["id"] == item_id:
            it["references"] = get_references(name, item_id)
            return it
    raise NotFoundError(f"item {item_id} not found in {name}")


def update_item(name: str, item_id: str, patch: dict) -> dict:
    d = _dir(name)
    with _lock:
        items = _read_manifest_raw(d)
        it = next((i for i in items if i["id"] == item_id), None)
        if not it:
            raise NotFoundError(f"item {item_id} not found")
        for k in ITEM_FIELDS:
            if k in patch:
                it[k] = patch[k]
        it["updated_at"] = store.now_iso()
        _write_manifest(d, items)
    return get_item(name, item_id)


def delete_item(name: str, item_id: str) -> dict:
    """Removes the item and its files. Benchmark runs keep their own copies of transcripts and the audio hash."""
    d = _dir(name)
    with _lock:
        items = _read_manifest_raw(d)
        it = next((i for i in items if i["id"] == item_id), None)
        if not it:
            raise NotFoundError(f"item {item_id} not found")
        items = [i for i in items if i["id"] != item_id]
        _write_manifest(d, items)
        for rel in {it.get("audio_filepath"), it.get("original_file")}:
            if rel:
                (d / rel).unlink(missing_ok=True)
        (d / "references" / f"{item_id}.json").unlink(missing_ok=True)
    return {"deleted": item_id}


def item_audio_path(name: str, item_id: str, original: bool = True) -> Path:
    d = _dir(name)
    it = next((i for i in _read_manifest_raw(d) if i["id"] == item_id), None)
    if not it:
        raise NotFoundError(f"item {item_id} not found")
    rel = it.get("original_file") if original and it.get("original_file") else it["audio_filepath"]
    p = (d / rel).resolve()
    if d.resolve() not in p.parents:
        raise AppError("invalid path", code="invalid_path")
    return p


# ---------------------------------------------------------------- references (append-only versions)
def _ref_doc(d: Path, item_id: str, item: dict | None = None) -> dict:
    p = d / "references" / f"{item_id}.json"
    doc = store.read_json(p)
    if doc is None:
        # legacy item: synthesize version 1 from the manifest text (corpus reference) without writing
        text = (item or {}).get("text")
        if not text:
            return {"active": None, "versions": []}
        info = store.read_json(d / "dataset.json", {}) or {}
        origin = "corpus" if not info.get("user_created") else "imported"
        return {"active": 1, "versions": [{"version": 1, "text": text, "text_pnc": (item or {}).get("text_pnc"),
                                           "status": "verified" if origin == "corpus" else "unverified",
                                           "origin": origin, "created_at": info.get("created_at"),
                                           "note": f"from manifest ({info.get('source') or 'source corpus'})"}]}
    return doc


def _active(doc: dict) -> dict | None:
    if not doc.get("active"):
        return None
    return next((v for v in doc["versions"] if v["version"] == doc["active"]), None)


def get_references(name: str, item_id: str) -> dict:
    d = _dir(name)
    it = next((i for i in _read_manifest_raw(d) if i["id"] == item_id), None)
    if not it:
        raise NotFoundError(f"item {item_id} not found")
    return _ref_doc(d, item_id, it)


def add_reference_version(name: str, item_id: str, text: str, *, status: str = "unverified", origin: str = "human",
                          note: str | None = None, activate: bool = True) -> dict:
    if status not in REF_STATUSES:
        raise AppError(f"status must be one of {REF_STATUSES}")
    if origin not in REF_ORIGINS:
        raise AppError(f"origin must be one of {REF_ORIGINS}")
    if origin == "ai_draft" and status != "draft":
        raise AppError("A machine-generated transcript can only be stored as a draft reference", code="invalid_reference")
    text = (text or "").strip()
    if not text:
        raise AppError("reference text is empty")
    d = _dir(name)
    with _lock:
        items = _read_manifest_raw(d)
        it = next((i for i in items if i["id"] == item_id), None)
        if not it:
            raise NotFoundError(f"item {item_id} not found")
        doc = _ref_doc(d, item_id, it)
        v = max((x["version"] for x in doc["versions"]), default=0) + 1
        doc["versions"].append({"version": v, "text": text, "status": status, "origin": origin,
                                "created_at": store.now_iso(), "note": note})
        if activate:
            doc["active"] = v
        store.write_json(d / "references" / f"{item_id}.json", doc)
        _sync_manifest_text(d, items, it, doc)
    return doc


def set_reference_status(name: str, item_id: str, version: int, status: str, activate: bool = False) -> dict:
    if status not in REF_STATUSES:
        raise AppError(f"status must be one of {REF_STATUSES}")
    d = _dir(name)
    with _lock:
        items = _read_manifest_raw(d)
        it = next((i for i in items if i["id"] == item_id), None)
        if not it:
            raise NotFoundError(f"item {item_id} not found")
        doc = _ref_doc(d, item_id, it)
        ver = next((x for x in doc["versions"] if x["version"] == version), None)
        if not ver:
            raise NotFoundError(f"reference version {version} not found")
        if ver["origin"] == "ai_draft" and status == "verified":
            raise AppError("Verify an AI draft by saving a corrected copy as a new human version",
                           code="invalid_reference")
        ver["status"] = status
        ver.setdefault("history", []).append({"status": status, "at": store.now_iso()})
        if activate:
            doc["active"] = version
        store.write_json(d / "references" / f"{item_id}.json", doc)
        _sync_manifest_text(d, items, it, doc)
    return doc


def _sync_manifest_text(d: Path, items: list[dict], it: dict, doc: dict) -> None:
    act = _active(doc)
    # draft references are never exposed as the scoring text
    it["text"] = act["text"] if act and act["status"] != "draft" else None
    _write_manifest(d, items)


def scoring_reference(item: dict) -> tuple[str | None, dict]:
    """Reference used for WER plus its provenance, from a loaded manifest item."""
    prov = {"reference_version": item.get("reference_version"), "reference_status": item.get("reference_status"),
            "reference_origin": item.get("reference_origin")}
    if item.get("reference_status") == "draft":
        return None, prov
    return item.get("text"), prov
