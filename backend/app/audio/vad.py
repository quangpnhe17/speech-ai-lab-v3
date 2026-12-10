"""Speech activity detection used by segmentation (file) and endpointing (live).

Two detectors, both returning speech regions ``[(start_s, end_s), ...]``:

* ``energy`` - frame RMS in dBFS against an *adaptive* noise floor (10th percentile of the frame energies,
  i.e. measured on this audio, not a fixed constant). No dependency. Robust on clean audio, weak on noise.
* ``silero`` - Silero VAD (MIT, https://github.com/snakers4/silero-vad), a small neural VAD working on
  512-sample windows at 16 kHz. Optional: used only when the ``silero-vad`` package is importable.

VAD decides "is there voice", nothing more: it does not understand sentences, meaning or speakers. Its regions
are used to choose *where audio may be cut*; audio outside speech regions is never deleted from storage.
"""
from __future__ import annotations

import threading
from dataclasses import dataclass

import numpy as np

FRAME_MS = 30


@dataclass
class VadParams:
    threshold: float = 0.5  # Silero speech probability threshold
    min_speech_ms: int = 250
    min_silence_ms: int = 300  # shorter pauses are not treated as boundaries
    speech_pad_ms: int = 100
    energy_margin_db: float = 10.0  # energy detector: speech = frame dB > noise floor + margin
    energy_abs_floor_db: float = -55.0  # never treat frames quieter than this as speech


def frame_db(samples: np.ndarray, sr: int, frame_ms: int = FRAME_MS) -> np.ndarray:
    hop = max(1, int(sr * frame_ms / 1000))
    n = len(samples) // hop
    if n == 0:
        return np.zeros(0, dtype=np.float32)
    x = samples[: n * hop].astype(np.float32).reshape(n, hop)
    rms = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
    return (20 * np.log10(rms + 1e-12)).astype(np.float32)


def noise_floor_db(db: np.ndarray) -> float:
    return float(np.percentile(db, 10)) if len(db) else -100.0


def energy_threshold_db(db: np.ndarray, p: VadParams) -> float:
    return max(noise_floor_db(db) + p.energy_margin_db, p.energy_abs_floor_db)


def _mask_to_regions(mask: np.ndarray, frame_s: float, p: VadParams, duration: float) -> list[tuple[float, float]]:
    regions: list[list[float]] = []
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            regions.append([i * frame_s, j * frame_s])
            i = j
        else:
            i += 1
    # merge regions separated by pauses shorter than min_silence, drop too-short speech, pad
    merged: list[list[float]] = []
    for r in regions:
        # pause lengths are quantized to whole frames and onsets/offsets smear by ~1 frame on each side
        if merged and r[0] - merged[-1][1] < p.min_silence_ms / 1000 + 2 * frame_s:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    pad = p.speech_pad_ms / 1000
    out = [(max(0.0, a - pad), min(duration, b + pad)) for a, b in merged if b - a >= p.min_speech_ms / 1000]
    # padding can make neighbours overlap again
    res: list[tuple[float, float]] = []
    for a, b in out:
        if res and a <= res[-1][1]:
            res[-1] = (res[-1][0], max(res[-1][1], b))
        else:
            res.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in res]


def energy_regions(samples: np.ndarray, sr: int, p: VadParams | None = None) -> list[tuple[float, float]]:
    p = p or VadParams()
    db = frame_db(samples, sr)
    if not len(db):
        return []
    thr = energy_threshold_db(db, p)
    return _mask_to_regions(db > thr, FRAME_MS / 1000, p, len(samples) / sr)


# ------------------------------------------------------------------ Silero
_silero_model = None
_silero_lock = threading.Lock()


def silero_available() -> bool:
    try:
        import importlib.util
        return importlib.util.find_spec("silero_vad") is not None
    except Exception:  # noqa: BLE001
        return False


def silero_version() -> str | None:
    try:
        from importlib.metadata import version
        return version("silero-vad")
    except Exception:  # noqa: BLE001
        return None


def _silero():
    global _silero_model
    if _silero_model is None:
        from silero_vad import load_silero_vad
        _silero_model = load_silero_vad(onnx=False)
    return _silero_model


def silero_regions(samples: np.ndarray, sr: int, p: VadParams | None = None) -> list[tuple[float, float]]:
    """Speech regions from Silero VAD (CPU). Requires 8 or 16 kHz mono float32."""
    p = p or VadParams()
    if sr not in (8000, 16000):
        raise ValueError("Silero VAD supports 8 kHz and 16 kHz only")
    import torch
    from silero_vad import get_speech_timestamps
    with _silero_lock:  # the JIT model keeps internal state; one caller at a time
        model = _silero()
        ts = get_speech_timestamps(torch.from_numpy(np.ascontiguousarray(samples, dtype=np.float32)), model,
                                   sampling_rate=sr, threshold=p.threshold, min_speech_duration_ms=p.min_speech_ms,
                                   min_silence_duration_ms=p.min_silence_ms, speech_pad_ms=p.speech_pad_ms,
                                   return_seconds=True)
    return [(round(float(t["start"]), 3), round(float(t["end"]), 3)) for t in ts]


def speech_regions(samples: np.ndarray, sr: int, detector: str = "energy",
                   p: VadParams | None = None) -> tuple[list[tuple[float, float]], str]:
    """Returns (regions, detector_actually_used). Falls back to energy when Silero is not installed."""
    if detector == "silero":
        if silero_available():
            return silero_regions(samples, sr, p), "silero"
        return energy_regions(samples, sr, p), "energy (silero not installed)"
    return energy_regions(samples, sr, p), "energy"


def pauses_from_regions(regions: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    """Non-speech gaps between speech regions (including leading/trailing silence)."""
    gaps: list[tuple[float, float]] = []
    prev = 0.0
    for a, b in regions:
        if a > prev:
            gaps.append((prev, a))
        prev = max(prev, b)
    if duration > prev:
        gaps.append((prev, duration))
    return gaps


def tail_is_pause(samples: np.ndarray, sr: int, pause_s: float, floor_db: float, p: VadParams,
                  detector: str = "energy") -> bool:
    """Live endpointing: True when the last ``pause_s`` seconds contain no speech.

    ``floor_db`` is the session's running noise floor (energy detector). With Silero, the last ~1 s is scored by
    the neural VAD instead; the energy check is still applied so that pure digital silence ends a segment fast.
    """
    n = int(pause_s * sr)
    if len(samples) < n or n <= 0:
        return False
    tail = samples[-n:]
    db = frame_db(tail, sr)
    thr = max(floor_db + p.energy_margin_db, p.energy_abs_floor_db)
    energy_pause = bool(len(db)) and float(np.mean(db > thr)) < 0.1
    if detector == "silero" and silero_available() and sr == 16000:
        ctx = samples[-max(n, sr):]  # give the model ~1 s of context
        regs = silero_regions(ctx, sr, VadParams(threshold=p.threshold, min_speech_ms=60, min_silence_ms=50,
                                                 speech_pad_ms=0))
        start_tail = len(ctx) / sr - pause_s
        return not any(b > start_tail for _, b in regs)
    return energy_pause
