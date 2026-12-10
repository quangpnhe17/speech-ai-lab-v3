"""Real STFT spectral subtraction / Wiener-style audio denoising.

Uses ``scipy.signal.stft`` / ``istft`` so it works reliably on CPU without
requiring external native binaries, while genuinely suppressing stationary
background noise and preserving speech intelligibility.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import istft, stft


def spectral_denoise(
    samples: np.ndarray,
    sample_rate: int = 16000,
    *,
    strength: float = 0.55,
    noise_floor: float = 0.08,
) -> np.ndarray:
    """Apply soft spectral gating / Wiener-style noise suppression to float32 mono audio."""
    if samples.size < 512:
        return samples.astype(np.float32, copy=True)

    x = np.asarray(samples, dtype=np.float32)
    strength = float(np.clip(strength, 0.0, 1.0))
    noise_floor = float(np.clip(noise_floor, 0.01, 0.5))
    if strength <= 0.0:
        return x.copy()

    nperseg = 512 if sample_rate >= 16000 else 256
    noverlap = nperseg // 2
    _, _, Zxx = stft(x, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)
    mag = np.abs(Zxx)
    phase = np.angle(Zxx)

    # Estimate noise spectrum from the quietest 15% of time frames per frequency bin.
    frame_energy = np.mean(mag ** 2, axis=0)
    k = max(1, int(len(frame_energy) * 0.15))
    quiet_idx = np.argsort(frame_energy)[:k]
    noise_mag = np.median(mag[:, quiet_idx], axis=1, keepdims=True) + 1e-8

    # Over-subtraction factor scaled by strength, smoothed Wiener-like gain
    alpha = 0.6 + 1.8 * strength
    snr_post = (mag ** 2) / (noise_mag ** 2)
    snr_prior = np.maximum(snr_post - alpha, 0.0)
    gain = snr_prior / (snr_prior + 1.0)
    gain = np.maximum(gain, noise_floor)

    Z_clean = (mag * gain) * np.exp(1j * phase)
    _, cleaned = istft(Z_clean, fs=sample_rate, nperseg=nperseg, noverlap=noverlap)

    # Match original length and prevent clipping
    if cleaned.size > x.size:
        cleaned = cleaned[: x.size]
    elif cleaned.size < x.size:
        cleaned = np.pad(cleaned, (0, x.size - cleaned.size))
    return np.clip(cleaned, -1.0, 1.0).astype(np.float32)
