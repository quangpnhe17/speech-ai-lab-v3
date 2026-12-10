"""FFmpeg/ffprobe wrappers: probing metadata and decoding/resampling to 16 kHz mono PCM.

Resampling is done by FFmpeg's ``aresample`` filter (real sample-rate conversion with low-pass
filtering) - we never just rewrite a WAV header.
"""
from __future__ import annotations

import json
import subprocess
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from app.core.config import get_settings
from app.core.errors import AppError

ALLOWED_EXTENSIONS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".webm", ".opus"}
_NO_WINDOW = 0x08000000 if hasattr(subprocess, "STARTUPINFO") else 0  # CREATE_NO_WINDOW on Windows


@dataclass
class AudioInfo:
    duration_s: float
    sample_rate: int
    channels: int
    codec: str
    format_name: str
    bit_rate: int | None
    size_bytes: int

    def to_dict(self) -> dict:
        return asdict(self)


def _ffmpeg() -> str:
    p = get_settings().ffmpeg_path
    if not p:
        raise AppError("FFmpeg not found. Install FFmpeg and/or set FFMPEG_PATH.", code="ffmpeg_missing",
                       status_code=503)
    return p


def _ffprobe() -> str:
    p = get_settings().ffprobe_path
    if not p:
        raise AppError("ffprobe not found. Install FFmpeg and/or set FFPROBE_PATH.", code="ffmpeg_missing",
                       status_code=503)
    return p


def ffmpeg_version() -> str | None:
    try:
        out = subprocess.run([_ffmpeg(), "-version"], capture_output=True, text=True, timeout=10,
                             creationflags=_NO_WINDOW)
        return out.stdout.splitlines()[0] if out.stdout else None
    except Exception:
        return None


def probe(path: Path) -> AudioInfo:
    """Return metadata of an audio file, raising ``invalid_audio`` if it has no audio stream."""
    cmd = [_ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams",
           "-select_streams", "a", str(path)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, creationflags=_NO_WINDOW,
                           encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        raise AppError("ffprobe timed out", code="invalid_audio") from e
    if r.returncode != 0:
        raise AppError(f"Cannot read audio file: {r.stderr.strip()[:300]}", code="invalid_audio")
    data = json.loads(r.stdout or "{}")
    streams = data.get("streams") or []
    if not streams:
        raise AppError("File contains no audio stream", code="invalid_audio")
    s, fmt = streams[0], data.get("format", {})
    duration = float(s.get("duration") or fmt.get("duration") or 0.0)
    if duration <= 0:
        raise AppError("Audio duration could not be determined or is zero", code="invalid_audio")
    return AudioInfo(
        duration_s=round(duration, 3),
        sample_rate=int(s.get("sample_rate") or 0),
        channels=int(s.get("channels") or 0),
        codec=s.get("codec_name", "unknown"),
        format_name=fmt.get("format_name", "unknown"),
        bit_rate=int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,
        size_bytes=path.stat().st_size,
    )


def decode_to_wav(src: Path, dst: Path, sample_rate: int = 16000, channels: int = 1,
                  timeout: float = 1800) -> float:
    """Decode any supported input into PCM16 WAV (mono, ``sample_rate``). Returns seconds spent.

    The original file is never modified; ``dst`` is a separate normalized copy.
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp.wav")
    cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-vn",
           "-ac", str(channels), "-af", f"aresample={sample_rate}:resampler=soxr" if _has_soxr() else
           f"aresample={sample_rate}", "-ar", str(sample_rate), "-sample_fmt", "s16", "-f", "wav", str(tmp)]
    t0 = time.perf_counter()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=_NO_WINDOW,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)
        raise AppError(f"FFmpeg decode failed: {r.stderr.strip()[:300]}", code="invalid_audio")
    tmp.replace(dst)
    return time.perf_counter() - t0


def encode(src: Path, dst: Path, codec_args: list[str]) -> None:
    cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), *codec_args, str(dst)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600, creationflags=_NO_WINDOW)
    if r.returncode != 0:
        raise AppError(f"FFmpeg encode failed: {r.stderr.strip()[:300]}", code="ffmpeg_error")


_SOXR: bool | None = None


def _has_soxr() -> bool:
    global _SOXR
    if _SOXR is None:
        try:
            r = subprocess.run([_ffmpeg(), "-hide_banner", "-buildconf"], capture_output=True, text=True,
                               timeout=10, creationflags=_NO_WINDOW)
            _SOXR = "--enable-libsoxr" in r.stdout
        except Exception:
            _SOXR = False
    return _SOXR
