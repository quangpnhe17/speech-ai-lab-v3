"""Resource profile (RAM / CPU / GPU per model x method) for the dashboard.

Source: ``benchmark-data/resource-profile/results.jsonl`` written by ``backend/scripts/profile_resources.py``
(one fresh process per model x method). That folder is versioned in git so a fresh checkout already has data.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / "benchmark-data" / "resource-profile" / "results.jsonl"


def _norm(vals: list[float]) -> list[float]:
    lo, hi = min(vals), max(vals)
    return [0.0 if hi == lo else (v - lo) / (hi - lo) for v in vals]


def _row(r: dict) -> dict:
    a = r.get("seconds") or 0
    return {"model": r["model_label"], "method": r["label"], "group": r["group"], "ok": bool(r.get("ok")),
            "error": r.get("error"), "peak_mb": r.get("peak_mb"), "model_mb": r.get("model_mb"),
            "infer_extra_mb": r.get("infer_extra_mb"), "baseline_mb": r.get("baseline_mb"),
            "cpu_avg_pct": r.get("cpu_avg_pct"), "cpu_peak_pct": r.get("cpu_peak_pct"),
            "load_s": r.get("load_s"), "infer_s": r.get("infer_s"),
            "rtf": (r["infer_s"] / a) if r.get("infer_s") and a else None,
            "wer": r.get("wer"), "cer": r.get("cer"), "words": r.get("words"),
            "gpu_alloc_mb": r.get("gpu_peak_alloc_mb"), "gpu_reserved_mb": r.get("gpu_peak_reserved_mb"),
            "audio_s": a}


def get_resource_profile(w_acc: float = 0.4, w_ram: float = 0.3, w_time: float = 0.3) -> dict:
    if not DATA.exists():
        return {"available": False, "reason": "No resource profile yet. Run backend/scripts/profile_resources.py."}
    latest: dict[tuple, dict] = {}
    for line in DATA.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            latest[(r["model_label"], r["label"])] = r
    rows = [_row(r) for r in latest.values()]
    ok = [r for r in rows if r["ok"] and r["peak_mb"] is not None and r["rtf"] is not None]
    awards: dict = {}
    for r in rows:
        r["balance_score"] = None
    if ok:
        scored = [r for r in ok if r["wer"] is not None]
        pool = scored or ok
        accn = _norm([r["wer"] if r["wer"] is not None else 0 for r in pool])
        ramn = _norm([r["peak_mb"] for r in pool])
        timn = _norm([r["rtf"] for r in pool])
        tw = (w_acc if scored else 0) + w_ram + w_time or 1
        for r, a, m, t in zip(pool, accn, ramn, timn):
            r["balance_score"] = round(1 - ((w_acc if scored else 0) * a + w_ram * m + w_time * t) / tw, 4)
        pick = lambda key, rev=False: sorted(pool, key=key, reverse=rev)[0]  # noqa: E731
        awards = {
            "balanced": pick(lambda r: -r["balance_score"]),
            "most_accurate": pick(lambda r: (r["wer"] if r["wer"] is not None else 9, r["peak_mb"])),
            "fastest": pick(lambda r: r["rtf"]),
            "lightest": pick(lambda r: r["peak_mb"]),
            "heaviest": pick(lambda r: (r["peak_mb"], r["cpu_avg_pct"] or 0), True),
            "most_cpu": pick(lambda r: r["cpu_avg_pct"] or 0, True),
        }
        awards = {k: {"model": v["model"], "method": v["method"], "peak_mb": v["peak_mb"], "wer": v["wer"],
                      "rtf": v["rtf"], "cpu_avg_pct": v["cpu_avg_pct"], "balance_score": v["balance_score"]}
                  for k, v in awards.items()}
    by_model = {}
    for m in dict.fromkeys(r["model"] for r in ok):
        rs = [r for r in ok if r["model"] == m]
        best = max(rs, key=lambda r: r["balance_score"] or 0)
        by_model[m] = {"model_mb": round(sum(r["model_mb"] for r in rs) / len(rs)),
                       "load_s": round(sum(r["load_s"] for r in rs) / len(rs), 1),
                       "peak_mb_max": round(max(r["peak_mb"] for r in rs)),
                       "peak_mb_min": round(min(r["peak_mb"] for r in rs)),
                       "best_method": best["method"], "runs": len(rs)}
    return {"available": True, "audio_s": rows[0]["audio_s"] if rows else None, "weights": {
        "accuracy": w_acc, "ram": w_ram, "time": w_time}, "rows": sorted(rows, key=lambda r: (r["model"], -(r.get("balance_score") or -1))),
        "awards": awards, "models": by_model,
        "note": "RAM = RSS of one fresh process per (model, method). Cloud engines are not listed: their cost "
                "runs on the provider's servers, only the thin client is local."}
