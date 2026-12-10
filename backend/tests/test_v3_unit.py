"""V3 unit tests: segmentation, VAD, preprocessing, merging, boundary repair, paragraphs, evaluation, datasets,
benchmark configuration. Real signals (synthetic tones/noise with known pauses), no mocks of the code under test."""
from __future__ import annotations

import numpy as np
import pytest
import soundfile as sf

from app.audio import preprocess as pre
from app.audio import segmentation as seg
from app.audio import vad
from app.audio.chunking import Chunk
from app.benchmark import accuracy
from app.transcript import processing as tp

SR = 16000


def speechy(seconds: float, seed: int = 0) -> np.ndarray:
    """Amplitude-modulated harmonic signal: loud and voice-like for an energy detector."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    x = sum(np.sin(2 * np.pi * f * t) / (k + 1) for k, f in enumerate((180, 360, 720, 1440)))
    env = 0.6 + 0.4 * np.sin(2 * np.pi * 4 * t)
    return (0.2 * x * env + 0.002 * rng.standard_normal(len(t))).astype(np.float32)


def silence(seconds: float, seed: int = 1) -> np.ndarray:
    return (0.0005 * np.random.default_rng(seed).standard_normal(int(seconds * SR))).astype(np.float32)


def concat(*parts) -> np.ndarray:
    return np.concatenate(parts).astype(np.float32)


# ------------------------------------------------------------------ VAD
def test_energy_vad_finds_speech_and_pauses():
    x = concat(silence(1), speechy(3), silence(1.2), speechy(2), silence(0.5))
    regs = vad.energy_regions(x, SR)
    assert len(regs) == 2
    assert regs[0][0] == pytest.approx(1.0, abs=0.15) and regs[0][1] == pytest.approx(4.0, abs=0.15)
    gaps = vad.pauses_from_regions(regs, len(x) / SR)
    assert any(a < 4.6 < b for a, b in gaps), "the 1.2 s pause between the two utterances"


def test_vad_pause_shorter_than_min_silence_is_not_a_boundary():
    x = concat(speechy(2), silence(0.15), speechy(2))
    assert len(vad.energy_regions(x, SR, vad.VadParams(min_silence_ms=300))) == 1


def test_speech_padding_does_not_cut_onsets():
    x = concat(silence(1), speechy(1), silence(1))
    (a, b), = vad.energy_regions(x, SR, vad.VadParams(speech_pad_ms=200))
    assert a <= 0.85 and b >= 2.15


@pytest.mark.skipif(not vad.silero_available(), reason="silero-vad not installed")
def test_silero_regions_on_real_vivos_audio():
    from tests.conftest import vivos_items
    items = vivos_items(1)
    if not items:
        pytest.skip("vivos not prepared")
    x, sr = sf.read(items[0]["audio_filepath"], dtype="float32")
    regs = vad.silero_regions(np.concatenate([np.zeros(sr, np.float32), x]), sr)
    assert regs and regs[0][0] >= 0.8, "leading second of digital silence is not speech"


def test_live_tail_pause_detection():
    floor = -66.0
    assert vad.tail_is_pause(concat(speechy(2), silence(0.7)), SR, 0.6, floor, vad.VadParams())
    assert not vad.tail_is_pause(concat(silence(0.5), speechy(1)), SR, 0.6, floor, vad.VadParams())


# ------------------------------------------------------------------ segmentation
def _assert_contiguous(chunks, duration):
    assert chunks[0].start_s == 0.0
    assert chunks[-1].end_s == pytest.approx(duration, abs=1e-3)
    for a, b in zip(chunks, chunks[1:]):
        assert b.start_s <= a.end_s + 1e-6, "no audio is dropped between chunks"


def test_silence_strategy_cuts_at_the_longest_pause_not_on_a_grid():
    # 4 s speech, 0.4 s pause, 3 s speech, 1.5 s pause, 4 s speech, 0.4 s pause, 3 s speech
    x = concat(speechy(4), silence(0.4), speechy(3), silence(1.5), speechy(4), silence(0.4), speechy(3))
    cfg = seg.SegmentationConfig(strategy="silence", min_segment_s=3, max_segment_s=12)
    chunks, info = seg.plan(x, SR, cfg)
    _assert_contiguous(chunks, len(x) / SR)
    assert info["detector"] == "energy"
    first_cut = chunks[0].end_s
    assert first_cut == pytest.approx(7.4 + 0.75, abs=0.3), "middle of the 1.5 s pause"
    assert chunks[0].cut_reason == "pause"


def test_silence_strategy_forces_a_cut_without_pauses():
    x = speechy(30)
    chunks, info = seg.plan(x, SR, seg.SegmentationConfig(strategy="silence", min_segment_s=4, max_segment_s=10))
    _assert_contiguous(chunks, 30)
    assert all(c.duration_s <= 10.01 for c in chunks)
    assert info["forced_cuts"] >= 2 and chunks[0].cut_reason == "forced"


def test_hybrid_adds_overlap_only_around_forced_cuts():
    x = concat(speechy(6), silence(1.0), speechy(30))
    chunks, _ = seg.plan(x, SR, seg.SegmentationConfig(strategy="hybrid", min_segment_s=3, max_segment_s=12,
                                                         overlap_seconds=2.0))
    pause_cut = [c for c in chunks if c.cut_reason == "pause"]
    forced = [c for c in chunks if c.cut_reason == "forced"]
    assert pause_cut and forced
    i = chunks.index(forced[0])
    assert chunks[i + 1].start_s < chunks[i].end_s, "overlap at forced cut"
    j = chunks.index(pause_cut[0])
    assert chunks[j + 1].start_s == pytest.approx(chunks[j].end_s), "no overlap at a natural pause"


def test_fixed_and_legacy_vad_alias_are_reproducible():
    x = concat(speechy(12), silence(0.5), speechy(12))
    fixed, _ = seg.plan(x, SR, seg.SegmentationConfig(strategy="fixed", chunk_seconds=10))
    assert [c.end_s for c in fixed][:2] == [10.0, 20.0] and fixed[0].cut_reason == "forced"
    legacy, info = seg.plan(x, SR, seg.SegmentationConfig(strategy="vad", chunk_seconds=10))
    assert info["strategy"] == "adaptive" and info["search_window_s"] == 3.0
    adaptive, info2 = seg.plan(x, SR, seg.SegmentationConfig(strategy="adaptive", chunk_seconds=10))
    assert info2["search_window_s"] == 2.0
    _assert_contiguous(legacy, len(x) / SR)


def test_duration_only_plans_do_not_need_samples():
    chunks, _ = seg.plan(None, SR, seg.SegmentationConfig(strategy="overlap", chunk_seconds=10, overlap_seconds=2),
                         duration=25)
    assert chunks[1].start_s == 8.0 and chunks[-1].cut_reason == "end"
    with pytest.raises(ValueError):
        seg.plan(None, SR, seg.SegmentationConfig(strategy="silence"), duration=25)


# ------------------------------------------------------------------ preprocessing
def test_preprocessing_is_off_by_default_and_does_not_touch_input():
    x = speechy(1)
    assert pre.apply(x, SR, pre.PreprocessConfig()) is x
    y = pre.apply(x, SR, pre.PreprocessConfig(normalize="peak"))
    assert y is not x and np.max(np.abs(y)) == pytest.approx(10 ** (-1 / 20), abs=1e-3)
    assert np.max(np.abs(x)) < 0.5, "original samples unchanged"


def test_rms_normalization_and_dc_removal_and_highpass():
    x = speechy(1) * 0.1 + 0.2
    y = pre.apply(x, SR, pre.PreprocessConfig(dc_remove=True, normalize="rms", target_dbfs=-20))
    assert abs(float(np.mean(y))) < 1e-3
    assert 20 * np.log10(np.sqrt(np.mean(y * y))) == pytest.approx(-20, abs=0.5)
    hp = pre.apply(np.full(SR, 0.3, np.float32), SR, pre.PreprocessConfig(highpass_hz=80))
    assert abs(float(np.mean(hp[SR // 2:]))) < 0.01, "DC removed by the high-pass"


def test_signal_analysis_detects_clipping_and_levels():
    x = np.clip(speechy(2) * 10, -1, 1)
    a = pre.analyze(concat(silence(1), x), SR)
    assert a["clipping_ratio"] > 0.01 and a["snr_estimate_db"] > 20
    assert 0.5 < a["speech_ratio"] < 0.8


# ------------------------------------------------------------------ merging & text
def _res(text, words=None):
    return {"text": text, "words": words or [], "segments": []}


def test_concat_keeps_overlap_duplicates_while_alignment_removes_them():
    c1, c2 = Chunk(0, 0.0, 10.0, 0.0, 9.0, "forced"), Chunk(1, 8.0, 18.0, 9.0, 18.0, "end")
    w1 = [{"word": w, "start": s, "end": s + 0.3} for w, s in [("một", 7.0), ("hai", 8.2), ("ba", 9.2)]]
    w2 = [{"word": w, "start": s, "end": s + 0.3} for w, s in [("hai", 0.2), ("ba", 1.2), ("bốn", 2.0)]]
    res = [(c1, _res("một hai ba", w1)), (c2, _res("hai ba bốn", w2))]
    assert tp.merge(res, "concat")[0] == "một hai ba hai ba bốn"
    assert tp.merge(res, "overlap_align")[0] == "một hai ba bốn"
    assert tp.merge(res, "timestamp")[0] == "một hai ba bốn"


def test_genuine_repetition_without_overlap_is_kept():
    c1, c2 = Chunk(0, 0.0, 5.0, 0.0, 5.0, "pause"), Chunk(1, 5.0, 10.0, 5.0, 10.0, "end")
    w1 = [{"word": "rất", "start": 4.0, "end": 4.3}]
    w2 = [{"word": "rất", "start": 0.1, "end": 0.4}, {"word": "tốt", "start": 0.5, "end": 0.8}]
    assert tp.merge([(c1, _res("rất", w1)), (c2, _res("rất tốt", w2))])[0] == "rất rất tốt"


def test_boundary_repair_only_at_forced_cuts_without_pause():
    c1 = Chunk(0, 0.0, 10.0, 0.0, 10.0, "forced")
    c2 = Chunk(1, 10.0, 20.0, 10.0, 20.0, "end")
    w1 = [{"word": "nhân", "start": 9.0, "end": 9.4}, {"word": "tạo.", "start": 9.5, "end": 9.9}]
    w2 = [{"word": "Trong", "start": 0.05, "end": 0.3}, {"word": "giáo", "start": 0.4, "end": 0.7}]
    res = [(c1, _res("nhân tạo.", w1)), (c2, _res("Trong giáo", w2))]
    fixed, n = tp.repair_boundaries(res)
    assert n == 1
    assert tp.merge(fixed)[0] == "nhân tạo trong giáo"
    assert res[0][1]["text"] == "nhân tạo.", "inputs untouched (raw preserved)"
    # a real pause (> 0.35 s) is respected even at a forced cut
    w2p = [{**w2[0], "start": 0.8, "end": 1.0}, w2[1]]
    assert tp.repair_boundaries([(c1, _res("nhân tạo.", w1)), (c2, _res("Trong giáo", w2p))])[1] == 0
    # a pause-driven cut is never repaired
    c1p = Chunk(0, 0.0, 10.0, 0.0, 10.0, "pause")
    assert tp.repair_boundaries([(c1p, _res("nhân tạo.", w1)), (c2, _res("Trong giáo", w2))])[1] == 0


def test_paragraphs_never_break_on_chunk_boundaries():
    words = [{"word": "Một", "start": 0, "end": 0.3}, {"word": "câu.", "start": 0.4, "end": 0.7},
             {"word": "Tiếp", "start": 0.9, "end": 1.1}, {"word": "theo.", "start": 1.2, "end": 1.4},
             {"word": "Đoạn", "start": 3.5, "end": 3.8}, {"word": "mới.", "start": 3.9, "end": 4.2}]
    paras = tp.paragraphs("x", words, pause_s=1.5)
    assert [p["text"] for p in paras] == ["Một câu. Tiếp theo.", "Đoạn mới."]


def test_process_keeps_raw_and_formatted_separately():
    c1 = Chunk(0, 0.0, 10.0, 0.0, 10.0, "forced")
    c2 = Chunk(1, 10.0, 20.0, 10.0, 20.0, "end")
    out = tp.process([(c1, _res("Hôm nay chúng ta.")), (c2, _res("Thảo luận về AI."))],
                     tp.PostprocessConfig(merge="concat", repair_boundaries=True))
    assert out["raw_text"] == "Hôm nay chúng ta. Thảo luận về AI."
    assert out["text"] == "Hôm nay chúng ta thảo luận về AI."
    assert out["repaired_joins"] == 1 and "\n" not in out["formatted_text"]


def test_live_join_text():
    assert tp.join_live_text("trong.", "Giáo dục", True) == ("trong", "giáo dục")
    assert tp.join_live_text("trong.", "Giáo dục", False) == ("trong.", "Giáo dục")


# ------------------------------------------------------------------ evaluation
def test_wer_counts_and_diacritics_are_significant():
    ev = accuracy.evaluate("hôm nay trời đẹp", "hôm nay trời dep")
    assert ev["substitutions"] == 1 and ev["wer"] == 0.25


def test_error_analysis_lists_deletions_insertion_runs_and_repeats():
    ref = "hôm nay chúng ta sẽ thảo luận về trí tuệ nhân tạo trong giáo dục"
    hyp = "hôm nay chúng ta thảo luận về về trí tuệ nhân tạo trong giáo dục cảm ơn các bạn đã xem"
    ea = accuracy.error_analysis(ref, hyp)
    assert ea["counts"]["deleted_words"] == 1 and ea["deletions"][0]["ref"] == "sẽ"
    assert any(r["words"] >= 3 for r in ea["insertion_runs_for_review"])
    assert any(r["text"] == "về" for r in ea["repeated_ngrams"])


def test_repeats_that_exist_in_reference_are_not_flagged():
    assert accuracy.repeated_ngrams("rất rất tốt", "nó rất rất tốt") == []
    assert accuracy.repeated_ngrams("rất rất tốt", "nó rất tốt")


def test_punctuation_aligned_scores_marks_on_aligned_words():
    ref = "Hôm nay, chúng ta học. Ngày mai nghỉ."
    perfect = accuracy.punctuation_aligned(ref, "hôm nay, chúng ta học. ngày mai nghỉ.")
    assert perfect["sentence"]["f1"] == 1.0 and perfect["comma"]["f1"] == 1.0
    none = accuracy.punctuation_aligned(ref, "hôm nay chúng ta học ngày mai nghỉ")
    assert none["sentence"]["recall"] == 0.0 and none["sentence"]["fn"] == 2
    wrong_place = accuracy.punctuation_aligned(ref, "hôm nay chúng ta. học ngày mai nghỉ.")
    assert wrong_place["sentence"]["tp"] == 1 and wrong_place["sentence"]["fp"] == 1
    assert accuracy.punctuation_aligned("không có dấu", "x.")["available"] is False


def test_full_evaluation_without_reference_is_not_available():
    assert accuracy.full_evaluation(None, "abc")["available"] is False


# ------------------------------------------------------------------ datasets & references
@pytest.fixture
def wav_file(tmp_path):
    p = tmp_path / "s.wav"
    sf.write(str(p), concat(silence(0.5), speechy(1.5)), SR, subtype="PCM_16")
    return p


def test_dataset_items_and_append_only_reference_versions(wav_file):
    from app.core.errors import AppError
    from app.services import datasets as ds
    ds.create_dataset("unit-ds", title="Unit", category="read_speech")
    it = ds.add_item("unit-ds", wav_file, item_id="a1", fields={"accent": "north", "speaker_count": 1},
                     reference_text="xin chào")
    assert it["sample_rate"] == 16000 and it["duration"] == pytest.approx(2.0, abs=0.01)
    assert len(it["audio_sha256"]) == 64 and it["reference_status"] == "unverified"
    ds.add_reference_version("unit-ds", "a1", "xin chào các bạn", status="verified")
    refs = ds.get_references("unit-ds", "a1")
    assert [v["version"] for v in refs["versions"]] == [1, 2] and refs["versions"][0]["text"] == "xin chào"
    assert ds.load_manifest("unit-ds")[0]["text"] == "xin chào các bạn"
    # machine output is only ever a draft and never becomes the scoring text
    with pytest.raises(AppError):
        ds.add_reference_version("unit-ds", "a1", "model output", status="verified", origin="ai_draft")
    ds.add_reference_version("unit-ds", "a1", "model output", status="draft", origin="ai_draft")
    item = ds.load_manifest("unit-ds")[0]
    assert item["reference_status"] == "draft" and item["text"] is None
    assert ds.scoring_reference(item)[0] is None
    with pytest.raises(AppError):
        ds.set_reference_status("unit-ds", "a1", 3, "verified")
    ds.set_reference_status("unit-ds", "a1", 2, "verified", activate=True)
    assert ds.load_manifest("unit-ds")[0]["text"] == "xin chào các bạn"
    with pytest.raises(AppError):
        ds.create_dataset("unit-ds")


def test_corpus_items_expose_an_implicit_first_version():
    from tests.conftest import vivos_items
    from app.services import datasets as ds
    if not vivos_items(1):
        pytest.skip("vivos not prepared")
    item = ds.load_manifest("vivos-test")[0]
    assert item["reference_status"] == "verified" and item["reference_origin"] == "corpus"


# ------------------------------------------------------------------ benchmark configuration
def test_target_keys_differ_when_any_stage_differs():
    from app.benchmark.runner import pipeline_label, target_key
    a = {"provider": "p", "device": "cpu", "chunking": {"strategy": "fixed", "chunk_seconds": 10}}
    b = {**a, "postprocessing": {"merge": "concat"}}
    c = {**a, "preprocessing": {"normalize": "peak"}}
    assert len({target_key(a), target_key(b), target_key(c)}) == 3
    assert "pre:peak" in pipeline_label(c)


def test_presets_change_one_variable():
    from app.benchmark.presets import all_presets
    by = {p["id"]: p for p in all_presets()}
    segs = {t["chunking"]["strategy"] for t in by["segmentation"]["targets"]}
    assert len(segs) == len(by["segmentation"]["targets"])
    assert {t["provider"] for t in by["segmentation"]["targets"]} == {"parakeet-ctc-0.6b-vi"}
    assert by["legacy"]["blocked"] is True


def test_legacy_status_is_blocked_without_stt_source(tmp_path, monkeypatch):
    from app.legacy import triduc
    monkeypatch.setattr(triduc, "SEARCH_ROOTS", [str(tmp_path)])
    st = triduc.legacy_status()
    assert st["status"] == "BLOCKED" and "GeminiService.java" in st["missing"]
