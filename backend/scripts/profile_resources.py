"""Per-model / per-method resource profiler (RAM, CPU, GPU memory).

Why a separate tool: the benchmark runner samples the RSS of the whole backend process, which also holds every
other model that was loaded earlier, so a per-model number there is polluted. Here every (model, device, method)
runs in a FRESH python process, so:

  baseline      RSS after importing the app, before any model is loaded
  after_load    RSS after the model is loaded and idle            -> model footprint = after_load - baseline
  peak          highest RSS (incl. child processes such as ffmpeg) while transcribing (50 ms sampling, plus the
                OS-reported peak working set on Windows)           -> inference working set = peak - after_load
  CPU           process CPU over the inference only (100% = 1 logical core)
  GPU           torch peak allocated/reserved for the process (CUDA targets only)

Usage (from backend/):
  .venv/Scripts/python.exe scripts/profile_resources.py --seconds 60 --out ../benchmark-data/resource-profile
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

MB = 1024 * 1024
ROOT = Path(__file__).resolve().parents[1]
DS = ROOT.parent / "data" / "datasets" / "vivos-50-concat"
if not DS.exists():  # fresh checkout: use the copy versioned in git
    DS = ROOT.parent / "benchmark-data" / "datasets" / "vivos-50-concat"
DEFAULT_AUDIO = DS / "audio" / "vivos_50_concat.wav"
DEFAULT_REF = DS / "manifest.jsonl"  # first line holds the reference "text" of the whole file


# ------------------------------------------------------------------ child: one target in a fresh process
def _tree_rss(proc) -> int:
    total = proc.memory_info().rss
    try:
        for c in proc.children(recursive=True):
            try:
                total += c.memory_info().rss
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    return total


def child(target: dict, wav: str, reference: str = "") -> dict:
    import psutil
    sys.path.insert(0, str(ROOT))
    from app.benchmark.runner import _chunk_cfg, _options, _post_cfg, _pre_cfg
    from app.providers.registry import get_stt
    from app.services.transcription import run_transcription

    proc = psutil.Process(os.getpid())
    provider = get_stt(target["provider"])
    baseline = _tree_rss(proc)

    t0 = time.perf_counter()
    opts = _options(target)
    provider.ensure_loaded(target.get("device"))
    load_s = time.perf_counter() - t0
    time.sleep(0.5)
    after_load = _tree_rss(proc)
    peak_load = proc.memory_info().peak_wset if hasattr(proc.memory_info(), "peak_wset") else after_load

    samples: list[tuple[int, float]] = []
    stop = threading.Event()

    def sample():
        while not stop.wait(0.05):
            samples.append((_tree_rss(proc), proc.cpu_percent(None)))

    proc.cpu_percent(None)
    ct0 = proc.cpu_times()
    th = threading.Thread(target=sample, daemon=True)
    th.start()
    t1 = time.perf_counter()
    err = None
    text = ""
    try:
        res, m = run_transcription(provider, Path(wav), opts, _chunk_cfg(target), None,
                                   pre_cfg=_pre_cfg(target), post_cfg=_post_cfg(target))
        text = res.text
        metrics = m.to_dict()
    except Exception as e:  # noqa: BLE001
        err, metrics = f"{type(e).__name__}: {e}", {}
    infer_s = time.perf_counter() - t1
    stop.set()
    th.join(timeout=2)
    ct1 = proc.cpu_times()
    cpu_avg = 100.0 * ((ct1.user + ct1.system) - (ct0.user + ct0.system)) / max(infer_s, 1e-6)  # 100% = 1 core
    peak_sampled = max([s[0] for s in samples] + [after_load])
    peak_os = proc.memory_info().peak_wset if hasattr(proc.memory_info(), "peak_wset") else 0
    peak = max(peak_sampled, peak_os)
    acc = {}
    if reference and not err:
        from app.benchmark.accuracy import full_evaluation
        ev = full_evaluation(reference, text)
        if ev.get("available"):
            acc = {"wer": ev["normalized"]["wer"], "cer": ev["normalized"]["cer"]}
    out = {**acc, "ok": err is None, "error": err, "baseline_mb": baseline / MB, "after_load_mb": after_load / MB,
           "peak_mb": peak / MB, "peak_os_mb": peak_os / MB, "peak_during_load_mb": peak_load / MB,
           "model_mb": (after_load - baseline) / MB, "infer_extra_mb": (peak - after_load) / MB,
           "load_s": load_s, "infer_s": infer_s, "cpu_avg_pct": cpu_avg,
           "cpu_peak_pct": max([s[1] for s in samples] or [0.0]), "samples": len(samples),
           "words": len(text.split()), "metrics": {k: metrics.get(k) for k in ("rtf", "audio_duration_s", "chunks")}}
    try:
        import torch
        if torch.cuda.is_available() and target.get("device") == "cuda":
            out["gpu_peak_alloc_mb"] = torch.cuda.max_memory_allocated() / MB
            out["gpu_peak_reserved_mb"] = torch.cuda.max_memory_reserved() / MB
    except Exception:  # noqa: BLE001
        pass
    return out


# ------------------------------------------------------------------ parent: orchestration + report
def cut_wav(src: Path, dst: Path, seconds: float) -> None:
    with wave.open(str(src), "rb") as r:
        n = min(r.getnframes(), int(seconds * r.getframerate()))
        frames = r.readframes(n)
        with wave.open(str(dst), "wb") as w:
            w.setparams(r.getparams())
            w.writeframes(frames)


def build_targets(models: list[tuple[str, str, str]], method_ids: list[str] | None) -> list[dict]:
    sys.path.insert(0, str(ROOT))
    from app.benchmark.presets import all_presets
    methods, seen = [], set()
    for p in all_presets():
        if p["id"] not in ("segmentation", "merge", "text", "preprocessing"):
            continue
        if method_ids and p["id"] not in method_ids:
            continue
        for t in p["targets"]:
            key = json.dumps({k: t.get(k) for k in ("chunking", "preprocessing", "postprocessing")}, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            methods.append({"group": p["id"], **t})
    out = []
    for name, provider, device in models:
        for m in methods:
            out.append({**m, "provider": provider, "device": device, "model_label": name})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--child", help="internal: JSON target")
    ap.add_argument("--wav")
    ap.add_argument("--ref", default="", help="reference text file (child)")
    ap.add_argument("--reference", default=str(DEFAULT_REF), help="manifest.jsonl with reference text")
    ap.add_argument("--audio", default=str(DEFAULT_AUDIO))
    ap.add_argument("--seconds", type=float, default=0, help="0 = whole file (needed for WER)")
    ap.add_argument("--out", default=str(ROOT.parent / "benchmark-data" / "resource-profile"))
    ap.add_argument("--models", default="torch-cpu,torch-cuda,onnx-cpu")
    ap.add_argument("--methods", default="", help="comma list of preset groups: segmentation,merge,text,preprocessing")
    a = ap.parse_args()

    if a.child:
        print("@@RESULT@@" + json.dumps(child(json.loads(a.child), a.wav, Path(a.ref).read_text(encoding="utf-8") if a.ref else "")))
        return

    catalog = {"torch-cpu": ("Parakeet CTC 0.6B vi (PyTorch/NeMo) CPU", "parakeet-ctc-0.6b-vi", "cpu"),
               "torch-cuda": ("Parakeet CTC 0.6B vi (PyTorch/NeMo) GPU", "parakeet-ctc-0.6b-vi", "cuda"),
               "onnx-cpu": ("Parakeet CTC 0.6B vi (ONNX Runtime) CPU", "parakeet-ctc-0.6b-vi-onnx", "cpu")}
    models = [catalog[k] for k in a.models.split(",") if k]
    targets = build_targets(models, [m for m in a.methods.split(",") if m] or None)
    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    reference = ""
    if a.reference and a.seconds <= 0:
        reference = json.loads(Path(a.reference).read_text(encoding="utf-8").splitlines()[0]).get("text", "")
    ref_file = out_dir / "reference.txt"
    ref_file.write_text(reference, encoding="utf-8")
    if a.seconds > 0:
        wav = out_dir / f"clip_{int(a.seconds)}s.wav"
        cut_wav(Path(a.audio), wav, a.seconds)
    else:
        wav = Path(a.audio)
    with wave.open(str(wav), "rb") as r:
        audio_s = r.getnframes() / r.getframerate()
    env = {**os.environ, "TMP": str(ROOT / ".tmp"), "TEMP": str(ROOT / ".tmp"), "PYTHONIOENCODING": "utf-8"}
    results_path = out_dir / "results.jsonl"
    done = {}
    if results_path.exists():
        for line in results_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done[(r["model_label"], r["label"])] = r
    print(f"{len(targets)} runs, audio {audio_s:.0f}s, resume={len(done)} done", flush=True)
    for i, t in enumerate(targets, 1):
        k = (t["model_label"], t["label"])
        if k in done and done[k].get("ok"):
            continue
        print(f"[{i}/{len(targets)}] {t['model_label']} | {t['group']}: {t['label']}", flush=True)
        p = subprocess.run([sys.executable, "-I", __file__, "--child", json.dumps(t), "--wav", str(wav), "--ref", str(ref_file) if reference else ""],
                           capture_output=True, text=True, env={**env, "PYTHONPATH": str(ROOT)}, cwd=str(ROOT),
                           encoding="utf-8", errors="replace")
        line = next((ln for ln in p.stdout.splitlines() if ln.startswith("@@RESULT@@")), None)
        if line:
            r = json.loads(line[len("@@RESULT@@"):])
        else:
            r = {"ok": False, "error": f"process exit {p.returncode}: {(p.stderr or '')[-300:]}"}
        r.update(model_label=t["model_label"], label=t["label"], group=t["group"], seconds=audio_s)
        with results_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("   ->", "OK peak %.0f MB, model %.0f MB, infer %.1fs" % (r["peak_mb"], r["model_mb"], r["infer_s"])
              if r.get("ok") else "FAIL " + str(r.get("error"))[:150], flush=True)
    print("done ->", results_path)


if __name__ == "__main__":
    main()
