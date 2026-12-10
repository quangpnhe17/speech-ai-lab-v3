"""Benchmark-accuracy rules (spec §8): fair comparison sets, no double counting, honest streaming labels."""
from __future__ import annotations

import json

from app.services.dashboard import _equivalent_sample_rows


def _row(sample: str, model: str, code: str, bm: str, errs: int = 1, words: int = 10) -> dict:
    return {
        "audio_sample_id": sample,
        "model_config_id": model,
        "pipeline_json": json.dumps({"config_code": code}),
        "solution_label": f"{model} · {code}",
        "benchmark_code": bm,
        "substitutions": errs,
        "deletions": 0,
        "insertions": 0,
        "ref_words": words,
    }


def test_same_result_in_two_benchmarks_is_counted_once():
    rows = [_row("s1", "m", "RAW", "BM-00001", errs=5), _row("s1", "m", "RAW", "BM-00002", errs=2)]
    kept, basis = _equivalent_sample_rows(rows)
    assert len(kept) == 1
    assert kept[0]["benchmark_code"] == "BM-00002"  # latest wins
    assert basis["sample_count"] == 1


def test_solutions_on_non_equivalent_sample_sets_are_excluded_not_ranked():
    rows = [
        _row("s1", "a", "RAW", "BM-1"), _row("s2", "a", "RAW", "BM-1"), _row("s3", "a", "RAW", "BM-1"),
        _row("s1", "b", "RAW", "BM-1"), _row("s2", "b", "RAW", "BM-1"), _row("s3", "b", "RAW", "BM-1"),
        _row("s1", "c", "RAW", "BM-1"),  # c only has 1 of 3 samples
    ]
    kept, basis = _equivalent_sample_rows(rows)
    assert {r["model_config_id"] for r in kept} == {"a", "b"}
    assert basis["sample_count"] == 3
    assert basis["included_solutions"] == 2
    assert basis["excluded_solutions"] == [{"solution_label": "c · RAW", "samples": 1, "required": 3}]


def test_extra_samples_outside_reference_set_are_dropped():
    rows = [
        _row("s1", "a", "RAW", "BM-1"), _row("s2", "a", "RAW", "BM-1"),
        _row("s1", "b", "RAW", "BM-1"), _row("s2", "b", "RAW", "BM-1"), _row("s9", "b", "RAW", "BM-2"),
    ]
    kept, basis = _equivalent_sample_rows(rows)
    # b covers {s1,s2,s9} (largest) -> reference set; a lacks s9 -> excluded rather than compared unfairly
    assert basis["sample_count"] == 3
    assert {r["model_config_id"] for r in kept} == {"b"}


def test_empty_input():
    kept, basis = _equivalent_sample_rows([])
    assert kept == [] and basis["sample_count"] == 0
