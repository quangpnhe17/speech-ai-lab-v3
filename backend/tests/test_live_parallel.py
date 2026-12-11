"""Live recognition with several engines at once: one audio source, engines run concurrently and in isolation.

Engines here are small in-process STT providers registered for the test (a slow "cloud" engine, an engine that
raises on every request, an engine with a bug that crashes its worker, a fast engine). They exercise the real
session code (WebSocket protocol, disk persistence, queues, pools, summaries, evaluation endpoint); no network.
The real-model variant (Parakeet) is in test_v3_integration.py.
"""
from __future__ import annotations

import json
import struct
import threading
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.providers.stt.base import Capabilities, STTProvider, STTResult

SR = 16000


class _Fake(STTProvider):
    vendor = "test"
    model_name = "fake"

    def __init__(self, pid: str, ptype: str, text: str, delay: float = 0.0, mode: str = "ok") -> None:
        self.id, self.name, self.provider_type = pid, pid, ptype
        self.capabilities = Capabilities(buffered_streaming=True, cpu=True)
        self.text, self.delay, self.mode = text, delay, mode
        self.calls: list[tuple[float, float]] = []  # (start, end) wall times of each request
        self.configured = True
        self._lock = threading.Lock()

    def is_configured(self):
        return (True, "test engine") if self.configured else (False, "no credentials (simulated)")

    def transcribe(self, audio, sr, options, cancel=None):
        t0 = time.perf_counter()
        if self.mode == "raise":
            raise RuntimeError("engine unavailable (simulated)")
        time.sleep(self.delay)
        with self._lock:
            self.calls.append((t0, time.perf_counter()))
        if self.mode == "bug":
            return None  # breaks the contract -> the target's worker crashes
        return STTResult(text=self.text)


@pytest.fixture
def engines(monkeypatch):
    from app.core.config import get_settings
    from app.providers import registry
    reg = registry._build_stt()
    fakes = {"fake-slow": _Fake("fake-slow", "cloud", "chậm", delay=1.0),
             "fake-fast": _Fake("fake-fast", "cloud", "nhanh", delay=0.05),
             "fake-raise": _Fake("fake-raise", "cloud", "", mode="raise"),
             "fake-bug": _Fake("fake-bug", "cloud", "", mode="bug"),
             "fake-nocred": _Fake("fake-nocred", "cloud", "")}
    fakes["fake-nocred"].configured = False  # never depend on the machine's real Gemini/AWS credentials
    reg.update(fakes)
    monkeypatch.setattr(get_settings(), "allow_cloud", True)
    yield fakes
    for k in fakes:
        reg.pop(k, None)


@pytest.fixture(scope="module")
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def _tone(seconds: float) -> bytes:
    t = np.arange(int(seconds * SR)) / SR
    x = 0.3 * np.sin(2 * np.pi * 220 * t)
    return (x * 32767).astype("<i2").tobytes()


def _run(client, targets, pcm, realtime=True):
    rid = client.post("/api/recordings", json={"name": "pytest-parallel"}).json()["id"]
    msgs = []
    with client.websocket_connect(f"/ws/recordings/{rid}") as ws:
        ws.send_text(json.dumps({"type": "start", "sample_rate": SR, "confirm_cloud": True, "targets": targets}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append({**m, "_t": time.perf_counter()})
            if m["type"] in ("ready", "error") and m.get("target") is None:
                break
        frame = 3200
        for seq, i in enumerate(range(0, len(pcm), frame)):
            ws.send_bytes(struct.pack("<I", seq) + pcm[i:i + frame])
            if realtime:
                time.sleep(0.1)
        t_stop = time.perf_counter()
        ws.send_text(json.dumps({"type": "stop"}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append({**m, "_t": time.perf_counter()})
            if m["type"] == "stopped":
                break
    return rid, msgs, t_stop


def _fixed(tid, provider):
    return {"id": tid, "label": tid, "provider": provider, "live": {"strategy": "fixed", "chunk_seconds": 2,
                                                                     "partials": False}}


def test_engines_run_concurrently_and_failures_stay_isolated(client, engines):
    targets = [_fixed("slow", "fake-slow"), _fixed("fast", "fake-fast"), _fixed("raise", "fake-raise"),
               _fixed("bug", "fake-bug")]
    pcm = _tone(8.0)
    rid, msgs, t_stop = _run(client, targets, pcm)
    ready = next(m for m in msgs if m["type"] == "ready")
    assert {t["id"]: t["status"] for t in ready["targets"]} == {k: "running" for k in ("slow", "fast", "raise", "bug")}
    stopped = msgs[-1]
    assert stopped["duration_s"] == pytest.approx(8.0, abs=0.01), "one shared capture, nothing lost"
    st = stopped["targets"]

    # the engine that errors on every request: every segment is an explicit failed gap, the target still completes
    assert st["raise"]["failed_chunks"] == st["raise"]["chunks"] == 4
    assert any(m["type"] == "error" and m.get("target") == "raise" for m in msgs)
    # the engine whose worker crashes: marked failed, does not hang Stop
    assert st["bug"]["status"] == "failed" and "worker crashed" in st["bug"]["reason"]
    # healthy engines are unaffected by both
    for k, word in (("slow", "chậm"), ("fast", "nhanh")):
        assert st[k]["status"] == "completed", k
        assert st[k]["failed_chunks"] == 0 and st[k]["chunks"] == 4
        assert st[k]["transcript"] == " ".join([word] * 4)
        assert st[k]["rtf"] is not None and st[k]["processed_audio_s"] == pytest.approx(8.0, abs=0.01)

    # concurrency: requests of the slow and the fast engine overlap in time (not one engine after the other)
    slow, fast = engines["fake-slow"].calls, engines["fake-fast"].calls
    overlaps = sum(1 for a in fast for b in slow if a[0] < b[1] and b[0] < a[1])
    assert overlaps >= 1, (slow, fast)
    # the fast engine's results are not held back by the slow one: each fast final arrives soon after its cut
    fast_finals = [m for m in msgs if m["type"] == "final" and m.get("target") == "fast"]
    assert all(f["latency_s"] < 0.5 for f in fast_finals)
    first_fast = min(m["_t"] for m in fast_finals)
    last_slow = max(m["_t"] for m in msgs if m["type"] == "final" and m.get("target") == "slow")
    assert first_fast < last_slow
    # live stats carry per-engine figures for the comparison table
    s = [m for m in msgs if m["type"] == "stats" and m.get("target") == "fast"]
    assert s and s[-1]["time_to_first_final_s"] is not None and s[-1]["latency_mean_s"] is not None

    # accuracy against a reference typed afterwards, per engine; ineligible/failed engines are not scored as 0
    ev = client.post(f"/api/recordings/{rid}/evaluate", json={"reference_text": "nhanh nhanh nhanh nhanh"}).json()
    assert ev["targets"]["fast"]["normalized"]["wer"] == 0.0
    assert ev["targets"]["slow"]["normalized"]["wer"] == 1.0
    # per-engine files on disk
    rec = client.get(f"/api/recordings/{rid}").json()
    assert rec["status"] == "completed" and len(rec["targets"]) == 4


def test_unconfigured_or_unconsented_engine_does_not_block_the_others(client, engines):
    targets = [_fixed("fast", "fake-fast"), {"id": "gem", "provider": "fake-nocred"}]
    _, msgs, _ = _run(client, targets, _tone(4.0), realtime=False)
    ready = next(m for m in msgs if m["type"] == "ready")
    st = {t["id"]: t for t in ready["targets"]}
    assert st["fast"]["status"] == "running" and st["gem"]["status"] == "ineligible"
    assert msgs[-1]["targets"]["fast"]["transcript"] == "nhanh nhanh"


def test_per_engine_preprocessing_is_independent():
    from app.audio import preprocess as pre
    x = (np.random.default_rng(0).standard_normal(SR) * 0.05).astype(np.float32)
    a = pre.apply(x, SR, pre.PreprocessConfig())
    b = pre.apply(x, SR, pre.PreprocessConfig(lowpass_hz=3000, normalize="peak"))
    assert a is x, "baseline: identity, the engine gets the audio unchanged"
    assert np.max(np.abs(b)) == pytest.approx(10 ** (-1 / 20), rel=1e-3)
    assert pre.PreprocessConfig(lowpass_hz=3000).label() == "lp3000"
