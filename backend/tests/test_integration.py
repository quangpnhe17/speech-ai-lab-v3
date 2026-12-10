"""Integration tests against the real FastAPI app, real FFmpeg, real Parakeet model and real
WebSocket streaming. Skipped automatically when the model/dataset is not available.
Cloud tests run only with credentials AND LAB_ALLOW_CLOUD_TESTS=1 (they cost money)."""
from __future__ import annotations

import json
import struct
import time

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from tests.conftest import cloud_allowed, requires_parakeet, requires_vivos, vivos_items


@pytest.fixture(scope="module")
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def wait_job(client, job_id, timeout=300):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(job_id)


def test_health_openapi_and_error_envelope(client):
    assert client.get("/api/health").json()["status"] == "ok"
    paths = client.get("/openapi.json").json()["paths"]
    for p in ["/api/health", "/api/models", "/api/recordings", "/api/transcriptions", "/api/benchmarks",
              "/api/datasets", "/api/benchmarks/from-live", "/api/benchmarks/{bid}/analysis", "/api/jobs/{job_id}"]:
        assert p in paths
    # V3 scope: summarization / diarization / TTS are DEFERRED (ENABLE_DEFERRED_FEATURES=false by default):
    # their code is kept but their routes are not mounted.
    for p in ["/api/diarizations", "/api/summaries", "/api/tts"]:
        assert p not in paths
    r = client.get("/api/recordings/not-a-uuid")
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_id"
    r = client.post("/api/transcriptions", json={"source": {"type": "upload"}, "provider": "nope"})
    assert r.status_code == 404 and "error" in r.json()


def test_upload_wav_and_reject_bad_type(client, tone_wav):
    with open(tone_wav, "rb") as f:
        r = client.post("/api/uploads", files={"file": ("tone.wav", f, "audio/wav")})
    assert r.status_code == 200, r.text
    meta = r.json()
    assert meta["audio"]["sample_rate"] == 44100 and meta["normalized"]["sample_rate"] == 16000
    r = client.post("/api/uploads", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 415


def test_cloud_requires_explicit_confirmation(client, monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setattr(get_settings(), "gemini_api_key", "dummy-key-not-used")
    r = client.post("/api/transcriptions", json={"source": {"type": "dataset", "name": "vivos-test"}, "provider": "gemini"})
    assert r.status_code in (412, 404)
    if r.status_code == 412:
        assert r.json()["error"]["code"] == "cloud_confirmation_required"


@requires_parakeet
@requires_vivos
def test_parakeet_real_inference_on_vivos(client):
    it = vivos_items(1)[0]
    r = client.post("/api/transcriptions", json={"source": {"type": "dataset", "name": "vivos-test", "id": it["id"]},
                                                 "provider": "parakeet-ctc-0.6b-vi", "device": "cpu"})
    assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["id"])
    assert j["status"] == "completed", j
    res = client.get(f"/api/transcriptions/{j['id']}/result").json()
    assert res["evaluation"]["available"] and res["evaluation"]["normalized"]["wer"] < 0.3
    assert res["metrics"]["rtf"] > 0 and res["words"], "word timestamps expected"
    assert client.get(f"/api/transcriptions/{j['id']}/export?format=srt").text.startswith("1\n")


@requires_parakeet
@requires_vivos
def test_websocket_live_streaming_persistence_and_partial_last_chunk(client):
    items = vivos_items(2)
    audio = np.concatenate([sf.read(i["audio_filepath"], dtype="float32")[0] for i in items])
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    rid = client.post("/api/recordings", json={"name": "pytest"}).json()["id"]
    msgs = []
    with client.websocket_connect(f"/ws/recordings/{rid}") as ws:
        ws.send_text(json.dumps({"type": "start", "provider": "parakeet-ctc-0.6b-vi", "device": "cpu",
                                 "chunk_seconds": 4, "partials": False, "sample_rate": 16000}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] in ("ready", "error"):
                break
        assert m["type"] == "ready", m
        frame = 3200  # 100 ms
        for seq, i in enumerate(range(0, len(pcm), frame)):
            ws.send_bytes(struct.pack("<I", seq) + pcm[i:i + frame])
        ws.send_text(json.dumps({"type": "stop"}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] == "stopped":
                break
    finals = [m for m in msgs if m["type"] == "final"]
    assert len(finals) >= 2
    assert m["duration_s"] == pytest.approx(len(audio) / 16000, abs=0.01), "no audio lost"
    assert not m["gaps"]
    assert any(x["type"] == "ack" for x in msgs)
    rec = client.get(f"/api/recordings/{rid}").json()
    assert rec["status"] == "completed"
    wav = client.get(f"/api/recordings/{rid}/audio")
    assert wav.status_code == 200 and wav.content[:4] == b"RIFF"
    from app.benchmark.accuracy import evaluate
    ref = " ".join(i["text"] for i in items)
    assert evaluate(ref, m["transcript"])["wer"] < 0.35


@requires_parakeet
@requires_vivos
def test_benchmark_execution_and_reports(client):
    r = client.post("/api/benchmarks", json={"source": {"type": "dataset", "name": "vivos-test", "limit": 3},
                                             "targets": [{"provider": "parakeet-ctc-0.6b-vi", "device": "cpu"},
                                                         {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu",
                                                          "chunking": {"strategy": "fixed", "chunk_seconds": 5}}],
                                             "repeats": 2, "warmup_runs": 1})
    assert r.status_code == 200, r.text
    bid = r.json()["benchmark_id"]
    j = wait_job(client, r.json()["job"]["id"])
    assert j["status"] == "completed", j
    b = client.get(f"/api/benchmarks/{bid}").json()
    t = b["results"]["targets"][0]
    assert t["successful"] == 6 and t["accuracy"]["normalized"]["wer"] < 0.3 and t["rtf"] > 0
    assert t["latency"]["count"] == 6 and t["latency"]["p95_s"] is None  # < 20 samples -> no p95
    for fmt in ("json", "csv", "md", "txt"):
        assert client.get(f"/api/benchmarks/{bid}/report?format={fmt}").status_code == 200
    assert client.delete(f"/api/benchmarks/{bid}").status_code == 200


@pytest.mark.skipif(not cloud_allowed, reason="set LAB_ALLOW_CLOUD_TESTS=1 with credentials to run paid cloud tests")
@requires_vivos
def test_gemini_real(client):
    from app.core.config import get_settings
    if not get_settings().gemini_api_key:
        pytest.skip("GEMINI_API_KEY not set")
    it = vivos_items(1)[0]
    r = client.post("/api/transcriptions", json={"source": {"type": "dataset", "name": "vivos-test", "id": it["id"]},
                                                 "provider": "gemini", "confirm_cloud": True})
    j = wait_job(client, r.json()["id"])
    assert j["status"] == "completed", j


@pytest.mark.skipif(not cloud_allowed, reason="set LAB_ALLOW_CLOUD_TESTS=1 with credentials to run paid cloud tests")
@requires_vivos
def test_aws_transcribe_batch_real(client):
    from app.providers.stt.aws_transcribe import AwsTranscribeBatchProvider
    ok, reason = AwsTranscribeBatchProvider().is_configured()
    if not ok:
        pytest.skip(reason)
    it = vivos_items(1)[0]
    r = client.post("/api/transcriptions", json={"source": {"type": "dataset", "name": "vivos-test", "id": it["id"]},
                                                 "provider": "aws-transcribe-batch", "confirm_cloud": True})
    j = wait_job(client, r.json()["id"], timeout=600)
    assert j["status"] == "completed", j
