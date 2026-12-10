"""V3 integration tests: real FastAPI app, real FFmpeg, real Parakeet inference, real WebSocket audio.

The "microphone" here is real VIVOS speech sent as PCM frames over the WebSocket (fake microphone input) - the
AI inference is NOT mocked. Cloud targets are only used to verify isolation/consent; no cloud request is sent.
"""
from __future__ import annotations

import json
import struct
import time

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from tests.conftest import requires_parakeet, requires_vivos, vivos_items


@pytest.fixture(scope="module")
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def wait_job(client, job_id, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/api/jobs/{job_id}").json()
        if j["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.5)
    raise TimeoutError(job_id)


def vivos_pcm(n=3, gap_s=0.8):
    items = vivos_items(n)
    parts = []
    for it in items:
        parts.append(sf.read(it["audio_filepath"], dtype="float32")[0])
        parts.append(np.zeros(int(gap_s * 16000), np.float32))
    audio = np.concatenate(parts)
    return items, audio, (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()


def run_ws(client, start_msg, pcm, realtime=False):
    rid = client.post("/api/recordings", json={"name": "pytest-v3"}).json()["id"]
    msgs = []
    with client.websocket_connect(f"/ws/recordings/{rid}") as ws:
        ws.send_text(json.dumps(start_msg))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] in ("ready", "error"):
                break
        if m["type"] == "error":
            while m["type"] != "stopped":
                m = json.loads(ws.receive_text())
                msgs.append(m)
            return rid, msgs
        frame = 3200
        for seq, i in enumerate(range(0, len(pcm), frame)):
            ws.send_bytes(struct.pack("<I", seq) + pcm[i:i + frame])
            if realtime:
                time.sleep(0.1)
        ws.send_text(json.dumps({"type": "stop"}))
        while True:
            m = json.loads(ws.receive_text())
            msgs.append(m)
            if m["type"] == "stopped":
                break
    return rid, msgs


@requires_parakeet
@requires_vivos
def test_live_benchmark_one_source_many_targets_with_isolation(client):
    items, audio, pcm = vivos_pcm(3)
    start = {"type": "start", "sample_rate": 16000, "name": "live-bench", "confirm_cloud": False, "targets": [
        {"id": "endpoint", "label": "Endpoint", "provider": "parakeet-ctc-0.6b-vi", "device": "cpu",
         "live": {"strategy": "endpoint", "partials": False}, "postprocessing": {"repair_boundaries": True}},
        {"id": "fixed", "label": "Fixed 4 s", "provider": "parakeet-ctc-0.6b-vi", "device": "cpu",
         "live": {"strategy": "fixed", "chunk_seconds": 4, "partials": False}},
        {"id": "cloud", "label": "Gemini", "provider": "gemini"},
        {"id": "gpu-dup", "label": "same model on GPU", "provider": "parakeet-ctc-0.6b-vi", "device": "cuda"},
    ]}
    rid, msgs = run_ws(client, start, pcm, realtime=True)
    ready = next(m for m in msgs if m["type"] == "ready")
    st = {t["id"]: t for t in ready["targets"]}
    assert st["endpoint"]["status"] == "running" and st["fixed"]["status"] == "running"
    assert st["cloud"]["status"] == "ineligible", "cloud never runs without consent/credentials"
    assert st["gpu-dup"]["status"] == "ineligible", "one model instance cannot be on CPU and GPU at once"
    stopped = msgs[-1]
    assert stopped["duration_s"] == pytest.approx(len(audio) / 16000, abs=0.01), "single capture, no audio lost"
    finals = {k: [m for m in msgs if m["type"] == "final" and m.get("target") == k] for k in ("endpoint", "fixed")}
    assert finals["endpoint"] and finals["fixed"], "both targets produced text from the same audio"
    # speech-driven: endpoint cuts happen at pauses, not on a 4 s grid
    assert any(f["cut_reason"] == "pause" for f in finals["endpoint"])
    assert all(f["cut_reason"] in ("forced", "end") for f in finals["fixed"])
    from app.benchmark.accuracy import evaluate
    ref = " ".join(i["text"] for i in items)
    for k in ("endpoint", "fixed"):
        summ = stopped["targets"][k]
        assert summ["status"] == "completed"
        assert evaluate(ref, summ["transcript"])["wer"] < 0.35
        assert "\n" not in summ["formatted"] or summ["formatted"].count("\n\n") < len(finals[k])
    # per-target files persisted
    rec = client.get(f"/api/recordings/{rid}").json()
    assert rec["status"] == "completed" and len(rec["targets"]) == 4

    # save as benchmark (no re-inference), then score with a reference typed afterwards
    r = client.post("/api/benchmarks/from-live", json={"recording_id": rid, "name": "live-pytest"}).json()
    bid = r["benchmark_id"]
    res = client.get(f"/api/benchmarks/{bid}").json()["results"]
    assert res["execution"] == "live" and res["contention_warning"]
    by = {s["target"]["id"]: s for s in res["targets"]}
    assert by["cloud"]["status"] == "ineligible" and by["endpoint"]["status"] == "completed"
    assert by["endpoint"]["accuracy"]["available"] is False, "no reference yet -> no WER"
    res2 = client.post(f"/api/benchmarks/{bid}/reference", json={"reference_text": ref}).json()
    by2 = {s["target"]["id"]: s for s in res2["targets"]}
    assert by2["endpoint"]["accuracy"]["normalized"]["wer"] < 0.35
    a = client.get(f"/api/benchmarks/{bid}/analysis", params={"key": by2["fixed"]["key"]}).json()
    assert a["analysis"]["available"] and a["reference"] == ref
    # rerun of a live run = replay of the saved audio (a microphone cannot be re-recorded); original kept
    rr = client.post(f"/api/benchmarks/{bid}/rerun", json={"confirm_cloud": False})
    assert rr.status_code == 412, "the run contains a cloud target -> consent required again"


@requires_parakeet
def test_live_cloud_target_alone_requires_consent(client):
    _, msgs = run_ws(client, {"type": "start", "sample_rate": 16000, "provider": "gemini"}, b"")
    err = next(m for m in msgs if m["type"] == "error")
    assert err["code"] in ("cloud_confirmation_required", "no_runnable_target")


@requires_parakeet
@requires_vivos
def test_replay_benchmark_runs_the_live_pipeline_in_real_time(client):
    items = vivos_items(1)
    r = client.post("/api/benchmarks", json={
        "name": "replay-pytest", "source": {"type": "dataset", "name": "vivos-test", "limit": 1},
        "execution": "replay", "replay_speed": 2.0, "repeats": 1, "warmup_runs": 0,
        "targets": [{"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "label": "endpoint",
                     "live": {"strategy": "endpoint", "partials": True}}]}).json()
    t0 = time.time()
    job = wait_job(client, r["job"]["id"])
    assert job["status"] == "completed", job
    res = client.get(f"/api/benchmarks/{r['benchmark_id']}").json()["results"]
    tgt = res["targets"][0]
    assert res["execution"] == "replay" and tgt["status"] == "completed"
    assert time.time() - t0 >= items[0]["duration"] / 2.0 * 0.9, "audio fed at (2x) real-time pace"
    assert tgt["live_metrics"]["time_to_first_text_s"]["count"] == 1
    assert tgt["accuracy"]["normalized"]["wer"] < 0.4


@requires_parakeet
@requires_vivos
def test_file_benchmark_pipeline_targets_and_reproducibility(client, monkeypatch):
    from app.core.config import get_settings
    from app.services import connections
    # This test asserts the "provider not configured" path: isolate it from any real key on the machine.
    monkeypatch.setattr(get_settings(), "gemini_api_key", None)
    monkeypatch.setattr(connections, "get_active_credentials", lambda *_a, **_k: None)
    r = client.post("/api/benchmarks", json={
        "source": {"type": "dataset", "name": "vivos-test", "limit": 3}, "repeats": 1, "warmup_runs": 0,
        "targets": [
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "silence"}},
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "fixed", "chunk_seconds": 2},
             "postprocessing": {"merge": "concat", "repair_boundaries": True}},
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "silence"},
             "preprocessing": {"normalize": "peak"}},
            {"provider": "gemini"}]}).json()
    # gemini is not configured -> the whole request is rejected up front (no partial cloud call)
    assert r.get("error", {}).get("code") == "provider_not_configured"
    r = client.post("/api/benchmarks", json={
        "source": {"type": "dataset", "name": "vivos-test", "limit": 3}, "repeats": 1, "warmup_runs": 0,
        "targets": [
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "silence"}},
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "fixed", "chunk_seconds": 2},
             "postprocessing": {"merge": "concat", "repair_boundaries": True}},
            {"provider": "parakeet-ctc-0.6b-vi", "device": "cpu", "chunking": {"strategy": "silence"},
             "preprocessing": {"normalize": "peak"}}]}).json()
    job = wait_job(client, r["job"]["id"])
    assert job["status"] == "completed", job
    res = client.get(f"/api/benchmarks/{r['benchmark_id']}").json()["results"]
    assert len({t["key"] for t in res["targets"]}) == 3
    for t in res["targets"]:
        assert t["status"] == "completed" and t["accuracy"]["normalized"]["wer"] < 0.5
        assert t["accuracy"]["punctuation_aligned"]["available"], "VIVOS text_pnc is used for punctuation"
    rep = res["reproducibility"]["items"]
    assert len(rep) == 3 and all(i["reference_status"] == "verified" for i in rep)
    md = client.get(f"/api/benchmarks/{r['benchmark_id']}/report?format=md").text
    assert "Reproducibility" in md and "Limitations" in md
    tr = client.get(f"/api/benchmarks/{r['benchmark_id']}/transcripts").json()
    first = next(iter(tr["targets"].values()))[0]
    assert first["raw_text"] is not None


@requires_vivos
def test_dataset_api_from_upload_with_reference_versions(client):
    it = vivos_items(1)[0]
    with open(it["audio_filepath"], "rb") as f:
        up = client.post("/api/uploads", files={"file": ("vivos.wav", f, "audio/wav")}).json()
    assert client.post("/api/datasets", json={"name": "api-ds", "title": "API", "consent": "public corpus"}).status_code == 200
    item = client.post("/api/datasets/api-ds/items", json={"upload_id": up["id"], "item_id": "x1",
                                                           "reference_text": it["text"], "accent": "south"}).json()
    assert item["reference_status"] == "unverified" and item["accent"] == "south"
    doc = client.post("/api/datasets/api-ds/items/x1/references/status", json={"version": 1, "status": "verified"}).json()
    assert doc["versions"][0]["status"] == "verified"
    assert client.get("/api/datasets/api-ds/items/x1/audio").status_code == 200
    r = client.delete("/api/datasets/api-ds/items/x1")
    assert r.status_code == 412, "deletion needs explicit confirmation"
    lst = {d["name"]: d for d in client.get("/api/datasets").json()}
    assert lst["api-ds"]["verified_references"] == 1
    assert client.get("/api/benchmarks/legacy-status").json()["status"] in ("BLOCKED", "AVAILABLE_FOR_AUDIT")
