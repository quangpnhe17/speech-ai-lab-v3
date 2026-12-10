"""Canonical Processing Techniques Registry, Combination Generator & Pipeline Executor.

Every technique has a stable ID, version, pipeline stage, parameter schema,
model/mode compatibility, and real signal/transcript processing implementation.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass
from typing import Any

import numpy as np

from app.audio.denoise import spectral_denoise
from app.audio.preprocess import PreprocessConfig, apply as preprocess_array
from app.core.errors import BadRequestError


TECHNIQUE_REGISTRY: list[dict[str, Any]] = [
    {
        "id": "denoise_spectral",
        "short_code": "A",
        "name": "Khử nhiễu",
        "name_en": "Spectral Noise Reduction",
        "group": "audio_denoise",
        "group_label": "Khử nhiễu âm thanh",
        "stage": "audio_preprocess",
        "order": 10,
        "version": "1.0.0",
        "description": "Giảm tạp âm nền bằng lọc phổ STFT / Wiener thích nghi, bảo toàn giọng nói tiếng Việt.",
        "implemented": True,
        "enabled": True,
        "compatible_modes": ["batch", "streaming", "replay"],
        "compatible_models": ["parakeet-ctc-0.6b-vi", "parakeet-ctc-0.6b-vi-onnx", "gemini", "azure-speech", "aws-transcribe-batch", "aws-transcribe-streaming", "phowhisper", "faster-whisper"],
        "parameters_schema": [
            {"key": "strength", "label": "Cường độ khử nhiễu", "type": "number", "min": 0.1, "max": 1.0, "step": 0.05, "default": 0.55},
            {"key": "noise_floor", "label": "Ngưỡng sàn nhiễu", "type": "number", "min": 0.02, "max": 0.3, "step": 0.02, "default": 0.08},
        ],
        "default_params": {"strength": 0.55, "noise_floor": 0.08},
        "doc_ref": "/knowledge/04-digital-audio",
    },
    {
        "id": "audio_normalize",
        "short_code": "B",
        "name": "Chuẩn hóa âm lượng",
        "name_en": "Audio Normalization & Filtering",
        "group": "audio_gain",
        "group_label": "Chuẩn hóa & lọc tần số",
        "stage": "audio_preprocess",
        "order": 20,
        "version": "1.0.0",
        "description": "Ổn định mức âm lượng mục tiêu (RMS/Peak), khử lệch DC và lọc thông cao 80Hz loại bỏ tiếng ù.",
        "implemented": True,
        "enabled": True,
        "compatible_modes": ["batch", "streaming", "replay"],
        "compatible_models": ["parakeet-ctc-0.6b-vi", "parakeet-ctc-0.6b-vi-onnx", "gemini", "azure-speech", "aws-transcribe-batch", "aws-transcribe-streaming", "phowhisper", "faster-whisper"],
        "parameters_schema": [
            {"key": "target_dbfs", "label": "Âm lượng mục tiêu (dBFS)", "type": "number", "min": -30.0, "max": -10.0, "step": 1.0, "default": -20.0},
            {"key": "highpass_hz", "label": "Lọc thông cao (Hz)", "type": "number", "min": 0, "max": 200, "step": 10, "default": 80},
            {"key": "dc_remove", "label": "Khử lệch DC", "type": "boolean", "default": True},
        ],
        "default_params": {"target_dbfs": -20.0, "highpass_hz": 80, "dc_remove": True},
        "doc_ref": "/knowledge/04-digital-audio",
    },
    {
        "id": "vad_chunking",
        "short_code": "C",
        "name": "Chia đoạn thông minh",
        "name_en": "Smart VAD Chunking",
        "stage": "segmentation",
        "group": "vad_chunking",
        "group_label": "VAD & Chia đoạn",
        "order": 30,
        "version": "1.0.0",
        "description": "Phát hiện khoảng lặng bằng VAD (Silero/Energy) để cắt đoạn tại ranh giới tự nhiên, tránh cắt giữa từ.",
        "implemented": True,
        "enabled": True,
        "compatible_modes": ["batch", "streaming", "replay"],
        "compatible_models": ["parakeet-ctc-0.6b-vi", "parakeet-ctc-0.6b-vi-onnx", "gemini", "azure-speech", "aws-transcribe-batch", "phowhisper", "faster-whisper"],
        "parameters_schema": [
            {"key": "max_chunk_s", "label": "Độ dài đoạn tối đa (giây)", "type": "number", "min": 5, "max": 60, "step": 5, "default": 25},
            {"key": "min_silence_ms", "label": "Khoảng lặng tối thiểu (ms)", "type": "number", "min": 150, "max": 1200, "step": 50, "default": 400},
        ],
        "default_params": {"max_chunk_s": 25, "min_silence_ms": 400},
        "doc_ref": "/knowledge/13-segmentation-quality",
    },
    {
        "id": "chunk_overlap",
        "short_code": "D",
        "name": "Chồng lấn âm thanh",
        "name_en": "Chunk Overlap & Boundary Merge",
        "stage": "segmentation",
        "group": "overlap",
        "group_label": "Chồng lấn & ghép ranh giới",
        "order": 40,
        "version": "1.0.0",
        "description": "Thêm vùng chồng lấn tại các điểm cắt bắt buộc và ghép transcript theo căn chỉnh từ để chống mất/lặp từ.",
        "implemented": True,
        "enabled": True,
        "compatible_modes": ["batch", "replay"],
        "compatible_models": ["parakeet-ctc-0.6b-vi", "parakeet-ctc-0.6b-vi-onnx", "gemini", "phowhisper", "faster-whisper"],
        "parameters_schema": [
            {"key": "overlap_s", "label": "Thời lượng chồng lấn (giây)", "type": "number", "min": 0.5, "max": 5.0, "step": 0.5, "default": 2.0},
            {"key": "merge_strategy", "label": "Chiến lược ghép", "type": "select", "options": ["overlap_align", "timestamp"], "default": "overlap_align"},
        ],
        "default_params": {"overlap_s": 2.0, "merge_strategy": "overlap_align"},
        "doc_ref": "/knowledge/13-segmentation-quality",
    },
    {
        "id": "transcript_postprocess",
        "short_code": "E",
        "name": "Hậu xử lý văn bản",
        "name_en": "Transcript Post-processing",
        "stage": "transcript_postprocess",
        "group": "transcript",
        "group_label": "Hậu xử lý transcript",
        "order": 50,
        "version": "1.0.0",
        "description": "Sửa dấu câu tại ranh giới cắt, loại bỏ lặp từ ranh giới và tự động chia đoạn theo khoảng dừng.",
        "implemented": True,
        "enabled": True,
        "compatible_modes": ["batch", "streaming", "replay"],
        "compatible_models": ["parakeet-ctc-0.6b-vi", "parakeet-ctc-0.6b-vi-onnx", "gemini", "azure-speech", "aws-transcribe-batch", "aws-transcribe-streaming", "phowhisper", "faster-whisper"],
        "parameters_schema": [
            {"key": "repair_boundaries", "label": "Sửa dấu câu tại ranh giới", "type": "boolean", "default": True},
            {"key": "paragraphs", "label": "Tự động ngắt đoạn", "type": "boolean", "default": True},
            {"key": "paragraph_pause_s", "label": "Khoảng dừng ngắt đoạn (giây)", "type": "number", "min": 0.8, "max": 4.0, "step": 0.2, "default": 1.8},
        ],
        "default_params": {"repair_boundaries": True, "paragraphs": True, "paragraph_pause_s": 1.8},
        "doc_ref": "/knowledge/13-segmentation-quality",
    },
]

_TECH_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in TECHNIQUE_REGISTRY}


def list_techniques() -> list[dict[str, Any]]:
    return [dict(t) for t in TECHNIQUE_REGISTRY]


def get_technique(tech_id: str) -> dict[str, Any] | None:
    t = _TECH_BY_ID.get(tech_id)
    return dict(t) if t else None


def set_technique_enabled(tech_id: str, enabled: bool) -> dict[str, Any]:
    t = _TECH_BY_ID.get(tech_id)
    if not t:
        raise BadRequestError(f"Kỹ thuật '{tech_id}' không tồn tại.")
    t["enabled"] = bool(enabled)
    return dict(t)


def is_technique_compatible(tech_id: str, model_id: str, mode: str = "batch") -> tuple[bool, str]:
    t = _TECH_BY_ID.get(tech_id)
    if not t:
        return False, f"Kỹ thuật '{tech_id}' không tồn tại."
    if not t["implemented"]:
        return False, f"Kỹ thuật '{t['name']}' chưa được triển khai."
    if not t["enabled"]:
        return False, f"Kỹ thuật '{t['name']}' đang bị tắt."
    if mode not in t["compatible_modes"]:
        return False, f"Kỹ thuật '{t['name']}' không hỗ trợ chế độ '{mode}'."
    if model_id not in t["compatible_models"]:
        return False, f"Model '{model_id}' không hỗ trợ kỹ thuật '{t['name']}'."
    return True, ""


def build_solution_spec(
    model_id: str,
    technique_ids: list[str],
    params_override: dict[str, dict[str, Any]] | None = None,
    mode: str = "batch",
) -> dict[str, Any]:
    """Construct canonical ordered pipeline specification & deterministic hash."""
    params_override = params_override or {}
    steps: list[dict[str, Any]] = []
    seen: set[str] = set()
    for tid in technique_ids:
        if tid in seen:
            continue
        seen.add(tid)
        ok, reason = is_technique_compatible(tid, model_id, mode)
        if not ok:
            raise BadRequestError(reason)
        t = _TECH_BY_ID[tid]
        merged_params = dict(t["default_params"])
        if tid in params_override and isinstance(params_override[tid], dict):
            merged_params.update(params_override[tid])
        steps.append(
            {
                "id": tid,
                "short_code": t["short_code"],
                "name": t["name"],
                "stage": t["stage"],
                "order": t["order"],
                "version": t["version"],
                "params": merged_params,
            }
        )
    # Keep deterministic pipeline stage order
    steps.sort(key=lambda s: (s["order"], s["id"]))

    if not steps:
        config_code = "RAW"
        config_label = "RAW"
    else:
        config_code = "+".join(s["short_code"] for s in steps)
        config_label = "+".join(s["short_code"] for s in steps)

    canonical_obj = {
        "mode": mode,
        "steps": [
            {"id": s["id"], "version": s["version"], "params": s["params"]}
            for s in steps
        ],
    }
    pipeline_hash = hashlib.sha256(
        json.dumps(canonical_obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:16]

    return {
        "config_code": config_code,
        "config_label": config_label,
        "solution_key": f"{model_id}::{config_code}::{pipeline_hash}",
        "pipeline_hash": pipeline_hash,
        "mode": mode,
        "steps": steps,
    }


def generate_combinations(
    model_id: str,
    selected_techniques: list[str],
    *,
    combo_mode: str = "all_combinations",
    custom_combos: list[list[str]] | None = None,
    params_override: dict[str, dict[str, Any]] | None = None,
    mode: str = "batch",
    include_raw: bool = True,
) -> dict[str, Any]:
    """Generate valid pipeline combinations for one model.

    Rules (per MD §8 & §14):
    - ``raw_only``: [RAW] (1 config)
    - ``single_each``: [RAW] + each valid technique individually (e.g. 3 techniques -> 4 configs)
    - ``all_combinations``: [RAW] + all non-empty subsets of valid techniques (e.g. 3 techniques -> 8 configs)
    - ``custom``: user-specified technique lists (optionally including RAW)
    """
    valid_techs: list[str] = []
    incompatible: list[dict[str, str]] = []
    for tid in selected_techniques:
        ok, reason = is_technique_compatible(tid, model_id, mode)
        if ok:
            if tid not in valid_techs:
                valid_techs.append(tid)
        else:
            incompatible.append({"technique_id": tid, "reason": reason})

    combos_raw: list[list[str]] = []
    if combo_mode == "raw_only":
        combos_raw = [[]]
    elif combo_mode == "single_each":
        if include_raw:
            combos_raw.append([])
        for tid in valid_techs:
            combos_raw.append([tid])
    elif combo_mode == "all_combinations":
        if include_raw:
            combos_raw.append([])
        for r in range(1, len(valid_techs) + 1):
            for subset in itertools.combinations(valid_techs, r):
                combos_raw.append(list(subset))
    elif combo_mode == "custom":
        if include_raw:
            combos_raw.append([])
        for c in (custom_combos or []):
            clean = [tid for tid in c if tid in valid_techs]
            if clean not in combos_raw:
                combos_raw.append(clean)
    else:
        raise BadRequestError(f"combo_mode không hợp lệ: '{combo_mode}'.")

    solutions = [
        build_solution_spec(model_id, combo, params_override=params_override, mode=mode)
        for combo in combos_raw
    ]
    warning = None
    if len(solutions) > 16:
        warning = f"Số tổ hợp lớn ({len(solutions)} cấu hình cho 1 model) có thể tốn nhiều thời gian và tài nguyên."

    return {
        "model_id": model_id,
        "combo_mode": combo_mode,
        "count": len(solutions),
        "solutions": solutions,
        "incompatible": incompatible,
        "warning": warning,
    }


def apply_audio_pipeline(
    samples: np.ndarray,
    sample_rate: int,
    steps: list[dict[str, Any]],
) -> tuple[np.ndarray, dict[str, Any]]:
    """Execute real audio preprocessing techniques in order on float32 mono PCM."""
    x = np.asarray(samples, dtype=np.float32).copy()
    applied: list[str] = []
    for step in steps:
        sid = step.get("id")
        params = step.get("params") or {}
        if sid == "denoise_spectral":
            x = spectral_denoise(
                x,
                sample_rate,
                strength=float(params.get("strength", 0.55)),
                noise_floor=float(params.get("noise_floor", 0.08)),
            )
            applied.append("denoise_spectral")
        elif sid == "audio_normalize":
            cfg = PreprocessConfig(
                dc_remove=bool(params.get("dc_remove", True)),
                highpass_hz=float(params.get("highpass_hz", 80.0)),
                normalize="rms",
                target_dbfs=float(params.get("target_dbfs", -20.0)),
            )
            x = preprocess_array(x, sample_rate, cfg)
            applied.append("audio_normalize")
    return x, {"applied_audio_steps": applied}
