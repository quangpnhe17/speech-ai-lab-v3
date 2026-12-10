"""POST /api/v3/experiments/from-recording: live-recording transcripts are persisted honestly as a 'live'
ExperimentSession (no re-recognition, no model loading). A fake recording directory is built on disk in the
isolated DATA_DIR from conftest."""
from __future__ import annotations

import json
import uuid
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from app.db.database import ensure_db_initialized, get_conn, reset_init_cache
from app.main import app
from app.services import experiments
from app.storage import store

PARAKEET = "parakeet-ctc-0.6b-vi"


@pytest.fixture(autouse=True)
def _reset_v3_db():
    reset_init_cache()
    ensure_db_initialized()
    yield
    reset_init_cache()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _summary(target: str, *, mode: str = "chunked", status: str = "completed", transcript: str = "",
             formatted: str | None = None, reason: str | None = None) -> dict:
    return {
        "target": target, "label": target, "provider": PARAKEET, "status": status, "reason": reason, "mode": mode,
        "device": "cpu", "live": {"strategy": "endpoint"}, "chunks": 2, "failed_chunks": 0,
        "transcript": transcript, "formatted": formatted if formatted is not None else transcript,
        "latency": {"count": 2, "mean_s": 0.42}, "queue_wait": {"count": 2}, "rtf": 0.21,
        "inferred_audio_s": 2.0, "inference_s": 0.42, "processed_audio_s": 2.0,
        "errors": [], "cold_start_s": 0.0, "time_to_first_final_s": 1.25, "realtime": "ok",
    }


def _make_recording(targets: dict[str, dict], finals: dict[str, list[dict]] | None = None) -> str:
    rid = str(uuid.uuid4())
    rdir = store.entity_dir("recordings", rid, create=True)
    sr = 16000
    t = np.arange(sr * 2) / sr
    sf.write(str(rdir / "original.wav"), (0.1 * np.sin(2 * np.pi * 220 * t)).astype(np.float32), sr, subtype="PCM_16")
    for tid, summ in targets.items():
        td = rdir / "targets" / tid
        td.mkdir(parents=True, exist_ok=True)
        (td / "summary.json").write_text(json.dumps(summ, ensure_ascii=False), encoding="utf-8")
        segs = (finals or {}).get(tid, [])
        (td / "finals.json").write_text(json.dumps({
            "target": {"id": tid, "mode": summ["mode"], "preprocessing": {"normalize": "rms"},
                       "postprocessing": {"paragraphs": False}},
            "segments": segs}, ensure_ascii=False), encoding="utf-8")
    return rid


def _register(client: TestClient, rid: str) -> dict:
    r = client.post("/api/v3/audio/from-recording", json={"recording_id": rid})
    assert r.status_code == 200, r.text
    return r.json()


def test_live_runs_persisted_with_streaming_kind_and_failures(client: TestClient):
    rid = _make_recording(
        {
            "t0": _summary("t0", transcript="xin chào việt nam", formatted="Xin chào Việt Nam."),
            "t1": _summary("t1", mode="native_streaming", transcript="xin chào"),
            "t2": _summary("t2", status="failed", reason="Không tải được mô hình"),
        },
        finals={"t0": [
            {"index": 0, "start": 0.0, "end": 1.0, "text": "xin chào", "raw_text": "xin chào",
             "display_text": "Xin chào", "words": [{"word": "xin", "start": 0.1, "end": 0.3}]},
            {"index": 1, "start": 1.0, "end": 1.4, "text": "", "raw_text": "", "display_text": "", "silence": True},
            {"index": 2, "start": 1.4, "end": 2.0, "text": "việt nam", "raw_text": "việt nam",
             "display_text": "Việt Nam."},
        ]},
    )
    sample = _register(client, rid)
    r = client.post("/api/v3/experiments/from-recording", json={
        "recording_id": rid, "audio_sample_id": sample["id"],
        "solutions": [
            {"target_id": "t0", "model_id": PARAKEET, "technique_ids": ["audio_normalize", "transcript_postprocess"]},
            {"target_id": "t1", "model_id": PARAKEET, "technique_ids": []},
            {"target_id": "t2", "model_id": PARAKEET, "technique_ids": []},
        ],
    })
    assert r.status_code == 200, r.text
    sess = r.json()
    assert sess["mode"] == "live"
    assert sess["status"] == "partial"
    assert sess["eval_status"] == "not_evaluated"
    runs = sess["runs"]
    assert len(runs) == 3
    by_kind = {x["streaming_kind"]: x for x in runs if x["status"] == "success"}
    chunked, native = by_kind["chunked_streaming"], by_kind["native_streaming"]
    failed = next(x for x in runs if x["status"] == "failed")

    assert all(x["mode"] == "live" for x in runs)
    assert chunked["raw_text"] == "xin chào việt nam"
    assert chunked["processed_text"] == "Xin chào Việt Nam."  # E applied live -> formatted transcript
    assert chunked["ttft_ms"] == 1250.0
    assert chunked["finalization_ms"] == 420.0
    assert chunked["processing_s"] == pytest.approx(0.42)
    assert chunked["rtf"] == pytest.approx(0.21)
    assert [s["text"] for s in chunked["segments"]] == ["Xin chào", "Việt Nam."]  # silence skipped
    assert chunked["words"][0]["word"] == "xin"
    assert chunked["execution_env"]["source"] == "live_recording"
    assert chunked["execution_env"]["streaming_kind"] == "chunked_streaming"
    assert chunked["execution_env"]["runtime"] == "local"
    assert chunked["pipeline"]["mode"] == "streaming"
    assert [s["id"] for s in chunked["pipeline"]["steps"]] == ["audio_normalize", "transcript_postprocess"]
    assert chunked["solution_label"].endswith("B+E")

    assert native["processed_text"] == "xin chào"
    assert native["execution_env"]["streaming_kind"] == "native_streaming"
    assert failed["error_code"] == "live_target_failed"
    assert "Không tải được mô hình" in failed["error_message"]

    # history is never overwritten: a second persist creates a new session
    r2 = client.post("/api/v3/experiments/from-recording", json={
        "recording_id": rid, "audio_sample_id": sample["id"],
        "solutions": [{"target_id": "t1", "model_id": PARAKEET}],
    })
    assert r2.status_code == 200 and r2.json()["id"] != sess["id"]


def test_live_runs_auto_evaluated_with_verified_reference(client: TestClient):
    rid = _make_recording({"t0": _summary("t0", transcript="xin chào việt nam"),
                           "t1": _summary("t1", transcript="")})
    sample = _register(client, rid)
    experiments.save_reference_and_evaluate(sample["id"], text="xin chào việt nam", status="verified")
    r = client.post("/api/v3/experiments/from-recording", json={
        "recording_id": rid, "audio_sample_id": sample["id"],
        "solutions": [{"target_id": "t0", "model_id": PARAKEET}, {"target_id": "t1", "model_id": PARAKEET}],
    })
    assert r.status_code == 200, r.text
    sess = r.json()
    assert sess["eval_status"] == "evaluated"
    ok = next(x for x in sess["runs"] if x["status"] == "success")
    empty = next(x for x in sess["runs"] if x["status"] == "failed")
    assert ok["evaluation"]["wer"] == 0
    assert empty["error_code"] == "empty_transcript"
    assert empty["evaluation"] is None
    with get_conn() as conn:
        assert conn.execute("SELECT evaluated FROM audio_samples WHERE id = ?", (sample["id"],)).fetchone()[0] == 1


def test_batch_solution_joins_live_session(client: TestClient, monkeypatch):
    """A solution using a non-live technique (e.g. A) runs as Batch afterwards in the same session."""
    rid = _make_recording({"t0": _summary("t0", transcript="xin chào")})
    sample = _register(client, rid)
    sess = client.post("/api/v3/experiments/from-recording", json={
        "recording_id": rid, "audio_sample_id": sample["id"],
        "solutions": [{"target_id": "t0", "model_id": PARAKEET}],
    }).json()

    class FakeRes:
        text = "xin chào bạn"
        segments: list = []
        words: list = []

        def to_dict(self):
            return {"text": self.text, "segments": [], "words": []}

    class FakeAdapter:
        def is_configured(self):
            return True, ""

        def transcribe(self, audio, sr, opts):
            return FakeRes()

    monkeypatch.setattr(experiments, "stt_providers", lambda: {PARAKEET: FakeAdapter()})
    r = client.post("/api/v3/experiments/run", json={
        "mode": "upload", "audio_sample_id": sample["id"], "session_id": sess["id"],
        "solutions": [{"model_id": PARAKEET, "technique_ids": ["denoise_spectral"]}],
    })
    assert r.status_code == 200, r.text
    kinds = sorted(x["streaming_kind"] for x in r.json()["runs"])
    assert kinds == ["batch", "chunked_streaming"]


def test_validation_errors(client: TestClient):
    rid = _make_recording({"t0": _summary("t0", mode="native_streaming", transcript="xin chào")})
    sample = _register(client, rid)
    base = {"recording_id": rid, "audio_sample_id": sample["id"]}
    # unknown recording -> 404
    r = client.post("/api/v3/experiments/from-recording", json={
        **base, "recording_id": str(uuid.uuid4()), "solutions": [{"target_id": "t0", "model_id": PARAKEET}]})
    assert r.status_code == 404
    # unknown audio sample -> 404
    r = client.post("/api/v3/experiments/from-recording", json={
        **base, "audio_sample_id": "nope", "solutions": [{"target_id": "t0", "model_id": PARAKEET}]})
    assert r.status_code == 404
    # empty solutions / missing target id / duplicate target / unknown model -> 400
    for sols in ([], [{"model_id": PARAKEET}], [{"target_id": "t0", "model_id": PARAKEET}] * 2,
                 [{"target_id": "t0", "model_id": "no-such-model"}]):
        r = client.post("/api/v3/experiments/from-recording", json={**base, "solutions": sols})
        assert r.status_code == 400, (sols, r.text)
    # a technique not applied live (A, or B on a native streaming target) must be rejected, not mislabelled
    for techs in (["denoise_spectral"], ["audio_normalize"]):
        r = client.post("/api/v3/experiments/from-recording", json={
            **base, "solutions": [{"target_id": "t0", "model_id": PARAKEET, "technique_ids": techs}]})
        assert r.status_code == 400, r.text
    # invalid recording id format -> 400
    r = client.post("/api/v3/experiments/from-recording", json={
        **base, "recording_id": "../etc", "solutions": [{"target_id": "t0", "model_id": PARAKEET}]})
    assert r.status_code == 400
