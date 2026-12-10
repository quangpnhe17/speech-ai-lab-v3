"""Audio preprocessing options (experiment group C) and signal quality analysis.

Every option is OFF by default and independent, so each can be benchmarked alone. Processing is applied to the
in-memory copy handed to the ASR engine; the stored original audio and the normalized 16 kHz copy are never
modified. No noise reduction is offered: none has been shown to help these engines on our data.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from app.audio import vad


@dataclass
class PreprocessConfig:
    dc_remove: bool = False
    highpass_hz: float = 0.0  # 0 = off; 1st-order high-pass (e.g. 80 Hz rumble removal)
    lowpass_hz: float = 0.0  # 0 = off; 2nd-order low-pass (e.g. 7000 Hz hiss removal; must be < sr/2)
    normalize: str = "none"  # none | peak | rms
    target_dbfs: float = -20.0  # rms target (peak target = -1 dBFS)

    @property
    def is_identity(self) -> bool:
        return not self.dc_remove and self.highpass_hz <= 0 and self.lowpass_hz <= 0 and self.normalize == "none"

    def label(self) -> str:
        if self.is_identity:
            return "none"
        parts = []
        if self.dc_remove:
            parts.append("dc")
        if self.highpass_hz > 0:
            parts.append(f"hp{self.highpass_hz:g}")
        if self.lowpass_hz > 0:
            parts.append(f"lp{self.lowpass_hz:g}")
        if self.normalize != "none":
            parts.append(f"{self.normalize}{self.target_dbfs:g}" if self.normalize == "rms" else "peak")
        return "+".join(parts)

    def to_dict(self) -> dict:
        return asdict(self)


def _highpass(x: np.ndarray, sr: int, fc: float) -> np.ndarray:
    # 1st-order RC high-pass, y[n] = a*(y[n-1] + x[n] - x[n-1]); vectorised enough for minutes of audio
    rc = 1.0 / (2 * np.pi * fc)
    a = rc / (rc + 1.0 / sr)
    y = np.empty_like(x)
    prev_y, prev_x = 0.0, 0.0
    for i in range(len(x)):  # noqa: SIM113 - simple and exact; ~0.3 s per minute of 16 kHz audio
        prev_y = a * (prev_y + x[i] - prev_x)
        prev_x = x[i]
        y[i] = prev_y
    return y


def apply(samples: np.ndarray, sr: int, cfg: PreprocessConfig | None) -> np.ndarray:
    if cfg is None or cfg.is_identity or len(samples) == 0:
        return samples
    x = samples.astype(np.float32, copy=True)
    if cfg.dc_remove:
        x -= float(np.mean(x))
    if cfg.highpass_hz > 0:
        try:
            from scipy.signal import butter, sosfilt  # available as a NeMo dependency
            sos = butter(2, cfg.highpass_hz, btype="highpass", fs=sr, output="sos")
            x = sosfilt(sos, x).astype(np.float32)
        except ImportError:
            x = _highpass(x, sr, cfg.highpass_hz).astype(np.float32)
    if 0 < cfg.lowpass_hz < sr / 2:
        from scipy.signal import butter, sosfilt
        sos = butter(2, cfg.lowpass_hz, btype="lowpass", fs=sr, output="sos")
        x = sosfilt(sos, x).astype(np.float32)
    if cfg.normalize == "peak":
        peak = float(np.max(np.abs(x)))
        if peak > 1e-6:
            x *= (10 ** (-1 / 20)) / peak
    elif cfg.normalize == "rms":
        rms = float(np.sqrt(np.mean(x * x)))
        if rms > 1e-6:
            x *= (10 ** (cfg.target_dbfs / 20)) / rms
        x = np.clip(x, -1.0, 1.0)
    return x


def analyze(samples: np.ndarray, sr: int) -> dict:
    """Signal quality summary. Measured, not inferred: no SNR claim beyond a noise-floor based estimate."""
    if len(samples) == 0:
        return {"duration_s": 0.0}
    x = samples.astype(np.float32)
    peak = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x * x)))
    db = vad.frame_db(x, sr)
    floor = vad.noise_floor_db(db)
    speech_level = float(np.percentile(db, 90)) if len(db) else -100.0
    regions = vad.energy_regions(x, sr)
    dur = len(x) / sr
    to_db = lambda v: round(20 * np.log10(v + 1e-12), 1)  # noqa: E731
    return {
        "duration_s": round(dur, 3), "sample_rate": sr,
        "peak_dbfs": to_db(peak), "rms_dbfs": to_db(rms),
        "clipping_ratio": round(float(np.mean(np.abs(x) >= 0.999)), 5),
        "dc_offset": round(float(np.mean(x)), 5),
        "noise_floor_dbfs": round(floor, 1), "speech_level_dbfs": round(speech_level, 1),
        "snr_estimate_db": round(speech_level - floor, 1),
        "speech_ratio": round(sum(b - a for a, b in regions) / dur, 3) if dur else 0.0,
        "method": "30 ms frames; noise floor = 10th percentile frame dB, speech level = 90th percentile; "
                  "SNR estimate = difference (rough indicator, not a measured SNR)",
    }
