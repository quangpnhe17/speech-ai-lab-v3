"""V3 Datasets Management Service (SCR-03 & SCR-04).

Supports M:N audio membership without duplicating physical audio files,
semantic versioning (v1.0 -> v1.1), change history, cloning, CSV/ZIP export,
and strict gating so only verified + evaluated audio enters datasets.
"""
from __future__ import annotations

import csv
import io
import json
import re
import uuid
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

from app.core.errors import BadRequestError, ConflictError, NotFoundError
from app.db.database import get_conn, log_audit, utcnow_iso

_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def _make_slug(name: str) -> str:
    s = _SLUG_RE.sub("-", name.lower().strip()).strip("-")
    return s or f"dataset-{uuid.uuid4().hex[:6]}"


def _bump_minor(version: str) -> str:
    m = re.match(r"^v?(\d+)\.(\d+)$", (version or "v1.0").strip())
    if not m:
        return "v1.1"
    return f"v{int(m.group(1))}.{int(m.group(2)) + 1}"


def list_datasets(search: str = "", content_type: str = "", status: str = "") -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM datasets WHERE archived = 0 ORDER BY is_standard DESC, updated_at DESC"
        ).fetchall()

        # Global KPIs (distinct unique audio vs total memberships per MD §7)
        unique_audio_row = conn.execute(
            """
            SELECT COUNT(DISTINCT dm.audio_sample_id) AS unique_cnt,
                   COALESCE(SUM(a.duration_s), 0) AS total_dur_s,
                   COUNT(DISTINCT CASE WHEN rv.status = 'verified' THEN dm.audio_sample_id END) AS verified_cnt
            FROM (
                SELECT DISTINCT dm.audio_sample_id
                FROM dataset_memberships dm
                JOIN datasets d ON d.id = dm.dataset_id AND d.current_version = dm.dataset_version
                WHERE d.archived = 0
            ) dm
            JOIN audio_samples a ON a.id = dm.audio_sample_id
            LEFT JOIN reference_versions rv ON rv.audio_sample_id = a.id AND rv.is_active = 1
            """
        ).fetchone()

        latest_bm = conn.execute(
            "SELECT id, code, created_at, status, config_json FROM benchmark_runs ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        latest_bm_dto = None
        if latest_bm:
            cfg = json.loads(latest_bm["config_json"] or "{}")
            latest_bm_dto = {
                "id": latest_bm["id"],
                "code": latest_bm["code"],
                "created_at": latest_bm["created_at"],
                "status": latest_bm["status"],
                "model_count": len(cfg.get("models") or []),
            }

        items = []
        for r in rows:
            if search and search.lower() not in (r["name"] + " " + r["description"] + " " + r["current_version"]).lower():
                continue
            stats = conn.execute(
                """
                SELECT COUNT(a.id) AS audio_count,
                       COALESCE(SUM(a.duration_s), 0) AS total_duration_s,
                       COUNT(CASE WHEN rv.status = 'verified' THEN 1 END) AS verified_count
                FROM dataset_memberships dm
                JOIN audio_samples a ON a.id = dm.audio_sample_id
                LEFT JOIN reference_versions rv ON rv.audio_sample_id = a.id AND rv.is_active = 1
                WHERE dm.dataset_id = ? AND dm.dataset_version = ?
                """,
                (r["id"], r["current_version"]),
            ).fetchone()
            bm_cnt = conn.execute(
                "SELECT COUNT(*) FROM benchmark_runs WHERE dataset_id = ?", (r["id"],)
            ).fetchone()[0]
            audio_cnt = int(stats["audio_count"] or 0)
            ver_cnt = int(stats["verified_count"] or 0)
            ds_status = "ready" if (audio_cnt > 0 and ver_cnt == audio_cnt) else ("empty" if audio_cnt == 0 else "partial")
            if status and status != "all" and ds_status != status:
                continue
            tags = json.loads(r["tags_json"] or "[]")
            if content_type and content_type != "all" and content_type not in tags:
                # Also check audio content types
                has_ct = conn.execute(
                    """
                    SELECT 1 FROM dataset_memberships dm
                    JOIN audio_samples a ON a.id = dm.audio_sample_id
                    WHERE dm.dataset_id = ? AND dm.dataset_version = ? AND a.content_type = ? LIMIT 1
                    """,
                    (r["id"], r["current_version"], content_type),
                ).fetchone()
                if not has_ct:
                    continue

            items.append(
                {
                    "id": r["id"],
                    "slug": r["slug"],
                    "name": r["name"],
                    "description": r["description"] or "",
                    "purpose": r["purpose"] or "",
                    "tags": tags,
                    "source_label": r["source_label"] or "",
                    "is_standard": bool(r["is_standard"]),
                    "current_version": r["current_version"],
                    "audio_count": audio_cnt,
                    "verified_count": ver_cnt,
                    "total_duration_s": round(float(stats["total_duration_s"] or 0.0), 1),
                    "benchmark_count": int(bm_cnt),
                    "status": ds_status,
                    "created_at": r["created_at"],
                    "updated_at": r["updated_at"],
                }
            )

        recent_benchmarks = []
        for b in conn.execute(
            """
            SELECT b.*, d.name AS dataset_name
            FROM benchmark_runs b
            LEFT JOIN datasets d ON d.id = b.dataset_id
            ORDER BY b.created_at DESC
            LIMIT 10
            """
        ).fetchall():
            cfg = json.loads(b["config_json"] or "{}")
            summ = json.loads(b["summary_json"] or "{}")
            total = int(b["total_items"] or 0)
            done = int(b["reused_items"] or 0) + int(b["success_items"] or 0) + int(b["failed_items"] or 0) + int(b["cancelled_items"] or 0)
            progress = round((done / total) * 100.0, 1) if total > 0 else 0.0
            recent_benchmarks.append(
                {
                    "id": b["id"],
                    "code": b["code"],
                    "dataset_id": b["dataset_id"],
                    "dataset_name": b["dataset_name"] or "",
                    "dataset_version": b["dataset_version"],
                    "model_count": len(cfg.get("models") or []),
                    "solution_count": int(cfg.get("total_solutions") or 0),
                    "progress_pct": progress,
                    "best_wer": summ.get("best_wer"),
                    "status": b["status"],
                    "created_at": b["created_at"],
                    "finished_at": b["finished_at"],
                }
            )

        return {
            "kpis": {
                "total_datasets": len(rows),
                "unique_audio_count": int(unique_audio_row["unique_cnt"] or 0),
                "unique_duration_hours": round(float(unique_audio_row["total_dur_s"] or 0.0) / 3600.0, 2),
                "verified_audio_count": int(unique_audio_row["verified_cnt"] or 0),
                "latest_benchmark": latest_bm_dto,
            },
            "items": items,
            "recent_benchmarks": recent_benchmarks,
        }


def create_dataset(payload: dict[str, Any]) -> dict[str, Any]:
    name = str(payload.get("name") or "").strip()
    if not name:
        raise BadRequestError("Tên bộ dữ liệu không được để trống.")
    slug = _make_slug(payload.get("slug") or name)
    now = utcnow_iso()
    ds_id = str(uuid.uuid4())
    version = "v1.0"
    audio_ids: list[str] = list(dict.fromkeys(payload.get("audio_sample_ids") or []))

    with get_conn() as conn:
        if conn.execute("SELECT 1 FROM datasets WHERE slug = ?", (slug,)).fetchone():
            slug = f"{slug}-{uuid.uuid4().hex[:4]}"
        _validate_samples_for_dataset(conn, audio_ids)
        conn.execute(
            """
            INSERT INTO datasets (
                id, slug, name, description, purpose, tags_json, source_label,
                is_standard, current_version, archived, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, ?)
            """,
            (
                ds_id, slug, name,
                str(payload.get("description") or "").strip(),
                str(payload.get("purpose") or "").strip(),
                json.dumps(payload.get("tags") or [], ensure_ascii=False),
                str(payload.get("source_label") or "Nội bộ Trí Đức").strip(),
                version, now, now,
            ),
        )
        for sid in audio_ids:
            conn.execute(
                "INSERT OR IGNORE INTO dataset_memberships (id, dataset_id, dataset_version, audio_sample_id, added_at) VALUES (?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), ds_id, version, sid, now),
            )
        conn.execute(
            "INSERT INTO dataset_versions (id, dataset_id, version, notes, changes_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()), ds_id, version,
                "Khởi tạo bộ dữ liệu",
                json.dumps({"added": len(audio_ids), "removed": 0}, ensure_ascii=False),
                now,
            ),
        )
        log_audit(conn, "dataset", ds_id, "create", f"Tạo bộ dữ liệu {name} ({version}, {len(audio_ids)} mẫu)")
    return get_dataset_detail(ds_id)


def _validate_samples_for_dataset(conn: Any, audio_ids: list[str]) -> None:
    """Enforce business rule: only audio with verified reference & valid evaluation can enter datasets."""
    for sid in audio_ids:
        row = conn.execute(
            """
            SELECT a.id, a.filename, a.evaluated, rv.status AS ref_status
            FROM audio_samples a
            LEFT JOIN reference_versions rv ON rv.audio_sample_id = a.id AND rv.is_active = 1
            WHERE a.id = ?
            """,
            (sid,),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy mẫu âm thanh '{sid}'.")
        if row["ref_status"] != "verified":
            raise BadRequestError(
                f"Mẫu '{row['filename']}' chưa có văn bản chuẩn đã xác minh nên không thể thêm vào bộ dữ liệu."
            )
        if not row["evaluated"]:
            raise BadRequestError(
                f"Mẫu '{row['filename']}' chưa có kết quả đánh giá hợp lệ nên không thể thêm vào bộ dữ liệu."
            )


def get_dataset_detail(dataset_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ? OR slug = ?", (dataset_id, dataset_id)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy bộ dữ liệu '{dataset_id}'.")
        ds_id = row["id"]
        ver = row["current_version"]

        samples = conn.execute(
            """
            SELECT a.*,
                   rv.id AS ref_id, rv.version AS ref_version, rv.text AS ref_text, rv.status AS ref_status,
                   (SELECT COUNT(*) FROM recognition_runs r WHERE r.audio_sample_id = a.id AND r.status = 'success') AS run_count
            FROM dataset_memberships dm
            JOIN audio_samples a ON a.id = dm.audio_sample_id
            LEFT JOIN reference_versions rv ON rv.audio_sample_id = a.id AND rv.is_active = 1
            WHERE dm.dataset_id = ? AND dm.dataset_version = ?
            ORDER BY dm.added_at DESC
            """,
            (ds_id, ver),
        ).fetchall()

        total_dur_s = sum(float(s["duration_s"] or 0.0) for s in samples)
        verified_cnt = sum(1 for s in samples if s["ref_status"] == "verified")
        content_counts = Counter(s["content_type"] or "unknown" for s in samples)
        accent_counts = Counter(s["accent"] or "unknown" for s in samples)
        env_counts = Counter(s["environment"] or "unknown" for s in samples)
        formats = sorted({(s["format"] or "wav").upper() for s in samples})
        sample_rates = sorted({int(s["sample_rate"] or 16000) for s in samples})

        versions = [
            {
                "id": v["id"],
                "version": v["version"],
                "notes": v["notes"] or "",
                "changes": json.loads(v["changes_json"] or "{}"),
                "created_at": v["created_at"],
            }
            for v in conn.execute(
                "SELECT * FROM dataset_versions WHERE dataset_id = ? ORDER BY created_at DESC",
                (ds_id,),
            ).fetchall()
        ]

        benchmarks = []
        for b in conn.execute(
            "SELECT * FROM benchmark_runs WHERE dataset_id = ? ORDER BY created_at DESC",
            (ds_id,),
        ).fetchall():
            cfg = json.loads(b["config_json"] or "{}")
            summ = json.loads(b["summary_json"] or "{}")
            total = int(b["total_items"] or 0)
            done = int(b["reused_items"] or 0) + int(b["success_items"] or 0) + int(b["failed_items"] or 0) + int(b["cancelled_items"] or 0)
            benchmarks.append(
                {
                    "id": b["id"],
                    "code": b["code"],
                    "dataset_version": b["dataset_version"],
                    "mode": b["mode"],
                    "status": b["status"],
                    "model_count": len(cfg.get("models") or []),
                    "solution_count": int(cfg.get("total_solutions") or 0),
                    "progress_pct": round((done / total) * 100.0, 1) if total > 0 else 0.0,
                    "coverage_pct": summ.get("coverage_pct"),
                    "best_wer": summ.get("best_wer"),
                    "best_solution": summ.get("best_solution"),
                    "created_at": b["created_at"],
                    "finished_at": b["finished_at"],
                }
            )

        return {
            "id": ds_id,
            "slug": row["slug"],
            "name": row["name"],
            "description": row["description"] or "",
            "purpose": row["purpose"] or "",
            "tags": json.loads(row["tags_json"] or "[]"),
            "source_label": row["source_label"] or "",
            "is_standard": bool(row["is_standard"]),
            "current_version": ver,
            "archived": bool(row["archived"]),
            "audio_count": len(samples),
            "verified_count": verified_cnt,
            "verified_pct": round((verified_cnt / len(samples)) * 100.0, 1) if samples else 0.0,
            "total_duration_s": round(total_dur_s, 1),
            "formats": formats,
            "sample_rates": sample_rates,
            "content_distribution": [{"key": k, "count": v} for k, v in content_counts.most_common()],
            "accent_distribution": [{"key": k, "count": v} for k, v in accent_counts.most_common()],
            "environment_distribution": [{"key": k, "count": v} for k, v in env_counts.most_common()],
            "samples": [dict(s) for s in samples],
            "versions": versions,
            "benchmarks": benchmarks,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }


def update_dataset(dataset_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy bộ dữ liệu '{dataset_id}'.")
        now = utcnow_iso()
        conn.execute(
            """
            UPDATE datasets
            SET name = ?, description = ?, purpose = ?, tags_json = ?, source_label = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                str(payload.get("name") or row["name"]).strip(),
                str(payload["description"]) if "description" in payload else row["description"],
                str(payload["purpose"]) if "purpose" in payload else row["purpose"],
                json.dumps(payload["tags"], ensure_ascii=False) if "tags" in payload else row["tags_json"],
                str(payload["source_label"]) if "source_label" in payload else row["source_label"],
                now,
                dataset_id,
            ),
        )
        log_audit(conn, "dataset", dataset_id, "update", "Cập nhật thông tin bộ dữ liệu")
    return get_dataset_detail(dataset_id)


def modify_dataset_samples(
    dataset_id: str,
    *,
    add_ids: list[str] | None = None,
    remove_ids: list[str] | None = None,
    notes: str = "",
) -> dict[str, Any]:
    """Add or remove audio memberships without duplicating or deleting physical files. Creates new dataset version."""
    add_ids = list(dict.fromkeys(add_ids or []))
    remove_ids = set(remove_ids or [])
    if not add_ids and not remove_ids:
        return get_dataset_detail(dataset_id)

    now = utcnow_iso()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy bộ dữ liệu '{dataset_id}'.")
        _validate_samples_for_dataset(conn, add_ids)

        old_ver = row["current_version"]
        new_ver = _bump_minor(old_ver)
        existing_ids = [
            r["audio_sample_id"]
            for r in conn.execute(
                "SELECT audio_sample_id FROM dataset_memberships WHERE dataset_id = ? AND dataset_version = ?",
                (dataset_id, old_ver),
            ).fetchall()
        ]
        existing_set = set(existing_ids)
        final_ids = [sid for sid in existing_ids if sid not in remove_ids]
        actually_added = 0
        for sid in add_ids:
            if sid not in existing_set:
                final_ids.append(sid)
                actually_added += 1
        actually_removed = len(existing_set & remove_ids)

        for sid in final_ids:
            conn.execute(
                "INSERT OR IGNORE INTO dataset_memberships (id, dataset_id, dataset_version, audio_sample_id, added_at) VALUES (?, ?, ?, ?, ?)",
                (str(uuid.uuid4()), dataset_id, new_ver, sid, now),
            )
        conn.execute(
            "UPDATE datasets SET current_version = ?, updated_at = ? WHERE id = ?",
            (new_ver, now, dataset_id),
        )
        conn.execute(
            "INSERT INTO dataset_versions (id, dataset_id, version, notes, changes_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (
                str(uuid.uuid4()), dataset_id, new_ver,
                notes or f"Thêm {actually_added} mẫu, loại {actually_removed} mẫu",
                json.dumps({"added": actually_added, "removed": actually_removed, "from_version": old_ver}, ensure_ascii=False),
                now,
            ),
        )
        log_audit(conn, "dataset", dataset_id, "version", f"{old_ver} -> {new_ver} (+{actually_added}/-{actually_removed})")
    return get_dataset_detail(dataset_id)


def clone_dataset(dataset_id: str, new_name: str | None = None) -> dict[str, Any]:
    detail = get_dataset_detail(dataset_id)
    sample_ids = [s["id"] for s in detail["samples"]]
    return create_dataset(
        {
            "name": new_name or f"{detail['name']} (Bản sao)",
            "description": detail["description"],
            "purpose": detail["purpose"],
            "tags": detail["tags"],
            "source_label": detail["source_label"],
            "audio_sample_ids": sample_ids,
        }
    )


def archive_dataset(dataset_id: str) -> None:
    """Soft-archive dataset to preserve historical benchmark references (MD §7)."""
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Không tìm thấy bộ dữ liệu '{dataset_id}'.")
        active_bm = conn.execute(
            "SELECT COUNT(*) FROM benchmark_runs WHERE dataset_id = ? AND status IN ('queued', 'running', 'paused')",
            (dataset_id,),
        ).fetchone()[0]
        if active_bm > 0:
            raise ConflictError("Không thể xóa bộ dữ liệu đang có phiên Benchmark chạy.")
        conn.execute("UPDATE datasets SET archived = 1, updated_at = ? WHERE id = ?", (utcnow_iso(), dataset_id))
        log_audit(conn, "dataset", dataset_id, "archive", f"Lưu trữ bộ dữ liệu {row['name']}")


def export_dataset_csv(dataset_id: str) -> tuple[str, str]:
    detail = get_dataset_detail(dataset_id)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["sample_id", "filename", "duration_s", "sample_rate", "content_type", "accent", "environment", "ref_version", "ref_status", "reference_text"])
    for s in detail["samples"]:
        writer.writerow([
            s["id"], s["filename"], s["duration_s"], s["sample_rate"],
            s["content_type"], s["accent"], s["environment"],
            s.get("ref_version") or "", s.get("ref_status") or "", s.get("ref_text") or "",
        ])
    fname = f"{detail['slug']}_{detail['current_version']}.csv"
    return fname, buf.getvalue()


def export_dataset_zip(dataset_id: str) -> tuple[str, bytes]:
    detail = get_dataset_detail(dataset_id)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        _, csv_text = export_dataset_csv(dataset_id)
        zf.writestr("manifest.csv", csv_text.encode("utf-8-sig"))
        zf.writestr(
            "metadata.json",
            json.dumps(
                {
                    "id": detail["id"],
                    "name": detail["name"],
                    "version": detail["current_version"],
                    "audio_count": detail["audio_count"],
                    "total_duration_s": detail["total_duration_s"],
                },
                ensure_ascii=False,
                indent=2,
            ),
        )
        for s in detail["samples"]:
            p = Path(s["normalized_path"] or s["original_path"])
            if p.exists():
                zf.write(p, arcname=f"audio/{s['filename']}")
    fname = f"{detail['slug']}_{detail['current_version']}.zip"
    return fname, buf.getvalue()
