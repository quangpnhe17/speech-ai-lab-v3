"""Parakeet on ONNX Runtime: same transcripts as the PyTorch/NeMo adapter (reference texts below were produced
by the PyTorch adapter on the same VIVOS clips, see artifacts/parakeet_onnx_vs_pytorch.json). Skipped when the
ONNX export or the VIVOS subset is not present on this machine."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from app.providers.stt.base import STTOptions
from app.providers.stt.parakeet_onnx import ParakeetOnnxProvider, onnx_dir

VIVOS = Path(__file__).resolve().parents[2] / "data" / "datasets" / "vivos-test" / "audio"
REFERENCE = {  # PyTorch/NeMo adapter output
    "vivos_test_0000.wav": "Tuy nhiên, cây ghép đã hoàn tất như dự kiến ông Lim nói.",
    "vivos_test_0300.wav": "Nếu bạn chọn một con đường bằng phẳng trong nghề nghiệp của mình, "
                           "bạn sẽ không bao giờ thành công thực sự.",
    "vivos_test_0060.wav": "Chúng tôi đang sống ở phía bắc nước Mỹ cách xa với cộng đồng Việt kiều bên này.",
}

pytestmark = pytest.mark.skipif(
    not ParakeetOnnxProvider().is_configured()[0] or not VIVOS.exists(),
    reason="Parakeet ONNX export or VIVOS subset not available",
)


@pytest.fixture(scope="module")
def provider() -> ParakeetOnnxProvider:
    p = ParakeetOnnxProvider()
    p.ensure_loaded("cpu")
    return p


@pytest.mark.parametrize("name,expected", sorted(REFERENCE.items()))
def test_transcript_matches_pytorch_adapter(provider, name, expected):
    x, sr = sf.read(str(VIVOS / name), dtype="float32")
    r = provider.transcribe(x, sr, STTOptions(device="cpu"))
    assert r.text == expected
    assert r.usage["runtime"] == "onnxruntime"


def test_word_timestamps_are_ordered_and_punctuation_attached(provider):
    x, sr = sf.read(str(VIVOS / "vivos_test_0300.wav"), dtype="float32")
    r = provider.transcribe(x, sr, STTOptions(device="cpu"))
    words = [w["word"] for w in r.words]
    assert " ".join(words) == r.text  # no stray "," word, text reconstructable from words
    starts = [w["start"] for w in r.words]
    assert starts == sorted(starts)
    assert all(w["end"] > w["start"] for w in r.words)
    assert r.words[-1]["end"] <= len(x) / sr + 0.1


def test_silence_matches_pytorch_behaviour(provider):
    # near-silent room noise -> nothing recognised (same as the PyTorch adapter)
    noise = (1e-4 * np.random.default_rng(0).standard_normal(16000)).astype(np.float32)
    assert provider.transcribe(noise, 16000, STTOptions(device="cpu")).text == ""
    # exact digital zeros: the checkpoint itself emits "Đ." (per-feature std = 0); PyTorch/NeMo gives the same
    assert provider.transcribe(np.zeros(16000, np.float32), 16000, STTOptions(device="cpu")).text == "Đ."


def test_rejects_wrong_sample_rate(provider):
    from app.core.errors import AppError

    with pytest.raises(AppError):
        provider.transcribe(np.zeros(8000, np.float32), 8000, STTOptions(device="cpu"))


def test_export_files_present():
    for f in ("model.onnx", "model.onnx.data", "featurizer.npz", "vocab.json", "tokenizer.model"):
        assert (onnx_dir() / f).exists(), f
