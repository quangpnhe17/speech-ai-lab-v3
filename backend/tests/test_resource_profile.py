import json

from app.services import resource_profile as rp


def _r(model, label, peak, wer, infer, cpu=100.0, ok=True):
    return {"model_label": model, "label": label, "group": "segmentation", "ok": ok, "seconds": 100.0, "peak_mb": peak,
            "model_mb": peak - 50, "infer_extra_mb": 50, "baseline_mb": 400, "cpu_avg_pct": cpu, "cpu_peak_pct": cpu,
            "load_s": 3.0, "infer_s": infer, "wer": wer}


def test_awards_and_balance(tmp_path, monkeypatch):
    f = tmp_path / "results.jsonl"
    rows = [_r("A", "accurate-heavy", 6000, 0.05, 20, cpu=800), _r("A", "fast-light", 2000, 0.09, 5, cpu=300),
            _r("B", "mid", 3000, 0.07, 10), _r("B", "broken", 1, 0.0, 1, ok=False),
            # a re-run of the same (model, method) replaces the earlier attempt
            _r("B", "mid", 3000, 0.07, 10)]
    f.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    monkeypatch.setattr(rp, "DATA", f)
    d = rp.get_resource_profile()
    assert d["available"] and len(d["rows"]) == 4
    a = d["awards"]
    assert a["most_accurate"]["method"] == "accurate-heavy"
    assert a["heaviest"]["method"] == "accurate-heavy" and a["most_cpu"]["method"] == "accurate-heavy"
    assert a["fastest"]["method"] == "fast-light" and a["lightest"]["method"] == "fast-light"
    assert a["balanced"]["method"] in {"fast-light", "mid"}  # never the failed or the 5x-RAM one
    assert all(r["balance_score"] is None for r in d["rows"] if not r["ok"])


def test_missing_file(tmp_path, monkeypatch):
    monkeypatch.setattr(rp, "DATA", tmp_path / "nope.jsonl")
    assert rp.get_resource_profile()["available"] is False
