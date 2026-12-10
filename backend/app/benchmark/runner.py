"""Benchmark engine (quality first).

A *target* is a full pipeline configuration, not just a model: engine + device + precision + preprocessing +
segmentation + merge/post-processing (+ live segmentation for replay). Every stage is recorded so a run can be
reproduced, and only one variable needs to change between two targets (controlled experiments).

Execution
  file    targets run on the stored audio as fast as possible (sequential by default: clean per-target speed)
  replay  the audio is fed at real-time pace through the LIVE pipeline (same code as a microphone session),
          one target at a time; measures live behaviour (time to first text, finalization lag, partial stability)
  live    created from a finished Live Benchmark session (``create_from_live``): one microphone, N targets at once

Modes (file execution)
  sequential (default) / parallel (contention, NOT clean per-target speed) / concurrency (throughput).

Accuracy: corpus-level WER/CER (sum of errors / sum of reference words); punctuation and sentence-boundary
P/R/F1 on aligned words when a punctuated reference exists; machine-generated draft references are never scored.
"""
from __future__ import annotations

import asyncio
import csv
import hashlib
import io
import json
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import jiwer

from app.audio.preprocess import PreprocessConfig
from app.benchmark import accuracy
from app.core.config import get_settings
from app.core.errors import AppError
from app.jobs.manager import Job
from app.monitoring.system import ResourceSampler, system_info
from app.providers.registry import get_stt
from app.providers.stt.base import STTOptions
from app.services import cost as cost_svc
from app.services.transcription import ChunkingConfig, latency_stats, run_transcription
from app.storage import store
from app.transcript.processing import PostprocessConfig


@dataclass
class Item:
    id: str
    wav: Path
    reference: str | None
    duration_s: float
    name: str
    reference_pnc: str | None = None  # punctuated reference used only for punctuation metrics
    provenance: dict = field(default_factory=dict)


def _sub(cls, d: dict | None):
    d = d or {}
    return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


def _chunk_cfg(t: dict) -> ChunkingConfig:
    c = dict(t.get("chunking") or {})
    c.setdefault("strategy", "full")
    c["chunk_seconds"] = float(c.get("chunk_seconds") or 10)
    c["overlap_seconds"] = float(c.get("overlap_seconds") or 0)
    return _sub(ChunkingConfig, c)


def _pre_cfg(t: dict) -> PreprocessConfig:
    return _sub(PreprocessConfig, t.get("preprocessing"))


def _post_cfg(t: dict) -> PostprocessConfig:
    return _sub(PostprocessConfig, t.get("postprocessing"))


def pipeline_label(t: dict, execution: str = "file") -> str:
    if t.get("label"):
        return t["label"]
    dev = t.get("device") or ""
    parts = [t["provider"] + (f"/{dev}" if dev else "")]
    if execution == "replay" or execution == "live":
        lv = t.get("live") or {}
        parts.append(f"live:{lv.get('strategy', 'endpoint')}")
    else:
        parts.append(_chunk_cfg(t).label())
    pre = _pre_cfg(t)
    if not pre.is_identity:
        parts.append("pre:" + pre.label())
    post = _post_cfg(t)
    if post.merge != "overlap_align" or post.repair_boundaries:
        parts.append(post.label())
    return " · ".join(parts)


def target_key(t: dict) -> str:
    """Readable and unique: two targets differing in any stage never share a key."""
    ch = t.get("chunking") or {}
    parts = [t["provider"], t.get("model") or "", t.get("device") or "", t.get("precision") or "",
             ch.get("strategy", "full"), str(ch.get("chunk_seconds", "")), f"bs{t.get('batch_size', 1)}"]
    base = "|".join(p for p in parts if p)
    stable = {k: t.get(k) for k in ("chunking", "preprocessing", "postprocessing", "live", "extra", "label")}
    if any(v for v in stable.values()):
        base += "#" + hashlib.sha1(json.dumps(stable, sort_keys=True, default=str).encode()).hexdigest()[:6]
    return base


def _safe_key(k: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in k)[:100]


def _options(t: dict) -> STTOptions:
    return STTOptions(device=t.get("device"), precision=t.get("precision") or "fp32",
                      batch_size=int(t.get("batch_size") or 1), model=t.get("model"),
                      diarization=False, extra=t.get("extra") or {})


def _run_once(t: dict, item: Item, cancel) -> dict:
    provider = get_stt(t["provider"])
    with ResourceSampler(0.5) as sampler:
        t0 = time.perf_counter()
        try:
            res, m = run_transcription(provider, item.wav, _options(t), _chunk_cfg(t), cancel,
                                       pre_cfg=_pre_cfg(t), post_cfg=_post_cfg(t))
            ok, err = True, None
        except AppError as e:
            if e.code == "cancelled":
                raise
            ok, err, res, m = False, {"code": e.code, "message": e.message}, None, None
        except Exception as e:  # noqa: BLE001
            ok, err, res, m = False, {"code": "error", "message": f"{type(e).__name__}: {e}"}, None, None
        wall = time.perf_counter() - t0
    out = {"item": item.id, "ok": ok, "error": err, "wall_s": round(wall, 3), "resources": sampler.summary()}
    if ok:
        model = res.model or t.get("model")
        pl = res.pipeline or {}
        out.update(text=res.text, raw_text=pl.get("raw_text", res.text), formatted_text=pl.get("formatted_text"),
                   raw_chunks=pl.get("raw_chunks"), segmentation_info=pl.get("segmentation_info"),
                   repaired_joins=pl.get("repaired_joins", 0), segments=res.segments, words_count=len(res.words),
                   metrics=m.to_dict(), usage=res.usage, model=model, device=res.device,
                   cost=cost_svc.estimate_request_cost(t["provider"], res.usage, model=model))
    return out


def _run_replay_once(t: dict, item: Item, cancel, speed: float, out_dir: Path) -> dict:
    """Runs on a job thread; the live pipeline itself runs on the server event loop."""
    from app.jobs.manager import manager
    from app.recording.session import run_replay
    if manager.loop is None:
        raise AppError("event loop not bound", code="not_ready")
    cfg = {"targets": [{**t, "id": "t"}], "confirm_cloud": True, "name": f"replay {item.id}"}
    t0 = time.perf_counter()
    try:
        fut = asyncio.run_coroutine_threadsafe(run_replay(item.wav, cfg, out_dir, speed, cancel), manager.loop)
        rep = fut.result()
        ok, err = True, None
    except AppError as e:
        if e.code == "cancelled":
            raise
        ok, err, rep = False, {"code": e.code, "message": e.message}, None
    except Exception as e:  # noqa: BLE001
        ok, err, rep = False, {"code": "error", "message": f"{type(e).__name__}: {e}"}, None
    out = {"item": item.id, "ok": ok, "error": err, "wall_s": round(time.perf_counter() - t0, 3), "resources": {}}
    if not ok:
        return out
    ts = rep["summary"]["targets"]["t"]
    if ts["status"] in ("failed", "ineligible"):
        return {**out, "ok": False, "error": {"code": "target_failed", "message": ts.get("reason")}}
    lat = ts["latency"]
    compute = (lat.get("mean_s") or 0) * (lat.get("count") or 0)
    audio_s = rep["audio_s"]
    first_text = next((e for e in rep["events"] if e.get("type") in ("partial", "final") and e.get("text")), None)
    metrics = {"audio_duration_s": audio_s, "processing_s": round(compute, 3),
               "rtf": round(compute / audio_s, 4) if audio_s else None,
               "rtf_definition": "sum of inference time / audio duration (replay at real-time pace)",
               "time_to_first_transcript_s": first_text["audio_s"] if first_text else None,
               "preprocess_s": 0.0, "api_calls": 0, "chunks_total": ts["chunks"], "chunk_latency": lat,
               "replay": {"speed": speed, "wall_s": rep["wall_s"], "finalization_lag": ts["finalization_lag"],
                          "time_to_final_after_stop_s": ts["time_to_final_after_stop_s"],
                          "partials": ts["partials"], "realtime": ts["realtime"],
                          "first_text_at_audio_s": first_text["audio_s"] if first_text else None,
                          "first_text_type": first_text["type"] if first_text else None}}
    finals = [e for e in rep["events"] if e.get("type") == "final"]
    out.update(text=ts["transcript"], raw_text=ts["transcript"], formatted_text=ts["formatted"],
               raw_chunks=[{"index": f["index"], "start": f["start"], "end": f["end"], "cut_reason": f.get("cut_reason"),
                            "text": f.get("raw_text", ""), "emitted_at_audio_s": f["audio_s"]} for f in finals],
               segments=[{"start": f["start"], "end": f["end"], "text": f.get("raw_text", "")} for f in finals
                         if f.get("raw_text")],
               metrics=metrics, usage={}, model=get_stt(t["provider"]).model_name, device=t.get("device"),
               cost={"usd": None}, replay_events=len(rep["events"]))
    return out


def _sha256(p: Path) -> str | None:
    try:
        from app.services.datasets import sha256_file
        return sha256_file(p)
    except OSError:
        return None


def resolve_items(source: dict, reference_text: str | None) -> list[Item]:
    from app.audio.io import wav_duration
    from app.services.transcription import validate_and_normalize
    st = source.get("type")
    if st in ("upload", "recording"):
        kind = "uploads" if st == "upload" else "recordings"
        d = store.entity_dir(kind, source["id"])
        meta = store.read_json(d / "metadata.json", {})
        if st == "upload":
            _, wav, _ = validate_and_normalize(d / meta["stored_name"], d)
            original = d / meta["stored_name"]
        else:
            wav = d / "original.wav"
            if not wav.exists():
                raise AppError("Recording not finalized", code="not_ready", status_code=409)
            original = wav
        prov = {"audio_sha256": _sha256(original), "reference_status": "unverified (typed for this run)"
                if reference_text else "none", "reference_version": None, "source": f"{st}:{source['id']}"}
        return [Item(source["id"], wav, reference_text, wav_duration(wav),
                     meta.get("filename") or meta.get("name", ""), reference_text, prov)]
    if st == "dataset":
        from app.services.datasets import load_manifest, scoring_reference
        items = load_manifest(source["name"])
        if source.get("id"):
            items = [i for i in items if i["id"] == source["id"]]
        limit = source.get("limit")
        if limit:
            items = items[: int(limit)]
        out = []
        for i in items:
            ref, prov = scoring_reference(i)
            prov.update(audio_sha256=i.get("audio_sha256"), source=f"dataset:{source['name']}/{i['id']}")
            pnc = i.get("text_pnc") or (ref if ref and any(c in ref for c in ".,?!") else None)
            if i.get("text_pnc"):
                prov["punctuated_reference"] = "text_pnc from the corpus mirror (origin not verified)"
            out.append(Item(i["id"], Path(i["audio_filepath"]), ref, float(i["duration"]), i.get("name") or i["id"],
                            pnc, prov))
        return out
    raise AppError("source.type must be upload | recording | dataset")


def _accuracy(runs: list[dict], items: list[Item]) -> dict:
    refs = {i.id: i.reference for i in items if i.reference}
    pncs = {i.id: i.reference_pnc for i in items if i.reference_pnc}
    if not refs:
        return {"available": False, "reason": "No usable reference transcript (missing, or only a machine-generated "
                                               "draft): WER/CER = N/A. Model outputs are never used as ground truth."}
    acc: dict = {}
    for mode in ("normalized", "strict"):
        pairs = []
        for r in runs:
            if r["item"] in refs:
                a = accuracy.normalize_text(refs[r["item"]], mode)
                if a:
                    pairs.append((a, accuracy.normalize_text(r["text"], mode)))
        if pairs:
            w = jiwer.process_words([p[0] for p in pairs], [p[1] for p in pairs])
            c = jiwer.process_characters([p[0] for p in pairs], [p[1] for p in pairs])
            nref = w.hits + w.substitutions + w.deletions
            acc[mode] = {"wer": round(w.wer, 4), "cer": round(c.cer, 4), "substitutions": w.substitutions,
                         "deletions": w.deletions, "insertions": w.insertions, "ref_words": nref,
                         "completeness": round((nref - w.deletions) / nref, 4) if nref else None,
                         "scored_runs": len(pairs)}
    # punctuation / sentence boundaries on aligned words, summed over runs (formatting-sensitive -> raw text)
    tot = {k: {"tp": 0, "fp": 0, "fn": 0} for k in ("sentence", "comma")}
    scored = 0
    for r in runs:
        if r["item"] in pncs:
            pa = accuracy.punctuation_aligned(pncs[r["item"]], r["text"])
            if pa.get("available"):
                scored += 1
                for k in tot:
                    for f in ("tp", "fp", "fn"):
                        tot[k][f] += pa[k][f]
    if scored:
        pa_out: dict = {"available": True, "scored_runs": scored, "method": "marks after aligned words"}
        for k, s in tot.items():
            p = s["tp"] / (s["tp"] + s["fp"]) if s["tp"] + s["fp"] else None
            rc = s["tp"] / (s["tp"] + s["fn"]) if s["tp"] + s["fn"] else None
            pa_out[k] = {**s, "precision": round(p, 4) if p is not None else None,
                         "recall": round(rc, 4) if rc is not None else None,
                         "f1": round(2 * p * rc / (p + rc), 4) if p and rc else None}
        acc["punctuation_aligned"] = pa_out
    else:
        acc["punctuation_aligned"] = {"available": False, "reason": "no punctuated reference"}
    dup = sum(len(accuracy.repeated_ngrams(r["text"], refs.get(r["item"]))) for r in runs if r["item"] in refs)
    acc["repeated_ngrams"] = dup
    acc["method"] = accuracy.METHOD
    acc["evaluation_version"] = accuracy.EVAL_VERSION
    acc["aggregation"] = "corpus-level (sum of errors / sum of reference words over all scored runs)"
    acc["reference_status"] = sorted({i.provenance.get("reference_status") or "?" for i in items if i.reference})
    return acc


def _aggregate(t: dict, runs: list[dict], items: list[Item]) -> dict:
    ok_runs = [r for r in runs if r["ok"]]
    agg: dict = {"target": t, "key": target_key(t), "runs": len(runs), "successful": len(ok_runs),
                 "failed": len(runs) - len(ok_runs), "errors": [r["error"] for r in runs if not r["ok"]][:5]}
    if not ok_runs:
        return agg
    total_audio = sum(r["metrics"]["audio_duration_s"] for r in ok_runs)
    total_proc = sum(r["metrics"]["processing_s"] for r in ok_runs)
    per_req = [r["metrics"]["processing_s"] for r in ok_runs]
    agg["rtf"] = round(total_proc / total_audio, 4) if total_audio else None
    agg["rtf_per_run"] = latency_stats([r["metrics"]["rtf"] for r in ok_runs if r["metrics"].get("rtf") is not None])
    agg["latency"] = latency_stats(per_req)
    agg["e2e_wall"] = latency_stats([r["wall_s"] for r in ok_runs if r.get("wall_s") is not None])
    agg["time_to_first_transcript"] = latency_stats([r["metrics"]["time_to_first_transcript_s"] for r in ok_runs
                                                     if r["metrics"].get("time_to_first_transcript_s") is not None])
    agg["preprocess_s_total"] = round(sum(r["metrics"].get("preprocess_s") or 0 for r in ok_runs), 3)
    agg["api_calls"] = sum(r["metrics"].get("api_calls") or 0 for r in ok_runs)
    agg["throughput_audio_s_per_s"] = round(total_audio / total_proc, 3) if total_proc else None
    agg["chunks"] = sum(r["metrics"].get("chunks_total") or 0 for r in ok_runs)
    agg["repaired_joins"] = sum(r.get("repaired_joins") or 0 for r in ok_runs)
    replays = [r["metrics"]["replay"] for r in ok_runs if r["metrics"].get("replay")]
    if replays:
        lags = [x["finalization_lag"].get("mean_s") for x in replays if x["finalization_lag"].get("mean_s") is not None]
        stab = [x["partials"]["stability_mean"] for x in replays if x["partials"].get("stability_mean") is not None]
        agg["live_metrics"] = {
            "finalization_lag_mean_s": round(statistics.fmean(lags), 3) if lags else None,
            "time_to_first_text_s": latency_stats([x["first_text_at_audio_s"] for x in replays
                                                   if x["first_text_at_audio_s"] is not None]),
            "time_to_final_after_stop_s": latency_stats([x["time_to_final_after_stop_s"] for x in replays
                                                         if x["time_to_final_after_stop_s"] is not None]),
            "partials": sum(x["partials"]["count"] for x in replays),
            "partial_stability_mean": round(statistics.fmean(stab), 3) if stab else None,
            "realtime": sorted({x["realtime"] for x in replays}), "speed": replays[0]["speed"]}
    res = [r["resources"] for r in ok_runs if r.get("resources", {}).get("samples")]
    if res:
        agg["resources"] = {
            "process_cpu_avg": round(statistics.fmean(x["process_cpu_avg"] for x in res), 1),
            "process_cpu_peak": max(x["process_cpu_peak"] for x in res),
            "process_cpu_avg_cores": round(statistics.fmean(x["process_cpu_avg_cores"] for x in res), 2),
            "system_cpu_avg": round(statistics.fmean(x["system_cpu_avg"] for x in res), 1),
            "rss_avg_bytes": int(statistics.fmean(x["rss_avg_bytes"] for x in res)),
            "rss_peak_bytes": max(x["rss_peak_bytes"] for x in res),
            "gpu_util_avg": round(statistics.fmean(x["gpu_util_avg"] for x in res if "gpu_util_avg" in x), 1)
            if any("gpu_util_avg" in x for x in res) else None,
            "gpu_util_peak": max((x.get("gpu_util_peak", 0) for x in res), default=None),
            "gpu_mem_used_peak_bytes": max((x.get("gpu_mem_used_peak_bytes", 0) for x in res), default=None),
            "torch_cuda_peak_allocated_bytes": max((x.get("torch_cuda_peak_allocated_bytes", 0) for x in res), default=None),
            "scope": "local backend process / local machine. For cloud providers this is the client only, "
                     "NOT the provider's inference resources.",
        }
    costs = [r["cost"]["usd"] for r in ok_runs if (r.get("cost") or {}).get("usd") is not None]
    agg["cost"] = {"usd_total": round(sum(costs), 6) if costs else None,
                   "usd_per_audio_hour": round(sum(costs) / total_audio * 3600, 4) if costs and total_audio else None,
                   "basis": (ok_runs[0].get("cost") or {}).get("basis"), "source": (ok_runs[0].get("cost") or {}).get("source")}
    tokens = {k: sum(int((r.get("usage") or {}).get(k) or 0) for r in ok_runs) for k in ("input_tokens", "output_tokens")
              if any((r.get("usage") or {}).get(k) for r in ok_runs)}
    if tokens:
        agg["tokens"] = tokens
    agg["accuracy"] = _accuracy(ok_runs, items)
    return agg


def _write_results(d: Path, run_id: str, cfg: dict, items: list[Item], targets: list[dict],
                   states: dict[str, dict], execution: str, mode: str, meta: dict) -> list[dict]:
    summary = []
    for t in targets:
        key = target_key(t)
        st = states.get(key, {"status": "skipped", "runs": []})
        agg = _aggregate(t, st["runs"], items)
        agg.update(status=st["status"], cold_start=st.get("cold_start"), warmup=st.get("warmup"),
                   concurrency=st.get("concurrency"), error=st.get("error"), label=pipeline_label(t, execution),
                   eligibility=st.get("eligibility"))
        summary.append(agg)
        pdir = d / "providers" / _safe_key(key)
        store.write_json(pdir / "runs.json", st["runs"])
        first_ok = next((r for r in st["runs"] if r["ok"]), None)
        if first_ok:
            store.write_text(pdir / "transcript.txt", first_ok["text"])
            store.write_text(pdir / "transcript_raw.txt", first_ok.get("raw_text") or first_ok["text"])
            if first_ok.get("formatted_text"):
                store.write_text(pdir / "transcript_formatted.txt", first_ok["formatted_text"])
    report = {"run_id": run_id, "mode": mode, "execution": execution, "items": meta["items"], "targets": summary,
              "reference_text": cfg.get("reference_text"), "completed_at": store.now_iso(),
              "evaluation_version": accuracy.EVAL_VERSION,
              "reproducibility": {"items": [{"id": i.id, **i.provenance, "duration_s": round(i.duration_s, 3)}
                                            for i in items],
                                  "normalization": accuracy.METHOD, "evaluation_version": accuracy.EVAL_VERSION},
              "contention_warning": _contention_warning(execution, mode)}
    store.write_json(d / "results.json", report)
    store.write_text(d / "metrics.csv", to_csv(summary))
    store.write_text(d / "report.md", to_markdown(report, store.read_json(d / "system-info.json", {}), cfg))
    return summary


def _contention_warning(execution: str, mode: str) -> str | None:
    if execution == "live":
        return ("live benchmark: all targets ran at the same time on the same machine; speed numbers include "
                "contention and are not comparable with independent (sequential) runs")
    if mode == "parallel":
        return "parallel mode: targets competed for resources; speed numbers are not comparable with sequential runs"
    return None


def run_benchmark(job: Job, run_id: str, cfg: dict) -> dict:
    d = store.entity_dir("benchmarks", run_id, create=True)
    items = resolve_items(cfg["source"], cfg.get("reference_text"))
    targets: list[dict] = cfg["targets"]
    execution = cfg.get("execution", "file")
    repeats, warmups = int(cfg.get("repeats", 1)), int(cfg.get("warmup_runs", 0))
    if execution == "replay":
        warmups = 0  # replay is real time: warm-up would double the wall time; model load is done at start
    mode, conc = cfg.get("mode", "sequential"), int(cfg.get("concurrency", 1))
    if execution == "replay":
        mode = "sequential"
    store.write_json(d / "configuration.json", cfg)
    store.write_json(d / "system-info.json", system_info())
    meta = store.read_json(d / "metadata.json", {})
    meta.update(status="running", started_at=store.now_iso(), execution=execution,
                items=[{"id": i.id, "name": i.name, "duration_s": round(i.duration_s, 3),
                        "has_reference": bool(i.reference)} for i in items],
                total_audio_s=round(sum(i.duration_s for i in items), 3))
    store.write_json(d / "metadata.json", meta)
    total_steps = len(targets) * len(items) * (repeats + warmups)
    done = [0]
    lock = threading.Lock()
    results: dict[str, dict] = {}

    def step(msg: str):
        with lock:
            done[0] += 1
            job.report(done[0], total_steps, msg)

    def run_target(t: dict) -> None:
        key = target_key(t)
        provider = get_stt(t["provider"])
        state = {"status": "running", "cold_start": None, "warmup": [], "runs": []}
        results[key] = state
        job.report(message=f"{key}: starting", targets={k: v["status"] for k, v in results.items()})
        try:
            if provider.provider_type == "local":
                if cfg.get("measure_cold_start") and hasattr(provider, "unload"):
                    provider.unload()
                cold, secs = provider.ensure_loaded(t.get("device"))
                state["cold_start"] = {"happened": cold, "load_s": round(secs, 3),
                                       "metrics": getattr(provider, "metrics", None),
                                       "note": "model load measured separately; excluded from RTF"}
            for w in range(warmups):
                for it in items:
                    job.cancel.raise_if_cancelled()
                    r = _run_once(t, it, job.cancel)
                    state["warmup"].append({k: r.get(k) for k in ("item", "ok", "wall_s", "error")})
                    step(f"{key}: warm-up {w + 1}/{warmups}")
            for rep in range(repeats):
                if execution == "replay":
                    for it in items:
                        job.cancel.raise_if_cancelled()
                        out_dir = d / "replay" / _safe_key(key) / f"{_safe_key(it.id)}_r{rep}"
                        r = _run_replay_once(t, it, job.cancel, float(cfg.get("replay_speed") or 1.0), out_dir)
                        r["repeat"] = rep
                        state["runs"].append(r)
                        step(f"{key}: replay {rep + 1}/{repeats} item {it.name}")
                elif mode == "concurrency" and conc > 1:
                    with ThreadPoolExecutor(max_workers=conc) as ex:
                        t0 = time.perf_counter()
                        futs = [ex.submit(_run_once, t, it, job.cancel) for it in items for _ in range(conc)]
                        runs = [f.result() for f in futs]
                        wall = time.perf_counter() - t0
                    for r in runs:
                        r["repeat"] = rep
                    state["runs"].extend(runs)
                    audio = sum(it.duration_s for it in items) * conc
                    state.setdefault("concurrency", []).append({
                        "concurrency": conc, "wall_s": round(wall, 3), "requests": len(runs),
                        "requests_per_s": round(len(runs) / wall, 3), "audio_s_per_wall_s": round(audio / wall, 3)})
                    for _ in items:
                        step(f"{key}: repeat {rep + 1}/{repeats} x{conc}")
                else:
                    for it in items:
                        job.cancel.raise_if_cancelled()
                        r = _run_once(t, it, job.cancel)
                        r["repeat"] = rep
                        state["runs"].append(r)
                        step(f"{key}: run {rep + 1}/{repeats} item {it.name}")
            state["status"] = "completed" if any(r["ok"] for r in state["runs"]) else "failed"
        except AppError as e:
            state["status"] = "cancelled" if e.code == "cancelled" else "failed"
            state["error"] = {"code": e.code, "message": e.message}
        except Exception as e:  # noqa: BLE001 - one failing target never stops the others
            state["status"] = "failed"
            state["error"] = {"code": "error", "message": f"{type(e).__name__}: {e}"}
        job.report(message=f"{key}: {state['status']}", targets={k: v["status"] for k, v in results.items()})

    if mode == "parallel":
        with ThreadPoolExecutor(max_workers=len(targets)) as ex:
            list(ex.map(run_target, targets))
    else:
        for t in targets:
            if job.cancel.cancelled:
                break
            run_target(t)

    summary = _write_results(d, run_id, cfg, items, targets, results, execution, mode, meta)
    meta.update(status="cancelled" if job.cancel.cancelled else "completed", completed_at=store.now_iso(),
                summary=_meta_summary(summary))
    store.write_json(d / "metadata.json", meta)
    if job.cancel.cancelled:  # partial results are saved above; the job itself ends as "cancelled"
        raise AppError("Benchmark cancelled; partial results saved", code="cancelled", status_code=409)
    return {"benchmark_id": run_id}


def _meta_summary(summary: list[dict]) -> list[dict]:
    return [{"key": s["key"], "label": s.get("label"), "status": s["status"], "rtf": s.get("rtf"),
             "wer": (s.get("accuracy") or {}).get("normalized", {}).get("wer"),
             "cer": (s.get("accuracy") or {}).get("normalized", {}).get("cer")} for s in summary]


# ---------------------------------------------------------------- live benchmark -> benchmark run
def create_from_live(recording_id: str, name: str | None = None, reference_text: str | None = None) -> str:
    """Turn a finished Live Benchmark session into a benchmark run (execution='live'). Nothing is re-inferred:
    the transcripts are exactly what each target produced while the user was speaking."""
    rd = store.entity_dir("recordings", recording_id)
    meta_r = store.read_json(rd / "metadata.json", {})
    if meta_r.get("status") != "completed":
        raise AppError("Recording is not finished", code="not_ready", status_code=409)
    wav = rd / "original.wav"
    from app.audio.io import wav_duration
    duration = wav_duration(wav)
    item = Item(recording_id, wav, reference_text, duration, meta_r.get("name") or recording_id, reference_text,
                {"audio_sha256": _sha256(wav), "source": f"recording:{recording_id}",
                 "reference_status": "unverified (typed for this run)" if reference_text else "none",
                 "reference_version": None})
    run_id = store.new_id()
    d = store.entity_dir("benchmarks", run_id, create=True)
    targets, states = [], {}
    for tdesc in meta_r.get("targets") or []:
        t = {k: tdesc.get(k) for k in ("label", "provider", "device", "precision", "live", "postprocessing",
                                       "preprocessing")}
        t["id"] = tdesc.get("id")
        tsum = store.read_json(rd / "targets" / _safe_key(tdesc.get("id") or "main") / "summary.json") or \
            (meta_r.get("summary") or {}).get("targets", {}).get(tdesc.get("id"), {})
        targets.append(t)
        ok = tsum.get("status") == "completed"
        lat = tsum.get("latency") or {}
        compute = (lat.get("mean_s") or 0) * (lat.get("count") or 0)
        run = {"item": item.id, "ok": ok, "repeat": 0, "wall_s": None, "resources": {},
               "error": None if ok else {"code": tsum.get("status") or "failed", "message": tsum.get("reason")}}
        if ok:
            run.update(text=tsum.get("transcript", ""), raw_text=tsum.get("transcript", ""),
                       formatted_text=tsum.get("formatted"), usage={}, cost={"usd": None},
                       metrics={"audio_duration_s": duration, "processing_s": round(compute, 3),
                                "rtf": round(compute / duration, 4) if duration else None,
                                "time_to_first_transcript_s": tsum.get("time_to_first_final_s"),
                                "preprocess_s": 0, "api_calls": 0, "chunks_total": tsum.get("chunks"),
                                "replay": {"speed": 1.0, "wall_s": None, "finalization_lag": tsum.get("finalization_lag") or {},
                                           "time_to_final_after_stop_s": tsum.get("time_to_final_after_stop_s"),
                                           "partials": tsum.get("partials") or {"count": 0}, "realtime": tsum.get("realtime"),
                                           "first_text_at_audio_s": tsum.get("time_to_first_final_s"),
                                           "first_text_type": "final"}})
        states[target_key(t)] = {"status": "completed" if ok else (tsum.get("status") or "failed"),
                                 "runs": [run], "eligibility": tsum.get("reason")}
    cfg = {"name": name or meta_r.get("name"), "source": {"type": "recording", "id": recording_id},
           "reference_text": reference_text, "targets": targets, "execution": "live", "repeats": 1,
           "warmup_runs": 0, "mode": "parallel"}
    store.write_json(d / "configuration.json", cfg)
    store.write_json(d / "system-info.json", system_info())
    meta = {"id": run_id, "created_at": store.now_iso(), "status": "completed", "name": cfg["name"],
            "source": cfg["source"], "mode": "parallel", "execution": "live",
            "targets": [pipeline_label(t, "live") for t in targets], "repeats": 1, "warmup_runs": 0,
            "items": [{"id": item.id, "name": item.name, "duration_s": round(duration, 3),
                       "has_reference": bool(reference_text)}], "total_audio_s": round(duration, 3)}
    summary = _write_results(d, run_id, cfg, [item], targets, states, "live", "parallel", meta)
    meta["summary"] = _meta_summary(summary)
    meta["completed_at"] = store.now_iso()
    store.write_json(d / "metadata.json", meta)
    return run_id


# ---------------------------------------------------------------- post-hoc reference
def apply_reference(run_id: str, reference_text: str, item_id: str | None = None) -> dict:
    """Score an existing run against a reference entered afterwards. Transcripts are not re-generated and the
    previous results file is kept (results.v{n}.json); the reference is stored with the run."""
    d = store.entity_dir("benchmarks", run_id)
    cfg = store.read_json(d / "configuration.json", {})
    prev = store.read_json(d / "results.json")
    if not prev:
        raise AppError("Run has no results yet", code="not_ready", status_code=409)
    meta = store.read_json(d / "metadata.json", {})
    items_meta = meta.get("items") or []
    if not items_meta:
        raise AppError("Run has no items")
    target_item = item_id or items_meta[0]["id"]
    if cfg.get("source", {}).get("type") == "dataset" and not item_id:
        raise AppError("dataset runs use the dataset references; edit them in Test Datasets")
    n = len(list(d.glob("results.v*.json"))) + 1
    store.write_json(d / f"results.v{n}.json", prev)
    refs = store.read_json(d / "references.json", {"versions": []})
    refs["versions"].append({"version": len(refs["versions"]) + 1, "item": target_item, "text": reference_text,
                             "status": "unverified (typed for this run)", "created_at": store.now_iso()})
    store.write_json(d / "references.json", refs)
    cfg["reference_text"] = reference_text
    store.write_json(d / "configuration.json", cfg)
    prov_items = {x["id"]: x for x in (prev.get("reproducibility") or {}).get("items", [])}
    items = [Item(m["id"], Path("."), reference_text if m["id"] == target_item else None, m["duration_s"], m["name"],
                  reference_text if m["id"] == target_item else None,
                  {**prov_items.get(m["id"], {}), "reference_status": "unverified (typed for this run)",
                   "reference_version": len(refs["versions"])}) for m in items_meta]
    targets = [s["target"] for s in prev["targets"]]
    states = {}
    for s in prev["targets"]:
        runs = store.read_json(d / "providers" / _safe_key(s["key"]) / "runs.json", [])
        states[s["key"]] = {"status": s["status"], "runs": runs, "cold_start": s.get("cold_start"),
                            "warmup": s.get("warmup"), "concurrency": s.get("concurrency"), "error": s.get("error"),
                            "eligibility": s.get("eligibility")}
    for m in items_meta:
        m["has_reference"] = m["id"] == target_item or m.get("has_reference")
    summary = _write_results(d, run_id, cfg, items, targets, states, prev.get("execution", "file"),
                             prev.get("mode", "sequential"), meta)
    meta["summary"] = _meta_summary(summary)
    store.write_json(d / "metadata.json", meta)
    return store.read_json(d / "results.json")


def run_analysis(run_id: str, key: str, item_id: str | None = None) -> dict:
    """Aligned error analysis of one target on one item (first successful run)."""
    d = store.entity_dir("benchmarks", run_id)
    runs = store.read_json(d / "providers" / _safe_key(key) / "runs.json")
    if runs is None:
        raise AppError("unknown target", code="not_found", status_code=404)
    run = next((r for r in runs if r.get("ok") and (item_id is None or r["item"] == item_id)), None)
    if not run:
        return {"available": False, "reason": "no successful run for this item"}
    cfg = store.read_json(d / "configuration.json", {})
    ref = None
    if cfg.get("source", {}).get("type") == "dataset":
        from app.services.datasets import load_manifest, scoring_reference
        it = next((i for i in load_manifest(cfg["source"]["name"]) if i["id"] == run["item"]), None)
        if it:
            ref, _ = scoring_reference(it)
    else:
        ref = cfg.get("reference_text")
    out = {"item": run["item"], "hypothesis": run["text"], "raw_text": run.get("raw_text"),
           "formatted_text": run.get("formatted_text"), "raw_chunks": run.get("raw_chunks"),
           "segmentation_info": run.get("segmentation_info"), "reference": ref}
    out["analysis"] = accuracy.error_analysis(ref, run["text"]) if ref else \
        {"available": False, "reason": "no reference transcript"}
    return out


CSV_FIELDS = ["key", "label", "provider", "device", "precision", "chunking", "preprocessing", "postprocessing", "status",
              "runs", "successful", "failed", "wer_normalized", "cer_normalized", "wer_strict", "cer_strict",
              "substitutions", "deletions", "insertions", "completeness", "sentence_f1", "comma_f1",
              "repeated_ngrams", "rtf", "latency_mean_s", "latency_p50_s",
              "latency_p95_s", "latency_count", "ttft_mean_s", "cold_start_load_s", "process_cpu_avg",
              "process_cpu_peak", "rss_peak_mb", "gpu_util_avg", "vram_peak_mb", "api_calls", "cost_usd_total",
              "cost_usd_per_audio_hour"]


def _row(s: dict) -> dict:
    t = s["target"]
    acc = s.get("accuracy") or {}
    res = s.get("resources") or {}
    lat = s.get("latency") or {}
    mb = lambda b: round(b / 2**20, 1) if b else None  # noqa: E731
    pa = acc.get("punctuation_aligned") or {}
    nm = acc.get("normalized") or {}
    return {"key": s["key"], "label": s.get("label"), "provider": t["provider"], "device": t.get("device"),
            "precision": t.get("precision"), "chunking": _chunk_cfg(t).label(),
            "preprocessing": _pre_cfg(t).label(), "postprocessing": _post_cfg(t).label(),
            "status": s.get("status"), "runs": s["runs"],
            "successful": s["successful"], "failed": s["failed"],
            "substitutions": nm.get("substitutions"), "deletions": nm.get("deletions"),
            "insertions": nm.get("insertions"), "completeness": nm.get("completeness"),
            "sentence_f1": (pa.get("sentence") or {}).get("f1"), "comma_f1": (pa.get("comma") or {}).get("f1"),
            "repeated_ngrams": acc.get("repeated_ngrams"),
            "wer_normalized": acc.get("normalized", {}).get("wer"), "cer_normalized": acc.get("normalized", {}).get("cer"),
            "wer_strict": acc.get("strict", {}).get("wer"), "cer_strict": acc.get("strict", {}).get("cer"),
            "rtf": s.get("rtf"), "latency_mean_s": lat.get("mean_s"), "latency_p50_s": lat.get("p50_s"),
            "latency_p95_s": lat.get("p95_s"), "latency_count": lat.get("count"),
            "ttft_mean_s": (s.get("time_to_first_transcript") or {}).get("mean_s"),
            "cold_start_load_s": (s.get("cold_start") or {}).get("load_s") if (s.get("cold_start") or {}).get("happened") else None,
            "process_cpu_avg": res.get("process_cpu_avg"), "process_cpu_peak": res.get("process_cpu_peak"),
            "rss_peak_mb": mb(res.get("rss_peak_bytes")), "gpu_util_avg": res.get("gpu_util_avg"),
            "vram_peak_mb": mb(res.get("torch_cuda_peak_allocated_bytes")), "api_calls": s.get("api_calls"),
            "cost_usd_total": (s.get("cost") or {}).get("usd_total"),
            "cost_usd_per_audio_hour": (s.get("cost") or {}).get("usd_per_audio_hour")}


def to_csv(summary: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_FIELDS)
    w.writeheader()
    for s in summary:
        w.writerow(_row(s))
    return buf.getvalue()


def to_markdown(report: dict, sysinfo: dict, cfg: dict) -> str:
    na = lambda v: "N/A" if v is None else v  # noqa: E731
    lines = [f"# Benchmark report {report['run_id']}", "",
             f"- Completed: {report.get('completed_at')}",
             f"- Execution: {report.get('execution', 'file')} (file = offline as fast as possible; replay = real-time "
             f"feed through the live pipeline; live = microphone, all targets at once)", f"- Mode: {report['mode']}",
             f"- Evaluation version: {report.get('evaluation_version')}",
             f"- Repeats: {cfg.get('repeats', 1)}, warm-up runs: {cfg.get('warmup_runs', 0)}, concurrency: {cfg.get('concurrency', 1)}",
             f"- Items: {len(report['items'])}, total audio: {round(sum(i['duration_s'] for i in report['items']), 1)} s",
             f"- Machine: {sysinfo.get('cpu_model')} ({sysinfo.get('physical_cores')}C/{sysinfo.get('logical_cores')}T), "
             f"RAM {round((sysinfo.get('ram_total_bytes') or 0) / 2**30, 1)} GB, GPU: "
             f"{', '.join(g['name'] for g in sysinfo.get('gpus', [])) or 'none'}",
             f"- Versions: {json.dumps(sysinfo.get('versions', {}))}", ""]
    if report.get("contention_warning"):
        lines += [f"> WARNING: {report['contention_warning']}", ""]
    lines += ["## Quality (primary)", "",
              "| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |",
              "|---|---|---|---|---|---|---|---|---|"]
    for s in report["targets"]:
        r = _row(s)
        lines.append(f"| {r['label'] or r['key']} | {r['status']} | {na(r['wer_normalized'])} | {na(r['cer_normalized'])} | "
                     f"{na(r['substitutions'])} / {na(r['deletions'])} / {na(r['insertions'])} | {na(r['completeness'])} | "
                     f"{na(r['sentence_f1'])} | {na(r['comma_f1'])} | {na(r['repeated_ngrams'])} |")
    lines += ["", "## Pipelines", "", "| Target | Segmentation | Preprocessing | Post-processing |", "|---|---|---|---|"]
    for s in report["targets"]:
        r = _row(s)
        lines.append(f"| {r['label'] or r['key']} | {r['chunking']} | {r['preprocessing']} | {r['postprocessing']} |")
    lines += ["", "## Reproducibility", "", "| Item | Audio SHA-256 | Reference version | Reference status |",
              "|---|---|---|---|"]
    for it in (report.get("reproducibility") or {}).get("items", [])[:200]:
        lines.append(f"| {it['id']} | {(it.get('audio_sha256') or 'N/A')[:16]}… | {na(it.get('reference_version'))} | "
                     f"{na(it.get('reference_status'))} |")
    lines += ["", "## Technical details (secondary)", ""]
    lines += ["| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in report["targets"]:
        r = _row(s)
        lines.append(f"| {r['key']} | {r['status']} | {na(r['wer_normalized'])} | {na(r['cer_normalized'])} | "
                     f"{na(r['wer_strict'])} | {na(r['rtf'])} | {na(r['latency_mean_s'])} ({r['latency_count']}) | "
                     f"{na(r['latency_p95_s'])} | {na(r['cold_start_load_s'])} | {na(r['process_cpu_avg'])} | "
                     f"{na(r['rss_peak_mb'])} | {na(r['vram_peak_mb'])} | {na(r['cost_usd_per_audio_hour'])} |")
    lines += ["", "## Method", "",
              f"- Accuracy: {accuracy.METHOD}. Corpus-level aggregation.",
              "- RTF = processing time / audio duration, excluding model load (cold start reported separately).",
              "- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.",
              "- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).",
              "- Punctuation: marks after aligned words (classes sentence end, comma); only with a punctuated reference.",
              "- Repeats: immediately repeated n-grams not present in the reference (overlap/retry duplication candidates).",
              "", "## Limitations", "",
              "- One dataset is not enough to rank engines; read speech, one speaker and clean audio give optimistic numbers.",
              "- Draft (machine-generated) references are never scored; unverified references are labelled as such.",
              "- Live/replay speed numbers depend on what else ran on the machine at the same time.", ""]
    for s in report["targets"]:
        if s.get("errors"):
            lines += [f"### Errors: {s['key']}", "", *[f"- {e}" for e in s["errors"]], ""]
    return "\n".join(lines)
