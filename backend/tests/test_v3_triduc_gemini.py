"""TriDuc Phase 1 baseline (Gemini on fixed 10 s chunks), Gemini Live wiring and Gemini transient retries.
No cloud calls: the Gemini adapter is replaced by a recording fake."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from app.db.database import ensure_db_initialized, reset_init_cache
from app.providers.stt.base import Capabilities, STTResult
from app.services import experiments
from app.services.model_catalog import get_model
from app.services.techniques import build_solution_spec


@pytest.fixture(autouse=True)
def _reset_v3_db():
    reset_init_cache()
    ensure_db_initialized()
    yield
    reset_init_cache()


class _FakeGemini:
    id = "gemini"
    provider_type = "cloud"
    capabilities = Capabilities(batch=True, buffered_streaming=True)

    def __init__(self) -> None:
        self.clip_seconds: list[float] = []
        self.models: list[str | None] = []

    def is_configured(self):
        return True, "fake"

    def transcribe(self, audio, sr, options, cancel=None):
        self.clip_seconds.append(round(len(audio) / sr, 2))
        self.models.append(options.model)
        return STTResult(text="xin chào", segments=[{"start": 0.0, "end": len(audio) / sr, "text": "xin chào"}])


def _sample(tmp_path, seconds: float) -> dict:
    sr = 16000
    t = np.arange(int(sr * seconds)) / sr
    # voiced-like signal everywhere so no chunk is skipped as silence
    x = (0.2 * np.sin(2 * np.pi * 180 * t) * (1 + 0.5 * np.sin(2 * np.pi * 3 * t))).astype(np.float32)
    p = tmp_path / "long.wav"
    sf.write(str(p), x, sr, subtype="PCM_16")
    return experiments.register_audio_sample(
        source_type="upload", source_ref_id=None, filename="long.wav", original_path=str(p),
        normalized_path=str(p), duration_s=seconds, sample_rate=sr, channels=1, fmt="wav", source_label="test",
    )


def test_triduc_phase1_is_seeded_as_fixed_raw_only_gemini():
    m = get_model("triduc-phase1")
    assert m["display_name"] == "TriDuc Phase 1"
    assert m["adapter_id"] == "gemini"
    assert m["params"]["fixed_chunk_seconds"] == 10
    assert m["params"]["live"] == {"strategy": "fixed", "chunk_seconds": 10, "partials": False}
    assert m["compatible_technique_ids"] == []  # fixed baseline: RAW only


@pytest.mark.parametrize("mode", ["batch", "replay"])
def test_triduc_phase1_cuts_audio_into_fixed_10s_chunks(tmp_path, monkeypatch, mode):
    fake = _FakeGemini()
    monkeypatch.setattr(experiments, "stt_providers", lambda: {"gemini": fake})
    s = _sample(tmp_path, 35.0)
    m = get_model("triduc-phase1")
    spec = build_solution_spec(m["id"], [], mode=mode)
    res = experiments._execute_single_solution(
        __import__("pathlib").Path(s["normalized_path"]), s["id"], m, spec, mode=mode)
    assert res["status"] == "success", res
    assert fake.clip_seconds == [10.0, 10.0, 10.0, 5.0]
    assert set(fake.models) == {m["model_id"]}


def test_plain_gemini_is_not_chunked_in_batch(tmp_path, monkeypatch):
    fake = _FakeGemini()
    monkeypatch.setattr(experiments, "stt_providers", lambda: {"gemini": fake})
    s = _sample(tmp_path, 35.0)
    m = get_model("gemini")
    spec = build_solution_spec(m["id"], [], mode="batch")
    experiments._execute_single_solution(__import__("pathlib").Path(s["normalized_path"]), s["id"], m, spec)
    assert fake.clip_seconds == [35.0]


def test_gemini_live_is_registered_as_native_streaming():
    from app.providers.registry import stt_providers

    p = stt_providers()["gemini-live"]
    assert p.capabilities.native_streaming is True
    assert hasattr(p, "open_stream")
    m = get_model("gemini-live")
    assert m["adapter_id"] == "gemini-live"


def test_gemini_retries_transport_drops_then_succeeds(monkeypatch):
    from app.providers.stt import gemini

    monkeypatch.setattr(gemini.time, "sleep", lambda *_: None)

    class RemoteProtocolError(Exception):
        pass

    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise RemoteProtocolError("Server disconnected without sending a response.")
        return "ok"

    out, attempts = gemini.call_with_retry(flaky, retries=3, what="t")
    assert out == "ok" and attempts == 2


def test_gemini_does_not_retry_non_transient_errors(monkeypatch):
    from app.core.errors import AppError
    from app.providers.stt import gemini

    monkeypatch.setattr(gemini.time, "sleep", lambda *_: None)
    calls = {"n": 0}

    def bad():
        calls["n"] += 1
        raise ValueError("invalid argument")

    with pytest.raises(AppError):
        gemini.call_with_retry(bad, retries=3, what="t")
    assert calls["n"] == 1
