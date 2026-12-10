"""Shared fixtures. Each test session uses an isolated temporary DATA_DIR (real files, no mocks of the
filesystem). Integration tests that need the real Parakeet checkpoint or cloud credentials skip
themselves when unavailable; cloud tests additionally require LAB_ALLOW_CLOUD_TESTS=1 (they cost money).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
REAL_DATA = ROOT.parent / "data"


@pytest.fixture(scope="session", autouse=True)
def isolated_data_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    os.environ["DATA_DIR"] = str(d)
    from app.core.config import get_settings
    get_settings.cache_clear()
    s = get_settings()
    assert s.data_dir == d.resolve()
    # make the real VIVOS subset (if prepared) visible to integration tests
    src = REAL_DATA / "datasets" / "vivos-test"
    if src.exists():
        (d / "datasets").mkdir(parents=True, exist_ok=True)
        os.symlink(src, d / "datasets" / "vivos-test", target_is_directory=True) if os.name != "nt" else \
            __import__("shutil").copytree(src, d / "datasets" / "vivos-test")
    from app.storage import store
    store.ensure_layout()
    yield d


@pytest.fixture
def tone_wav(tmp_path) -> Path:
    sr = 44100
    t = np.arange(int(sr * 3.0)) / sr
    x = 0.3 * np.sin(2 * np.pi * 440 * t)
    stereo = np.stack([x, x], axis=1).astype(np.float32)
    p = tmp_path / "tone.wav"
    sf.write(str(p), stereo, sr, subtype="PCM_16")
    return p


def vivos_items(n: int = 3) -> list[dict]:
    from app.services.datasets import load_manifest
    try:
        return load_manifest("vivos-test")[:n]
    except Exception:  # noqa: BLE001
        return []


def parakeet_available() -> bool:
    from app.providers.stt.parakeet import ParakeetProvider
    p = ParakeetProvider()
    ok, _ = p.is_configured()
    return ok and p.checkpoint_path.exists()


requires_parakeet = pytest.mark.skipif(not parakeet_available(), reason="Parakeet checkpoint / NeMo not available")
requires_vivos = pytest.mark.skipif(not (REAL_DATA / "datasets" / "vivos-test" / "manifest.jsonl").exists(),
                                    reason="run scripts/prepare_datasets.py vivos first")
cloud_allowed = os.environ.get("LAB_ALLOW_CLOUD_TESTS") == "1"
