"""Research Overview Dashboard Analytics Engine (SCR-01.1 – SCR-01.5).

Computes all KPIs, model rankings, technique ablations, Model × Config matrices,
Pareto frontiers, and constraint-based recommendations strictly from valid
completed/partial Benchmark runs in SQLite. Never hardcodes research conclusions.
"""
from __future__ import annotations

import json
import statistics
from collections import defaultdict
from typing import Any

from app.db.database import get_conn
from app.services.techniques import list_techniques


def _pareto_frontier(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compute Pareto-optimal points minimizing (wer, time_per_60s)."""
    valid = [p for p in points if p.get("wer") is not None and p.get("time_per_60s") is not None]
    valid.sort(key=lambda p: (p["time_per_60s"], p["wer"]))
    frontier: list[dict[str, Any]] = []
    best_wer = float("inf")
    for p in valid:
        if p["wer"] < best_wer:
            best_wer = p["wer"]
            frontier.append(p)
    return frontier


def _equivalent_sample_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Make cross-solution comparisons fair.

    1. One result per (sample, model, configuration): the latest benchmark wins, so a result reused by
       several benchmarks is not counted several times.
    2. The reference sample set is the one covered by the best-covered solution; only solutions evaluated on
       ALL of those samples are compared. Others are reported as excluded instead of being ranked on a
       different (non-equivalent) sample set.
    """
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in sorted(rows, key=lambda x: x.get("benchmark_code") or ""):
        pipe = json.loads(r.get("pipeline_json") or "{}")
        r["_config_code"] = pipe.get("config_code", "RAW")
        latest[(r["audio_sample_id"], r["model_config_id"], r["_config_code"])] = r
    deduped = list(latest.values())

    by_sol: dict[tuple[str, str], set[str]] = defaultdict(set)
    labels: dict[tuple[str, str], str] = {}
    for r in deduped:
        k = (r["model_config_id"], r["_config_code"])
        by_sol[k].add(r["audio_sample_id"])
        labels[k] = r.get("solution_label") or f"{k[0]} · {k[1]}"
    if not by_sol:
        return [], {"sample_count": 0, "included_solutions": 0, "excluded_solutions": []}

    ref_key = max(by_sol, key=lambda k: (len(by_sol[k]), k))
    ref_set = by_sol[ref_key]
    included = {k for k, s in by_sol.items() if ref_set <= s}
    excluded = [
        {"solution_label": labels[k], "samples": len(by_sol[k] & ref_set), "required": len(ref_set)}
        for k in by_sol
        if k not in included
    ]
    kept = [
        r for r in deduped
        if (r["model_config_id"], r["_config_code"]) in included and r["audio_sample_id"] in ref_set
    ]
    return kept, {
        "sample_count": len(ref_set),
        "included_solutions": len(included),
        "excluded_solutions": sorted(excluded, key=lambda e: -e["samples"]),
    }


def _rel_improvement(raw_wer: float | None, new_wer: float | None) -> float | None:
    """Improvement = (WER_RAW - WER_new) / WER_RAW * 100%; None if WER_RAW == 0 or missing."""
    if raw_wer is None or new_wer is None or raw_wer <= 0:
        return None
    return round(((raw_wer - new_wer) / raw_wer) * 100.0, 1)


def get_dashboard_data(
    *,
    dataset_id: str = "",
    dataset_version: str = "",
    content_type: str = "",
    environment: str = "",
    accent: str = "",
    mode: str = "",
    model_id: str = "",
    config_code: str = "",
    metric: str = "wer",
    baseline_model_id: str = "",
    max_time_60s: float | None = None,
    infra: str = "all",
    goal: str = "balanced",
) -> dict[str, Any]:
    with get_conn() as conn:
        datasets = [
            dict(r)
            for r in conn.execute(
                "SELECT id, name, current_version FROM datasets WHERE archived = 0 ORDER BY is_standard DESC, updated_at DESC"
            ).fetchall()
        ]
        versions = [
            dict(r)
            for r in conn.execute(
                "SELECT DISTINCT dataset_id, dataset_version FROM benchmark_runs WHERE status IN ('completed', 'partial')"
            ).fetchall()
        ]
        models = {
            r["id"]: dict(r)
            for r in conn.execute("SELECT id, display_name, runtime_type, provider FROM model_configs").fetchall()
        }

        clauses = ["b.status IN ('completed', 'partial')", "bi.status IN ('success', 'reused')", "e.ref_words > 0"]
        params: list[Any] = []
        if dataset_id and dataset_id != "all":
            clauses.append("b.dataset_id = ?")
            params.append(dataset_id)
        if dataset_version and dataset_version not in ("all", "latest"):
            clauses.append("b.dataset_version = ?")
            params.append(dataset_version)
        elif dataset_version == "latest":
            # Only results produced on each dataset's current version.
            clauses.append("b.dataset_version = (SELECT current_version FROM datasets d2 WHERE d2.id = b.dataset_id)")
        if content_type and content_type != "all":
            clauses.append("a.content_type = ?")
            params.append(content_type)
        if environment and environment != "all":
            clauses.append("a.environment = ?")
            params.append(environment)
        if accent and accent != "all":
            clauses.append("a.accent = ?")
            params.append(accent)
        if mode and mode != "all":
            clauses.append("b.mode = ?")
            params.append(mode)
        if model_id and model_id != "all":
            clauses.append("bi.model_config_id = ?")
            params.append(model_id)

        where = " AND ".join(clauses)
        rows = conn.execute(
            f"""
            SELECT bi.benchmark_run_id, bi.audio_sample_id, bi.model_config_id, bi.solution_key,
                   bi.solution_label, bi.pipeline_json,
                   b.code AS benchmark_code, b.dataset_id, b.dataset_version, b.mode,
                   a.content_type, a.environment, a.accent, a.duration_s,
                   r.rtf, r.ttft_ms, r.cpu_pct, r.est_cost_usd,
                   e.substitutions, e.deletions, e.insertions, e.ref_words, e.char_errors, e.ref_chars
            FROM benchmark_items bi
            JOIN benchmark_runs b ON b.id = bi.benchmark_run_id
            JOIN audio_samples a ON a.id = bi.audio_sample_id
            JOIN recognition_runs r ON r.id = bi.recognition_run_id
            JOIN evaluations e ON e.id = bi.evaluation_id
            WHERE {where}
            """,
            params,
        ).fetchall()

        # Coverage over DISTINCT (sample, solution) pairs in scope, so a pair requested by several benchmarks
        # (e.g. reused results) is counted once on both sides of the ratio.
        scope_clauses = [c for c in clauses if not c.startswith("bi.status") and not c.startswith("e.")]
        pair_rows = conn.execute(
            f"""
            SELECT bi.audio_sample_id, bi.solution_key,
                   MAX(CASE WHEN bi.status IN ('success', 'reused') AND e.ref_words > 0 THEN 1 ELSE 0 END) AS ok
            FROM benchmark_items bi
            JOIN benchmark_runs b ON b.id = bi.benchmark_run_id
            JOIN audio_samples a ON a.id = bi.audio_sample_id
            LEFT JOIN evaluations e ON e.id = bi.evaluation_id
            WHERE {' AND '.join(scope_clauses)}
            GROUP BY bi.audio_sample_id, bi.solution_key
            """,
            params,
        ).fetchall()
        total_req = len(pair_rows)
        valid_pairs = sum(int(r["ok"]) for r in pair_rows)

    rows, comparison_basis = _equivalent_sample_rows([dict(r) for r in rows])

    if not rows:
        return {
            "has_data": False,
            "comparison_basis": comparison_basis,
            "filters_meta": {"datasets": datasets, "models": list(models.values()), "versions": versions},
            "kpis": {
                "unique_samples": 0,
                "model_count": 0,
                "technique_count": len(list_techniques()),
                "solution_count": 0,
                "coverage_pct": 0.0,
            },
            "overview": {},
            "model_comparison": {},
            "technique_impact": {},
            "combinations": {},
            "optimizer": {},
        }

    # Aggregate by (model_id, config_code)
    unique_samples = set()
    unique_models = set()
    unique_techs = set()
    sol_buckets: dict[tuple[str, str], dict[str, Any]] = {}
    by_content: dict[str, dict[tuple[str, str], dict[str, Any]]] = defaultdict(dict)
    by_env: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)

    for r in rows:
        pipe = json.loads(r["pipeline_json"] or "{}")
        ccode = pipe.get("config_code") or "RAW"
        if config_code and config_code != "all" and ccode != config_code:
            continue
        mid = r["model_config_id"]
        m_info = models.get(mid, {"display_name": mid, "runtime_type": "local", "provider": ""})
        unique_samples.add(r["audio_sample_id"])
        unique_models.add(mid)
        for st in pipe.get("steps") or []:
            unique_techs.add(st.get("id"))

        key = (mid, ccode)
        if key not in sol_buckets:
            sol_buckets[key] = {
                "model_id": mid,
                "model_name": m_info["display_name"],
                "runtime_type": m_info["runtime_type"],
                "config_code": ccode,
                "solution_label": f"{m_info['display_name']} ({ccode})" if ccode == "RAW" else f"{m_info['display_name']} + {ccode}",
                "steps": pipe.get("steps") or [],
                "word_err": 0,
                "ref_words": 0,
                "char_err": 0,
                "ref_chars": 0,
                "time_60s": [],
                "cpus": [],
                "costs": [],
                "samples": set(),
                "benchmarks": set(),
            }
        b = sol_buckets[key]
        w_err = int((r["substitutions"] or 0) + (r["deletions"] or 0) + (r["insertions"] or 0))
        rw = int(r["ref_words"] or 0)
        c_err = int(r["char_errors"] or 0)
        rc = int(r["ref_chars"] or 0)
        b["word_err"] += w_err
        b["ref_words"] += rw
        b["char_err"] += c_err
        b["ref_chars"] += rc
        if r["rtf"] is not None:
            b["time_60s"].append(float(r["rtf"]) * 60.0)
        if r["cpu_pct"] is not None:
            b["cpus"].append(float(r["cpu_pct"]))
        if r["est_cost_usd"] is not None:
            b["costs"].append(float(r["est_cost_usd"]))
        b["samples"].add(r["audio_sample_id"])
        b["benchmarks"].add(r["benchmark_code"])

        # Content type aggregation
        ct = r["content_type"] or "unknown"
        if key not in by_content[ct]:
            by_content[ct][key] = {"model_name": m_info["display_name"], "solution_label": b["solution_label"], "w_err": 0, "rw": 0, "t60": []}
        by_content[ct][key]["w_err"] += w_err
        by_content[ct][key]["rw"] += rw
        if r["rtf"] is not None:
            by_content[ct][key]["t60"].append(float(r["rtf"]) * 60.0)

        # Environment aggregation (for RAW or selected config)
        env_k = r["environment"] or "unknown"
        if mid not in by_env[env_k]:
            by_env[env_k][mid] = {"model_name": m_info["display_name"], "w_err": 0, "rw": 0}
        by_env[env_k][mid]["w_err"] += w_err
        by_env[env_k][mid]["rw"] += rw

    # Finalize solution metrics
    solutions: list[dict[str, Any]] = []
    raw_wer_by_model: dict[str, float] = {}
    for b in sol_buckets.values():
        wer = round((b["word_err"] / b["ref_words"]) * 100.0, 2) if b["ref_words"] > 0 else None
        cer = round((b["char_err"] / b["ref_chars"]) * 100.0, 2) if b["ref_chars"] > 0 else None
        t60 = round(statistics.median(b["time_60s"]), 1) if b["time_60s"] else None
        cpu = round(statistics.mean(b["cpus"]), 1) if b["cpus"] else None
        cost = round(sum(b["costs"]), 5)
        if b["config_code"] == "RAW" and wer is not None:
            raw_wer_by_model[b["model_id"]] = wer
        solutions.append(
            {
                "model_id": b["model_id"],
                "model_name": b["model_name"],
                "runtime_type": b["runtime_type"],
                "config_code": b["config_code"],
                "solution_label": b["solution_label"],
                "steps": b["steps"],
                "wer": wer,
                "cer": cer,
                "time_per_60s": t60,
                "avg_cpu_pct": cpu,
                "est_cost_usd": cost,
                "sample_count": len(b["samples"]),
                "benchmark_codes": sorted(b["benchmarks"]),
            }
        )

    for s in solutions:
        raw_w = raw_wer_by_model.get(s["model_id"])
        s["improvement_vs_raw_pct"] = _rel_improvement(raw_w, s["wer"]) if s["config_code"] != "RAW" else None

    valid_sols = [s for s in solutions if s["wer"] is not None]
    best_quality = min(valid_sols, key=lambda s: (s["wer"], s["time_per_60s"] or 9999), default=None)
    fastest = min(
        [s for s in valid_sols if s["time_per_60s"] is not None],
        key=lambda s: (s["time_per_60s"], s["wer"]),
        default=best_quality,
    )
    pareto = _pareto_frontier(valid_sols)
    # Balanced = most accurate Pareto solution whose processing time stays within a practical budget:
    # max(20 s per 60 s of audio, 1.5 x the fastest solution). Falls back to the fastest solution.
    time_budget = max(20.0, 1.5 * float(fastest["time_per_60s"])) if fastest and fastest.get("time_per_60s") else 20.0
    in_budget = [p for p in pareto if p["time_per_60s"] is not None and p["time_per_60s"] <= time_budget]
    balanced = min(in_budget, key=lambda p: (p["wer"], p["time_per_60s"])) if in_budget else (fastest or best_quality)
    if balanced is not None:
        balanced = {**balanced, "time_budget_60s": round(time_budget, 1)}

    # Content-type best table
    content_table = []
    for ct, cmap in by_content.items():
        c_list = []
        for _, v in cmap.items():
            if v["rw"] > 0:
                c_list.append(
                    {
                        "solution_label": v["solution_label"],
                        "model_name": v["model_name"],
                        "wer": round((v["w_err"] / v["rw"]) * 100.0, 2),
                        "time_per_60s": round(statistics.median(v["t60"]), 1) if v["t60"] else None,
                    }
                )
        if c_list:
            top = min(c_list, key=lambda x: x["wer"])
            content_table.append({"content_type": ct, **top})

    # Tab 2: Model Comparison (default RAW)
    raw_sols = [s for s in valid_sols if s["config_code"] == (config_code if (config_code and config_code != "all") else "RAW")]
    if not raw_sols:
        raw_sols = list(valid_sols)
    raw_sols.sort(key=lambda s: (s["wer"], s["time_per_60s"] or 9999))
    base_mid = baseline_model_id or ("parakeet-ctc-0.6b-vi" if any(s["model_id"] == "parakeet-ctc-0.6b-vi" for s in raw_sols) else (raw_sols[-1]["model_id"] if raw_sols else ""))
    base_wer = next((s["wer"] for s in raw_sols if s["model_id"] == base_mid), None)
    model_ranking = []
    for idx, s in enumerate(raw_sols, 1):
        model_ranking.append(
            {
                "rank": idx,
                **s,
                "improvement_vs_baseline_pct": _rel_improvement(base_wer, s["wer"]) if s["model_id"] != base_mid else None,
            }
        )

    env_chart = []
    for env_k, m_map in by_env.items():
        entry: dict[str, Any] = {"environment": env_k, "models": []}
        for mid, v in m_map.items():
            if v["rw"] > 0:
                entry["models"].append({"model_id": mid, "model_name": v["model_name"], "wer": round((v["w_err"] / v["rw"]) * 100.0, 2)})
        env_chart.append(entry)

    # Tab 3: Technique Impact (single techniques vs RAW on same model)
    single_tech_codes = {t["short_code"]: t for t in list_techniques()}
    tech_impact_rows = []
    for code, tinfo in single_tech_codes.items():
        per_model = {}
        deltas = []
        for s in valid_sols:
            if s["config_code"] == code and s["improvement_vs_raw_pct"] is not None:
                per_model[s["model_name"]] = s["improvement_vs_raw_pct"]
                deltas.append(s["improvement_vs_raw_pct"])
        if deltas:
            tech_impact_rows.append(
                {
                    "short_code": code,
                    "technique_id": tinfo["id"],
                    "name": tinfo["name"],
                    "avg_improvement_pct": round(statistics.mean(deltas), 1),
                    "per_model": per_model,
                }
            )
    tech_impact_rows.sort(key=lambda x: x["avg_improvement_pct"], reverse=True)

    # Tab 4: Matrix Model × Config
    all_configs = sorted({s["config_code"] for s in valid_sols}, key=lambda c: (0 if c == "RAW" else len(c.split("+")), c))
    matrix_by_model: dict[str, dict[str, Any]] = {}
    for s in valid_sols:
        m = matrix_by_model.setdefault(s["model_id"], {"model_id": s["model_id"], "model_name": s["model_name"], "cells": {}})
        m["cells"][s["config_code"]] = s

    # Tab 5: Optimizer (constraint filtering)
    candidates = list(valid_sols)
    if infra == "local":
        candidates = [c for c in candidates if c["runtime_type"] == "local"]
    elif infra == "cloud":
        candidates = [c for c in candidates if c["runtime_type"] == "cloud"]
    if max_time_60s is not None and max_time_60s > 0:
        candidates = [c for c in candidates if c["time_per_60s"] is not None and c["time_per_60s"] <= max_time_60s]

    if goal == "speed":
        candidates.sort(key=lambda c: (c["time_per_60s"] or 9999, c["wer"]))
    elif goal == "quality":
        candidates.sort(key=lambda c: (c["wer"], c["time_per_60s"] or 9999))
    else:
        # Balanced: lowest WER among Pareto or valid candidates
        candidates.sort(key=lambda c: (c["wer"], c["time_per_60s"] or 9999))

    recommended = candidates[0] if candidates else None
    coverage_pct = round((valid_pairs / total_req) * 100.0, 1) if total_req > 0 else 0.0

    return {
        "has_data": True,
        "comparison_basis": comparison_basis,
        "filters_meta": {"datasets": datasets, "models": list(models.values()), "versions": versions},
        "kpis": {
            "unique_samples": len(unique_samples),
            "model_count": len(unique_models),
            "technique_count": max(len(unique_techs), len(list_techniques())),
            "solution_count": len(valid_sols),
            "coverage_pct": min(100.0, coverage_pct),
        },
        "overview": {
            "best_quality": best_quality,
            "balanced": balanced,
            "fastest": fastest,
            "scatter": valid_sols,
            "pareto": pareto,
            "top_solutions": sorted(valid_sols, key=lambda s: s["wer"])[:6],
            "by_content_type": content_table,
        },
        "model_comparison": {
            "baseline_model_id": base_mid,
            "ranking": model_ranking,
            "by_content_type": content_table,
            "by_environment": env_chart,
        },
        "technique_impact": {
            "techniques": tech_impact_rows,
            "models": sorted({s["model_name"] for s in valid_sols}),
            "cumulative_series": sorted(
                [s for s in valid_sols if s["model_id"] == (model_id if (model_id and model_id != "all") else (best_quality["model_id"] if best_quality else ""))],
                key=lambda s: (0 if s["config_code"] == "RAW" else len(s["config_code"].split("+")), s["config_code"]),
            ),
            "scatter": valid_sols,
        },
        "combinations": {
            "config_columns": all_configs,
            "matrix": list(matrix_by_model.values()),
            "scatter": valid_sols,
            "pareto": pareto,
            "top_by_goal": {
                "best_quality": best_quality,
                "balanced": balanced,
                "fastest": fastest,
                "local_best": min([s for s in valid_sols if s["runtime_type"] == "local"], key=lambda s: s["wer"], default=None),
            },
            "improvements_vs_raw": sorted(
                [s for s in valid_sols if s["improvement_vs_raw_pct"] is not None],
                key=lambda s: s["improvement_vs_raw_pct"],
                reverse=True,
            )[:8],
        },
        "optimizer": {
            "recommended": recommended,
            "candidates": candidates[:10],
            "scatter": valid_sols,
            "pareto": pareto,
            "goal_presets": {
                "best_quality": best_quality,
                "fastest": fastest,
                "balanced": balanced,
                "local_best": min([s for s in valid_sols if s["runtime_type"] == "local"], key=lambda s: s["wer"], default=None),
            },
        },
    }
