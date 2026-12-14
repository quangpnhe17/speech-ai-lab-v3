"""Speaker separation of an experiment session (local Sortformer path, with the diarization itself stubbed:
the audio -> turns step needs NeMo + a model download, while everything this test covers - alignment onto the run's
words/segments, persistence, the session payload, per-run failure isolation - is plain code)."""
from __future__ import annotations

import json
import uuid

import numpy as np
import pytest
import soundfile as sf

from app.db.database import get_conn, utcnow_iso
from app.services import experiments, speaker_split

TURNS = {"turns": [{"start": 0.0, "end": 2.0, "speaker": "speaker_0"},
                   {"start": 2.0, "end": 5.0, "speaker": "speaker_1"}],
         "engine": "sortformer", "device": "cpu", "processing_s": 0.1}


def _sample(tmp_path):
    p = tmp_path / f"{uuid.uuid4().hex}.wav"
    sf.write(str(p), np.zeros(16000 * 5, dtype=np.float32), 16000)
    return experiments.register_audio_sample(source_type="upload", source_ref_id=uuid.uuid4().hex, filename=p.name,
                                             original_path=str(p), normalized_path=str(p), duration_s=5.0)["id"]


def _session(sample_id):
    sid = uuid.uuid4().hex
    now = utcnow_iso()
    with get_conn() as conn:
        conn.execute("INSERT INTO experiment_sessions (id, code, mode, audio_sample_id, status, created_at, updated_at) "
                     "VALUES (?, ?, 'upload', ?, 'completed', ?, ?)", (sid, f"EXP-T{sid[:6]}", sample_id, now, now))
    return sid


def _run(sid, sample_id, model_cfg, words=None, segments=None, status="success"):
    rid = uuid.uuid4().hex
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO recognition_runs (id, session_id, audio_sample_id, model_config_id, provider_id, solution_key, "
            "solution_label, status, raw_text, processed_text, words_json, segments_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'x', 'x', ?, ?, ?)",
            (rid, sid, sample_id, model_cfg, "parakeet", rid, f"label-{model_cfg}", status,
             json.dumps(words or []), json.dumps(segments or []), utcnow_iso()))
    return rid


@pytest.fixture
def stub_turns(monkeypatch):
    calls = []
    monkeypatch.setattr(speaker_split, "sample_turns", lambda sample_id, **kw: calls.append(sample_id) or TURNS)
    return calls


def test_word_level_alignment_is_stored_and_returned_with_the_session(tmp_path, stub_turns):
    sample = _sample(tmp_path)
    sid = _session(sample)
    words = [{"word": "xin", "start": 0.2, "end": 0.6}, {"word": "chào", "start": 0.7, "end": 1.2},
             {"word": "vâng", "start": 2.4, "end": 2.9}, {"word": "ạ", "start": 3.0, "end": 3.2}]
    rid = _run(sid, sample, "parakeet-ctc-0.6b-vi-onnx", words=words)
    out = speaker_split.split_session(sid)
    assert out["report"][0]["ok"] and out["report"][0]["method"] == "sortformer"
    sp = next(r for r in out["session"]["runs"] if r["id"] == rid)["speakers"]
    assert sp["granularity"] == "word" and sp["speakers"] == ["SPEAKER_1", "SPEAKER_2"]
    assert [(u["speaker"], u["text"]) for u in sp["utterances"]] == [("SPEAKER_1", "xin chào"), ("SPEAKER_2", "vâng ạ")]


def test_segment_only_engines_are_flagged_and_one_diarization_serves_every_model(tmp_path, stub_turns):
    sample = _sample(tmp_path)
    sid = _session(sample)
    a = _run(sid, sample, "m-a", segments=[{"start": 0.0, "end": 1.9, "text": "một"}, {"start": 2.1, "end": 4.0, "text": "hai"}])
    b = _run(sid, sample, "m-b", words=[{"word": "ba", "start": 0.1, "end": 0.5}])
    out = speaker_split.split_session(sid)
    by = {r["id"]: r["speakers"] for r in out["session"]["runs"]}
    assert by[a]["granularity"] == "segment" and "đoạn" in by[a]["note"]
    assert by[b]["granularity"] == "word"
    assert stub_turns == [sample], "the audio is diarized once per sample, not once per model"


def test_failed_runs_are_skipped_and_one_bad_run_does_not_stop_the_others(tmp_path, stub_turns):
    sample = _sample(tmp_path)
    sid = _session(sample)
    _run(sid, sample, "m-failed", status="failed")
    nots = _run(sid, sample, "m-no-timestamps")  # no words and no segments
    ok = _run(sid, sample, "m-ok", words=[{"word": "a", "start": 0.1, "end": 0.4}])
    out = speaker_split.split_session(sid)
    assert {x["run_id"] for x in out["report"]} == {nots, ok}
    by = {r["id"]: r["speakers"] for r in out["session"]["runs"]}
    assert by[nots]["utterances"] == [] and "mốc thời gian" in by[nots]["note"]
    assert by[ok]["utterances"]


def test_rerun_replaces_the_previous_result(tmp_path, stub_turns):
    sample = _sample(tmp_path)
    sid = _session(sample)
    rid = _run(sid, sample, "m", words=[{"word": "a", "start": 0.1, "end": 0.4}])
    speaker_split.split_session(sid)
    speaker_split.split_session(sid, only_run_id=rid)
    with get_conn() as conn:
        assert conn.execute("SELECT COUNT(*) FROM run_speakers WHERE run_id = ?", (rid,)).fetchone()[0] == 1


def test_unknown_session_is_a_404_style_error():
    from app.core.errors import NotFoundError
    with pytest.raises(NotFoundError):
        speaker_split.split_session("does-not-exist")


def test_dedicated_speech_models_fall_back_to_local_instead_of_failing(tmp_path, stub_turns, monkeypatch):
    assert speaker_split.gemini_can_split("gemini-3.5-flash-lite") and speaker_split.gemini_can_split("gemini-3.8-flash")
    assert not speaker_split.gemini_can_split("gemini-3.5-transcribe") and not speaker_split.gemini_can_split("gemini-transcribe-1")
    monkeypatch.setattr(speaker_split, "_gemini_split", lambda *a: (_ for _ in ()).throw(AssertionError("no cloud call")))
    sample = _sample(tmp_path)
    sid = _session(sample)
    rid = _run(sid, sample, "gemini-3.5-transcribe", words=[{"word": "a", "start": 0.1, "end": 0.4}])
    with get_conn() as conn:  # make the run look like a Gemini speech model run
        conn.execute("INSERT OR IGNORE INTO model_configs (id, provider, adapter_id, model_id, version, display_name, "
                     "runtime_type, modes_json, languages_json, timeout_s, max_concurrency, compatible_techniques_json, "
                     "status, created_at, updated_at) VALUES ('gemini-3.5-transcribe','google_ai','gemini','gemini-3.5-transcribe',"
                     "'v','x','cloud','[]','[]',1,1,'[]','ready','t','t')")
    out = speaker_split.split_session(sid, confirm_cloud=True)
    sp = next(r for r in out["session"]["runs"] if r["id"] == rid)["speakers"]
    assert sp["method"] == "sortformer" and "không tự tách" in sp["note"]
