"""Post-recording audio quality assessment on synthetic signals with known levels (no models)."""
from __future__ import annotations

import numpy as np

from app.audio.quality import assess

SR = 16000


def _speech_like(seconds: float, amp: float, noise: float = 0.0005, seed: int = 0) -> np.ndarray:
    """Voiced bursts (1.2 s on / 0.5 s off) over a low noise floor."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(SR * seconds)) / SR
    env = ((t % 1.7) < 1.2).astype(np.float32)
    voice = amp * np.sin(2 * np.pi * 180 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 4 * t))
    return (voice * env + noise * rng.standard_normal(len(t))).astype(np.float32)


def codes(r):
    return {i["code"] for i in r["issues"]}


def test_good_recording():
    r = assess(_speech_like(8, 0.15), SR)
    assert r["verdict"] == "good", r["issues"]
    assert r["level_vs_target"]["status"] == "ok"
    assert len(r["envelope"]) == 480 and r["speech_regions"]


def test_quiet_recording_reports_how_much_lower_than_normal():
    r = assess(_speech_like(8, 0.006), SR)  # ~ -45 dBFS speech
    assert "too_quiet" in codes(r)
    assert r["verdict"] == "poor"
    cmp_ = r["level_vs_target"]
    assert cmp_["status"] == "low" and cmp_["diff_db"] < -15
    assert cmp_["text"].startswith("Giọng nói nhỏ hơn mức chuẩn")


def test_clipping_detected():
    x = np.clip(_speech_like(6, 1.6), -1.0, 1.0)
    r = assess(x, SR)
    assert "clipping" in codes(r) and r["verdict"] == "poor"


def test_noisy_recording():
    r = assess(_speech_like(8, 0.05, noise=0.03), SR)
    assert codes(r) & {"noisy", "some_noise"}


def test_silence_and_short_audio():
    r = assess(np.zeros(SR // 2, np.float32), SR)
    assert {"too_short"} <= codes(r)
    assert r["verdict"] == "poor"


def test_low_original_sample_rate_flagged():
    r = assess(_speech_like(4, 0.15), SR, original_sample_rate=8000)
    assert "low_sample_rate" in codes(r)
