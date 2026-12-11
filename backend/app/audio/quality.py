"""Recorded-audio quality assessment (post-recording, not real time).

Builds on ``preprocess.analyze`` (measured signal statistics) and turns them into a verdict, a list of issues and
concrete suggestions for the person recording. Thresholds are common speech-recording rules of thumb, documented
here so results are reproducible; they describe the *capture*, not a model's accuracy:

  speech level (90th pct frame dBFS)   < -35 too quiet (poor) | < -28 quiet (fair) | > -3 very hot (fair)
  clipping (|x| >= 0.999)              > 0.1 % poor           | > 0.01 % fair
  SNR estimate (speech - noise floor)  < 10 dB poor           | < 20 dB fair
  speech ratio (energy VAD)            < 10 % poor            | < 25 % fair
  DC offset                            > 0.02 fair
  duration                             < 1 s poor
  sample rate (original file)          < 16 kHz fair (models expect 16 kHz)
The SNR is an estimate from frame-energy percentiles (see ``analyze``), not a measured SNR.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from app.audio import vad
from app.audio.preprocess import analyze

ENVELOPE_POINTS = 480
TARGET_SPEECH_DBFS = -20.0  # typical speech level for ASR capture; good range -28..-6 dBFS
GOOD_RANGE_DBFS = (-28.0, -6.0)


def _issue(level: str, code: str, title: str, detail: str, suggestion: str) -> dict[str, str]:
    return {"level": level, "code": code, "title": title, "detail": detail, "suggestion": suggestion}


def assess(samples: np.ndarray, sr: int, *, original_sample_rate: int | None = None) -> dict[str, Any]:
    x = np.asarray(samples, dtype=np.float32)
    m = analyze(x, sr)
    issues: list[dict[str, str]] = []
    dur = float(m.get("duration_s") or 0.0)

    if dur < 1.0:
        issues.append(_issue("poor", "too_short", "Bản ghi quá ngắn",
                             f"Chỉ {dur:.1f} giây âm thanh.", "Ghi ít nhất vài giây lời nói liên tục."))
    if dur > 0:
        speech = float(m["speech_level_dbfs"])
        if speech < -35:
            issues.append(_issue("poor", "too_quiet", "Giọng nói quá nhỏ",
                                 f"Mức giọng nói khoảng {speech:.0f} dBFS (nên trong khoảng −28 đến −6 dBFS).",
                                 "Nói gần micro hơn (15–30 cm) hoặc tăng input gain của micro trong hệ điều hành."))
        elif speech < -28:
            issues.append(_issue("fair", "quiet", "Giọng nói hơi nhỏ",
                                 f"Mức giọng nói khoảng {speech:.0f} dBFS.",
                                 "Tiến gần micro hơn một chút hoặc tăng nhẹ input gain."))
        elif float(m["peak_dbfs"]) > -1 and speech > -3:
            issues.append(_issue("fair", "too_hot", "Âm lượng quá lớn",
                                 f"Mức giọng nói khoảng {speech:.0f} dBFS, sát ngưỡng tối đa.",
                                 "Giảm input gain hoặc lùi xa micro để tránh vỡ tiếng."))

        clip = float(m["clipping_ratio"]) * 100
        if clip > 0.1:
            issues.append(_issue("poor", "clipping", "Âm thanh bị vỡ (clipping)",
                                 f"{clip:.2f}% mẫu chạm ngưỡng tối đa.",
                                 "Giảm input gain hoặc nói nhỏ lại; vỡ tiếng làm mô hình nhận sai phụ âm."))
        elif clip > 0.01:
            issues.append(_issue("fair", "clipping_light", "Có vài chỗ vỡ tiếng nhẹ",
                                 f"{clip:.3f}% mẫu chạm ngưỡng tối đa.", "Giảm nhẹ input gain."))

        snr = float(m["snr_estimate_db"])
        floor = float(m["noise_floor_dbfs"])
        if snr < 10:
            issues.append(_issue("poor", "noisy", "Nhiễu nền lớn so với giọng nói",
                                 f"SNR ước tính {snr:.0f} dB (nhiễu nền {floor:.0f} dBFS).",
                                 "Ghi ở nơi yên tĩnh hơn, tắt quạt/điều hòa, hoặc dùng micro gần miệng; "
                                 "có thể thử kỹ thuật A. Khử nhiễu."))
        elif snr < 20:
            issues.append(_issue("fair", "some_noise", "Có nhiễu nền",
                                 f"SNR ước tính {snr:.0f} dB (nhiễu nền {floor:.0f} dBFS).",
                                 "Giảm tiếng ồn xung quanh hoặc nói gần micro hơn."))

        ratio = float(m["speech_ratio"]) * 100
        if ratio < 10:
            issues.append(_issue("poor", "little_speech", "Gần như không có tiếng nói",
                                 f"Chỉ {ratio:.0f}% thời lượng có tiếng nói.",
                                 "Kiểm tra đã chọn đúng micro và micro không bị tắt tiếng."))
        elif ratio < 25:
            issues.append(_issue("fair", "mostly_silence", "Phần lớn là im lặng",
                                 f"{ratio:.0f}% thời lượng có tiếng nói.",
                                 "Bình thường nếu có nhiều khoảng nghỉ; bắt đầu nói ngay sau khi bấm ghi."))

        if abs(float(m["dc_offset"])) > 0.02:
            issues.append(_issue("fair", "dc_offset", "Tín hiệu bị lệch DC",
                                 f"Lệch DC {float(m['dc_offset']):+.3f}.",
                                 "Thường do micro/sound card; kỹ thuật B. Chuẩn hóa âm lượng có loại bỏ lệch DC."))

    if original_sample_rate and original_sample_rate < 16000:
        issues.append(_issue("fair", "low_sample_rate", "Tần số lấy mẫu thấp",
                             f"File gốc {original_sample_rate} Hz (mô hình dùng 16 kHz).",
                             "Ghi ở 16 kHz trở lên; upsample không khôi phục được dải tần đã mất."))

    # "Is my recording quieter than normal?": speech level relative to the usual target for ASR capture
    level_cmp = None
    if dur > 0:
        speech = float(m["speech_level_dbfs"])
        diff = round(speech - TARGET_SPEECH_DBFS, 1)
        lo, hi = GOOD_RANGE_DBFS
        if speech < lo:
            text = f"Giọng nói nhỏ hơn mức chuẩn {abs(diff):.0f} dB"
        elif speech > hi:
            text = f"Giọng nói lớn hơn mức chuẩn {abs(diff):.0f} dB"
        else:
            text = "Mức giọng nói nằm trong vùng chuẩn" + (f" ({diff:+.0f} dB so với −20 dBFS)" if abs(diff) >= 1 else "")
        level_cmp = {"speech_dbfs": round(speech, 1), "target_dbfs": TARGET_SPEECH_DBFS,
                     "good_range_dbfs": list(GOOD_RANGE_DBFS), "diff_db": diff,
                     "status": "low" if speech < lo else ("high" if speech > hi else "ok"), "text": text}

    if any(i["level"] == "poor" for i in issues):
        verdict = "poor"
    elif issues:
        verdict = "fair"
    else:
        verdict = "good"

    return {
        "verdict": verdict,
        "verdict_label": {"good": "Tốt", "fair": "Chấp nhận được", "poor": "Kém"}[verdict],
        "metrics": m,
        "level_vs_target": level_cmp,
        "issues": issues,
        "envelope": _envelope(x),
        "speech_regions": [[round(a, 2), round(b, 2)] for a, b in vad.energy_regions(x, sr)] if dur else [],
        "thresholds_doc": "app/audio/quality.py",
    }


def _envelope(x: np.ndarray, points: int = ENVELOPE_POINTS) -> list[float]:
    """Peak amplitude per bucket (0..1) for drawing the waveform overview."""
    if len(x) == 0:
        return []
    n = min(points, len(x))
    edges = np.linspace(0, len(x), n + 1).astype(int)
    return [round(float(np.max(np.abs(x[a:b]))) if b > a else 0.0, 4) for a, b in zip(edges[:-1], edges[1:])]
