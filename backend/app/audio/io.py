"""Audio file I/O helpers that avoid loading long audio fully into RAM."""
from __future__ import annotations

import io
import wave
from pathlib import Path

import numpy as np
import soundfile as sf


def wav_duration(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / float(info.samplerate)


def read_segment(path: Path, start_s: float, end_s: float) -> tuple[np.ndarray, int]:
    """Read [start_s, end_s) as float32 mono without reading the rest of the file."""
    with sf.SoundFile(str(path)) as f:
        sr = f.samplerate
        a = max(0, int(round(start_s * sr)))
        b = min(f.frames, int(round(end_s * sr)))
        f.seek(a)
        data = f.read(max(0, b - a), dtype="float32", always_2d=True)
    return data.mean(axis=1) if data.shape[1] > 1 else data[:, 0], sr


def read_all(path: Path) -> tuple[np.ndarray, int]:
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return (data.mean(axis=1) if data.shape[1] > 1 else data[:, 0]), sr


def float_to_wav_bytes(samples: np.ndarray, sr: int) -> bytes:
    pcm = np.clip(samples, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm16.tobytes())
    return buf.getvalue()


def pcm16_bytes(samples: np.ndarray) -> bytes:
    return (np.clip(samples, -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


def pcm16_file_to_wav(pcm_path: Path, wav_path: Path, sr: int) -> None:
    """Wrap a raw little-endian PCM16 mono file into a WAV container (streamed, constant memory)."""
    with open(pcm_path, "rb") as src, wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        while True:
            block = src.read(1 << 20)
            if not block:
                break
            w.writeframes(block)


def read_pcm16_range(pcm_path: Path, sr: int, start_sample: int, end_sample: int) -> np.ndarray:
    with open(pcm_path, "rb") as f:
        f.seek(start_sample * 2)
        raw = f.read(max(0, end_sample - start_sample) * 2)
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
