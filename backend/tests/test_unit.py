"""Unit tests: audio preprocessing, chunking, merging, metrics, cost, storage, jobs, errors."""
from __future__ import annotations

import time

import numpy as np
import pytest
import soundfile as sf

from app.audio import chunking
from app.audio.ffmpeg import decode_to_wav, probe
from app.audio.io import pcm16_file_to_wav, read_pcm16_range, read_segment, wav_duration
from app.benchmark import accuracy
from app.core.errors import AppError
from app.providers.diarization.align import assign_speaker, build_utterances, diarization_error_rate
from app.providers.stt.aws_transcribe import parse_transcribe_json
from app.services import cost
from app.services.transcription import ChunkingConfig, RunMetrics, latency_stats
from app.storage import store


# ------------------------------------------------------------------ audio preprocessing / resampling
def test_probe_and_decode_resamples_to_16k_mono(tone_wav, tmp_path):
    info = probe(tone_wav)
    assert info.sample_rate == 44100 and info.channels == 2
    assert info.duration_s == pytest.approx(3.0, abs=0.02)
    out = tmp_path / "n.wav"
    decode_to_wav(tone_wav, out)
    i2 = sf.info(str(out))
    assert i2.samplerate == 16000 and i2.channels == 1
    assert i2.duration == pytest.approx(3.0, abs=0.02)
    # real resampling: the 440 Hz tone must survive at the right frequency
    x, sr = sf.read(str(out), dtype="float32")
    spec = np.abs(np.fft.rfft(x))
    peak_hz = np.argmax(spec) * sr / len(x)
    assert peak_hz == pytest.approx(440, abs=3)
    assert tone_wav.exists(), "original must be kept"


def test_resampling_removes_content_above_new_nyquist(tmp_path):
    sr = 48000
    t = np.arange(sr * 2) / sr
    x = (0.4 * np.sin(2 * np.pi * 11000 * t)).astype(np.float32)  # above 8 kHz Nyquist of 16 kHz
    src = tmp_path / "hf.wav"
    sf.write(str(src), x, sr)
    out = tmp_path / "hf16.wav"
    decode_to_wav(src, out)
    y, _ = sf.read(str(out), dtype="float32")
    assert np.sqrt(np.mean(y ** 2)) < 0.02, "11 kHz must be filtered out, not aliased to 5 kHz"


def test_invalid_audio_rejected(tmp_path):
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(b"definitely not audio")
    with pytest.raises(AppError) as e:
        probe(bad)
    assert e.value.code == "invalid_audio"


def test_read_segment_and_pcm_helpers(tmp_path):
    sr = 16000
    x = (np.arange(sr * 2) % 100 / 100 - 0.5).astype(np.float32)
    p = tmp_path / "a.wav"
    sf.write(str(p), x, sr, subtype="PCM_16")
    seg, s2 = read_segment(p, 0.5, 1.0)
    assert s2 == sr and len(seg) == sr // 2
    pcm = tmp_path / "a.pcm"
    pcm.write_bytes((x * 32767).astype("<i2").tobytes())
    y = read_pcm16_range(pcm, sr, 100, 200)
    assert len(y) == 100 and np.allclose(y, x[100:200], atol=1e-3)
    w = tmp_path / "b.wav"
    pcm16_file_to_wav(pcm, w, sr)
    assert wav_duration(w) == pytest.approx(2.0)


# ------------------------------------------------------------------ chunking / timestamps / merging
def test_plan_fixed_and_overlap_ownership():
    c = chunking.plan_fixed(25.0, 10.0)
    assert [(x.start_s, x.end_s) for x in c] == [(0, 10), (10, 20), (20, 25)]
    o = chunking.plan_fixed(25.0, 10.0, 2.0)
    assert [(x.start_s, x.end_s) for x in o] == [(0, 10), (8, 18), (16, 25)]
    # ownership regions tile the timeline without gaps/overlaps
    assert o[0].own_end_s == o[1].own_start_s == 9.0
    assert o[1].own_end_s == o[2].own_start_s == 17.0
    with pytest.raises(ValueError):
        chunking.plan_fixed(10, 5, 5)


def test_vad_plan_cuts_in_silence():
    sr = 16000
    speech = lambda s: (0.3 * np.random.default_rng(0).standard_normal(int(s * sr))).astype(np.float32)  # noqa: E731
    x = np.concatenate([speech(8.5), np.zeros(int(0.5 * sr), np.float32), speech(6)])
    plan = chunking.plan_vad(x, sr, target_s=10.0, search_window_s=3.0)
    assert 8.4 <= plan[0].end_s <= 9.1, plan[0]
    assert plan[-1].end_s == pytest.approx(len(x) / sr, abs=1e-3)


def test_silence_detection():
    sr = 16000
    assert chunking.is_silence(np.zeros(sr, np.float32), sr)
    assert not chunking.is_silence((0.2 * np.random.default_rng(1).standard_normal(sr)).astype(np.float32), sr)


def test_merge_offsets_and_dedupes_overlap_words():
    c = chunking.plan_fixed(18.0, 10.0, 2.0)  # (0,10) own<9 , (8,18) own>=9
    r0 = {"text": "a b c", "words": [{"word": "a", "start": 1, "end": 2}, {"word": "b", "start": 7, "end": 8},
                                     {"word": "c", "start": 8.6, "end": 9.2}]}
    # second chunk sees "c" again at 0.6-1.2 s (= 8.6-9.2 absolute) and then "d"
    r1 = {"text": "c d", "words": [{"word": "c", "start": 0.6, "end": 1.2}, {"word": "d", "start": 3, "end": 4}]}
    text, words, _ = chunking.merge_chunk_words([(c[0], r0), (c[1], r1)])
    assert text == "a b c d"
    assert words[-1] == {"word": "d", "start": 11.0, "end": 12.0}


def test_text_overlap_dedupe_without_timestamps():
    assert chunking.dedupe_text_overlap("xin chào các bạn", "các bạn hôm nay") == "hôm nay"
    assert chunking.dedupe_text_overlap("một hai", "ba bốn") == "ba bốn"


# ------------------------------------------------------------------ accuracy
def test_wer_cer_vietnamese_normalization():
    ref = "Xin chào các bạn."
    hyp = "xin chao các bạn"  # missing diacritic on "chào" is a real error
    ev = accuracy.evaluate(ref, hyp, "normalized")
    assert ev["wer"] == pytest.approx(0.25)
    assert ev["substitutions"] == 1 and ev["insertions"] == 0 and ev["deletions"] == 0
    assert accuracy.evaluate(ref, "xin chào các bạn", "normalized")["wer"] == 0.0
    # strict mode counts case and punctuation
    assert accuracy.evaluate(ref, "xin chào các bạn", "strict")["wer"] > 0


def test_nfc_makes_decomposed_text_equal():
    import unicodedata
    decomposed = unicodedata.normalize("NFD", "tiếng Việt")
    assert accuracy.evaluate("tiếng Việt", decomposed)["wer"] == 0.0


def test_no_reference_gives_na():
    ev = accuracy.full_evaluation(None, "bất kỳ")
    assert ev["available"] is False and "reference" in ev["reason"].lower()


def test_completeness_and_punctuation():
    ev = accuracy.evaluate("một hai ba bốn", "một hai")
    assert ev["deletions"] == 2 and ev["completeness"] == 0.5
    p = accuracy.punctuation_metrics("Chào. Bạn khỏe không?", "Chào. Bạn khỏe không")
    assert p["available"] and p["recall"] == 0.5
    assert accuracy.punctuation_metrics("không dấu câu", "x")["available"] is False


# ------------------------------------------------------------------ RTF / percentiles
def test_rtf_and_percentiles_need_samples():
    m = RunMetrics(audio_duration_s=10.0, processing_s=2.5)
    assert m.rtf == 0.25
    assert latency_stats([1.0])["p50_s"] is None
    s = latency_stats([float(i) for i in range(1, 21)])
    assert s["count"] == 20 and s["p50_s"] == pytest.approx(10.5) and s["p95_s"] is not None and s["p99_s"] is None


# ------------------------------------------------------------------ cost
def test_cost_transcribe_and_gemini_and_selfhost():
    c = cost.estimate_request_cost("aws-transcribe-batch", {"billed_seconds": 60}, region="ap-southeast-1")
    assert c["usd"] == pytest.approx(0.006)
    g = cost.estimate_request_cost("gemini", {"input_tokens": 1000, "input_audio_tokens": 960, "output_tokens": 100},
                                   model="gemini-3.5-flash-lite")
    assert g["usd"] == pytest.approx(960 / 1e6 * 0.30 + 40 / 1e6 * 0.30 + 100 / 1e6 * 2.50)
    assert cost.estimate_request_cost("gemini", {"input_tokens": 1}, model="unknown-model")["usd"] is None
    assert cost.estimate_request_cost("parakeet-ctc-0.6b-vi", {})["api_fee"] is False


def test_monthly_scenario_never_claims_self_host_free():
    r = cost.monthly_scenario(audio_hours_per_month=100, concurrent_recordings=4, server_cost_per_month=None,
                              ops_cost_per_month=None, region="ap-southeast-1", measured_rtf={"cpu": 0.135})
    sh = next(x for x in r["rows"] if x["type"] == "self-hosted")
    assert sh["infra_usd_per_month"] is None and sh["total_usd_per_month"] is None
    assert sh["meets_concurrency"]["cpu"] is True  # 1/0.135 = 7 streams >= 4
    tb = next(x for x in r["rows"] if x["provider"] == "aws-transcribe-batch")
    assert tb["api_usd_per_month"] == pytest.approx(36.0)
    r2 = cost.monthly_scenario(audio_hours_per_month=100, concurrent_recordings=1, server_cost_per_month=200,
                               ops_cost_per_month=100, region="ap-southeast-1")
    assert next(x for x in r2["rows"] if x["type"] == "self-hosted")["total_usd_per_month"] == 300


# ------------------------------------------------------------------ providers config / parsing
def test_cloud_providers_unconfigured_without_credentials(monkeypatch):
    from app.core.config import get_settings
    from app.providers.stt.gemini import GeminiProvider
    from app.services import connections
    monkeypatch.setattr(get_settings(), "gemini_api_key", None)
    # V3 resolves keys from encrypted web-managed connections first; isolate from other tests' DB rows.
    monkeypatch.setattr(connections, "get_active_credentials", lambda *_a, **_k: None)
    ok, reason = GeminiProvider().is_configured()
    assert not ok and "GEMINI_API_KEY" in reason


def test_parse_transcribe_output_with_speakers():
    data = {"results": {"transcripts": [{"transcript": "xin chào. tạm biệt"}], "items": [
        {"type": "pronunciation", "start_time": "0.1", "end_time": "0.4", "alternatives": [{"content": "xin", "confidence": "0.9"}], "speaker_label": "spk_0"},
        {"type": "pronunciation", "start_time": "0.4", "end_time": "0.8", "alternatives": [{"content": "chào", "confidence": "0.9"}], "speaker_label": "spk_0"},
        {"type": "punctuation", "alternatives": [{"content": "."}]},
        {"type": "pronunciation", "start_time": "2.0", "end_time": "2.5", "alternatives": [{"content": "tạm", "confidence": "0.8"}], "speaker_label": "spk_1"},
        {"type": "pronunciation", "start_time": "2.5", "end_time": "2.9", "alternatives": [{"content": "biệt", "confidence": "0.8"}], "speaker_label": "spk_1"}]}}
    text, words, segs = parse_transcribe_json(data)
    assert words[1]["word"] == "chào." and len(segs) == 2 and segs[1]["speaker"] == "spk_1"


# ------------------------------------------------------------------ diarization alignment
def test_alignment_assigns_words_by_overlap():
    turns = [{"start": 0, "end": 3, "speaker": "s0"}, {"start": 3, "end": 6, "speaker": "s1"}]
    words = [{"word": "a", "start": 0.5, "end": 1}, {"word": "b", "start": 2.8, "end": 3.1},
             {"word": "c", "start": 3.5, "end": 4}]
    assert assign_speaker(2.8, 3.1, turns) == "s0"
    out = build_utterances(turns, words, [])
    assert [u["speaker"] for u in out["utterances"]] == ["SPEAKER_1", "SPEAKER_2"]
    assert out["utterances"][0]["text"] == "a b"


def test_der_perfect_and_swapped_labels():
    ref = [{"start": 0, "end": 5, "speaker": "A"}, {"start": 5, "end": 10, "speaker": "B"}]
    hyp = [{"start": 0, "end": 5, "speaker": "x"}, {"start": 5, "end": 10, "speaker": "y"}]
    r = diarization_error_rate(ref, hyp, collar=0)
    assert r is not None and r["der"] == 0.0  # label names do not matter (optimal mapping)


# ------------------------------------------------------------------ storage
def test_storage_ids_and_path_traversal():
    with pytest.raises(AppError):
        store.validate_id("../../etc/passwd")
    with pytest.raises(AppError):
        store.entity_dir("recordings", "..")
    assert store.safe_filename("../../evil\\name?.mp3") == "name_.mp3"
    i = store.new_id()
    d = store.entity_dir("uploads", i, create=True)
    store.write_json(d / "metadata.json", {"id": i, "created_at": store.now_iso()})
    assert any(m["id"] == i for m in store.list_entities("uploads"))
    store.delete_entity("uploads", i)
    assert not d.exists()


# ------------------------------------------------------------------ jobs
def test_job_lifecycle_progress_and_cancel():
    from app.jobs.manager import manager

    def slow(job):
        for i in range(50):
            job.cancel.raise_if_cancelled()
            job.report(i + 1, 50, "step")
            time.sleep(0.02)
        return {"ok": True}

    j = manager.submit("test", slow, pool="cloud")
    time.sleep(0.15)
    assert manager.get(j.id)["status"] == "running"
    manager.cancel(j.id)
    for _ in range(100):
        if manager.get(j.id)["status"] in ("cancelled", "completed"):
            break
        time.sleep(0.02)
    assert manager.get(j.id)["status"] == "cancelled"
    done = manager.submit("test", lambda job: {"v": 1}, pool="cloud")
    for _ in range(100):
        if manager.get(done.id)["status"] == "completed":
            break
        time.sleep(0.02)
    assert manager.get(done.id)["result_ref"] == {"v": 1}
    failing = manager.submit("test", lambda job: 1 / 0, pool="cloud")
    for _ in range(100):
        if manager.get(failing.id)["status"] == "failed":
            break
        time.sleep(0.02)
    assert manager.get(failing.id)["error"]["code"] == "internal_error"


# ------------------------------------------------------------------ model residency / recovery
def test_exclusive_gpu_policy_unloads_other_cuda_models(monkeypatch):
    from app.providers import registry

    class Fake:
        def __init__(self, id_, device):
            self.id, self._model, self._device = id_, object(), device

        def unload(self):
            self._model, self._device = None, None

    a, b, c = Fake("a", "cuda"), Fake("b", "cuda"), Fake("c", "cpu")
    monkeypatch.setattr(registry, "local_models", lambda: [a, b, c])
    assert registry.make_room_on_gpu(a) == ["b"]
    assert a._model is not None and b._model is None and c._model is not None


def test_recover_marks_orphaned_runs_interrupted():
    from app.jobs.manager import manager
    bid = store.new_id()
    d = store.entity_dir("benchmarks", bid, create=True)
    store.write_json(d / "metadata.json", {"id": bid, "created_at": store.now_iso(), "status": "running"})
    manager.recover()
    assert store.read_json(d / "metadata.json")["status"] == "interrupted"


def test_classify_exception_maps_gpu_oom_to_stable_code():
    from app.core.errors import classify_exception

    class OutOfMemoryError(RuntimeError):  # same name as torch.cuda.OutOfMemoryError
        pass

    assert classify_exception(OutOfMemoryError("CUDA out of memory. Tried to allocate 2.00 GiB")) == "gpu_out_of_memory"
    assert classify_exception(RuntimeError("CUDA out of memory")) == "gpu_out_of_memory"
    assert classify_exception(ValueError("boom")) == "internal_error"
    assert classify_exception(ValueError("boom"), "provider_error") == "provider_error"
