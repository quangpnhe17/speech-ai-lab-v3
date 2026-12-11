"""POST /api/v3/audio/upload: real files through ffmpeg into the isolated DATA_DIR (conftest)."""
from __future__ import annotations

import io
import subprocess

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.database import ensure_db_initialized, reset_init_cache
from app.main import app


@pytest.fixture(autouse=True)
def _db():
    reset_init_cache()
    ensure_db_initialized()
    yield
    reset_init_cache()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _wav_bytes(seconds: float = 2.0, sr: int = 44100, stereo: bool = True) -> bytes:
    t = np.arange(int(sr * seconds)) / sr
    x = (0.2 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
    data = np.stack([x, x], axis=1) if stereo else x
    buf = io.BytesIO()
    sf.write(buf, data, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def _uploads() -> set[str]:
    d = get_settings().data_dir / "uploads"
    return {p.name for p in d.iterdir()} if d.exists() else set()


def test_upload_wav_is_normalized_registered_and_streamable(client):
    r = client.post("/api/v3/audio/upload", files={"file": ("ghi âm thử.wav", _wav_bytes(), "audio/wav")})
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["filename"].endswith(".wav") and abs(s["duration_s"] - 2.0) < 0.05
    assert s["normalized_path"].endswith("normalized_16k.wav")
    info = sf.info(s["normalized_path"])
    assert info.samplerate == 16000 and info.channels == 1
    a = client.get(f"/api/v3/audio/{s['id']}/stream")
    assert a.status_code == 200 and a.content[:4] == b"RIFF"
    q = client.get(f"/api/v3/audio/{s['id']}/quality")
    assert q.status_code == 200 and q.json()["verdict"] in ("good", "fair", "poor")


def test_upload_mp3_through_ffmpeg(client, tmp_path):
    from app.audio.ffmpeg import _ffmpeg as ffmpeg_path

    src = tmp_path / "in.wav"
    src.write_bytes(_wav_bytes(1.5, stereo=False))
    mp3 = tmp_path / "in.mp3"
    subprocess.run([ffmpeg_path(), "-y", "-loglevel", "error", "-i", str(src), str(mp3)], check=True)
    r = client.post("/api/v3/audio/upload", files={"file": ("clip.mp3", mp3.read_bytes(), "audio/mpeg")})
    assert r.status_code == 200, r.text
    assert sf.info(r.json()["normalized_path"]).samplerate == 16000


def test_rejects_unsupported_extension_without_leftovers(client):
    before = _uploads()
    r = client.post("/api/v3/audio/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400
    assert _uploads() == before


def test_rejects_empty_and_corrupt_files_and_cleans_up(client):
    before = _uploads()
    r = client.post("/api/v3/audio/upload", files={"file": ("empty.wav", b"", "audio/wav")})
    assert r.status_code == 400
    r = client.post("/api/v3/audio/upload", files={"file": ("broken.wav", b"RIFF....not audio", "audio/wav")})
    assert r.status_code >= 400
    assert _uploads() == before  # failed uploads leave no directory behind
