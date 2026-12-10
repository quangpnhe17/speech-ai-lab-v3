"""Benchmark presets: target sets that change ONE variable at a time (docs/STT_QUALITY_EXPERIMENT_PLAN.md).

Presets only fill the target table; the user can still edit everything. Cloud targets are included only in the
presets that are about cloud engines, and they still require explicit consent at run time.
"""
from __future__ import annotations

P = "parakeet-ctc-0.6b-vi"


def _t(label: str, provider: str = P, device: str | None = "cpu", **kw) -> dict:
    t = {"label": label, "provider": provider, "device": device, "precision": "fp32", "batch_size": 1,
         "chunking": {"strategy": "full", "chunk_seconds": 10, "overlap_seconds": 0, "skip_silence": True},
         "preprocessing": {}, "postprocessing": {"merge": "overlap_align", "repair_boundaries": False},
         "live": {"strategy": "endpoint"}}
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(t.get(k), dict):
            t[k] = {**t[k], **v}
        else:
            t[k] = v
    return t


def all_presets() -> list[dict]:
    seg = lambda s, **kw: {"strategy": s, "chunk_seconds": 10, "overlap_seconds": 0, "skip_silence": True, **kw}  # noqa: E731
    return [
        {"id": "segmentation", "group": "B", "modes": ["file"],
         "title": {"vi": "So sánh cách chia audio", "en": "Compare audio segmentation"},
         "description": {"vi": "Cùng Parakeet, cùng audio; chỉ thay đổi cách chia audio trước khi nhận diện.",
                         "en": "Same Parakeet model and audio; only the audio segmentation changes."},
         "targets": [_t("Fixed 10 s", chunking=seg("fixed")),
                     _t("Adaptive 10 s (V2)", chunking=seg("adaptive")),
                     _t("Silence (pause-driven)", chunking=seg("silence")),
                     _t("Silero VAD (pause-driven)", chunking=seg("silero_vad")),
                     _t("Overlap 10 s / 2 s", chunking=seg("overlap", overlap_seconds=2)),
                     _t("Long-form (full file)", chunking=seg("full"))]},
        {"id": "merge", "group": "D", "modes": ["file"],
         "title": {"vi": "So sánh cách ghép transcript", "en": "Compare transcript merging"},
         "description": {"vi": "Cùng chia overlap 10 s / 2 s; chỉ thay đổi cách ghép kết quả các đoạn.",
                         "en": "Same 10 s / 2 s overlapping chunks; only the merge method changes."},
         "targets": [_t("Concatenate (Phase-1 style)", chunking=seg("overlap", overlap_seconds=2),
                        postprocessing={"merge": "concat"}),
                     _t("Timestamp ownership", chunking=seg("overlap", overlap_seconds=2),
                        postprocessing={"merge": "timestamp"}),
                     _t("Overlap alignment", chunking=seg("overlap", overlap_seconds=2),
                        postprocessing={"merge": "overlap_align"})]},
        {"id": "text", "group": "E", "modes": ["file"],
         "title": {"vi": "So sánh xử lý dấu câu ở ranh giới", "en": "Compare boundary punctuation repair"},
         "description": {"vi": "Cùng chia cố định 10 s; bật/tắt sửa dấu câu tại chỗ cắt giữa câu.",
                         "en": "Same fixed 10 s chunks; boundary punctuation repair on/off."},
         "targets": [_t("Fixed 10 s, raw", chunking=seg("fixed")),
                     _t("Fixed 10 s, repaired", chunking=seg("fixed"), postprocessing={"repair_boundaries": True})]},
        {"id": "preprocessing", "group": "C", "modes": ["file"],
         "title": {"vi": "So sánh tiền xử lý audio", "en": "Compare audio preprocessing"},
         "description": {"vi": "Cùng model và cách chia; chỉ bật/tắt từng bước tiền xử lý.",
                         "en": "Same model and segmentation; one preprocessing step at a time."},
         "targets": [_t("No preprocessing", chunking=seg("silence")),
                     _t("Peak normalization", chunking=seg("silence"), preprocessing={"normalize": "peak"}),
                     _t("RMS -20 dBFS", chunking=seg("silence"), preprocessing={"normalize": "rms", "target_dbfs": -20}),
                     _t("High-pass 80 Hz", chunking=seg("silence"), preprocessing={"highpass_hz": 80})]},
        {"id": "live", "group": "F", "modes": ["live", "replay"],
         "title": {"vi": "So sánh nhận diện trực tiếp", "en": "Compare live recognition"},
         "description": {"vi": "Cùng Parakeet; so sánh cắt theo khoảng nghỉ với cắt theo thời gian.",
                         "en": "Same Parakeet; pause-driven endpointing vs time-driven chunks."},
         "targets": [_t("Endpoint (speech-driven)", live={"strategy": "endpoint"}),
                     _t("Adaptive 10 s (V2 live)", live={"strategy": "adaptive", "chunk_seconds": 10}),
                     _t("Fixed 10 s (Phase-1-like)", live={"strategy": "fixed", "chunk_seconds": 10})]},
        {"id": "device", "group": "P2", "modes": ["file"],
         "title": {"vi": "So sánh CPU / GPU", "en": "Compare CPU / GPU"},
         "description": {"vi": "Cùng pipeline; chỉ khác thiết bị (chỉ số tốc độ, không phải chất lượng).",
                         "en": "Same pipeline; only the device changes (speed, not quality)."},
         "targets": [_t("CPU", chunking=seg("silence")), _t("GPU", device="cuda", chunking=seg("silence"))]},
        {"id": "engines", "group": "A", "modes": ["file", "replay", "live"],
         "title": {"vi": "So sánh công nghệ nhận diện", "en": "Compare recognition engines"},
         "description": {"vi": "Cùng audio, cùng cách chia theo khoảng nghỉ; chỉ thay đổi công nghệ. Gemini/AWS cần "
                               "khóa và xác nhận gửi dữ liệu.",
                         "en": "Same audio and pause-driven segmentation; only the engine changes. Gemini/AWS need "
                               "credentials and consent."},
         "targets": [_t("Parakeet", chunking=seg("silence")),
                     _t("Gemini", provider="gemini", device=None, chunking=seg("silence")),
                     _t("Amazon Transcribe", provider="aws-transcribe-batch", device=None, chunking=seg("full"))]},
        {"id": "legacy", "group": "G", "modes": ["file", "replay"],
         "title": {"vi": "So sánh với hệ thống Trí Đức", "en": "Legacy comparison (Tri Duc)"},
         "description": {"vi": "Legacy Baseline đang BỊ CHẶN (thiếu source STT của Trí Đức). Preset chỉ gồm bản "
                               "xấp xỉ kiểu Phase-1 — không phải baseline chính xác.",
                         "en": "Legacy Baseline is BLOCKED (Tri Duc STT source missing). The preset only contains a "
                               "Phase-1-style approximation - not the exact baseline."},
         "blocked": True,
         "targets": [_t("Phase-1-style approximation (Gemini, fixed 10 s, concat)", provider="gemini", device=None,
                        chunking=seg("fixed"), postprocessing={"merge": "concat"},
                        live={"strategy": "fixed", "chunk_seconds": 10}),
                     _t("Parakeet improved (pause-driven)", chunking=seg("silence"))]},
    ]
