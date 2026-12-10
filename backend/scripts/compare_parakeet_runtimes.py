"""Compare Parakeet on PyTorch/NeMo vs ONNX Runtime: load time, peak RAM, speed, transcript equality.

Each runtime runs in its own subprocess (clean RSS). Usage (from backend/):
    .venv/Scripts/python scripts/compare_parakeet_runtimes.py
Writes ../artifacts/parakeet_onnx_vs_pytorch.json
"""
from __future__ import annotations

import glob
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parent / "data"
SHORT = sorted(glob.glob(str(DATA / "datasets" / "vivos-test" / "audio" / "*.wav")))[:20]
LONG = sorted(glob.glob(str(DATA / "datasets" / "vivos-50-concat" / "**" / "*.wav"), recursive=True))[:1]


def worker(provider_id: str) -> None:
    import threading

    import psutil
    import soundfile as sf

    sys.path.insert(0, str(ROOT))
    from app.providers.registry import get_stt
    from app.providers.stt.base import STTOptions

    proc = psutil.Process()
    peak = {"rss": proc.memory_info().rss}
    stop = False

    def sample() -> None:
        while not stop:
            peak["rss"] = max(peak["rss"], proc.memory_info().rss)
            time.sleep(0.05)

    th = threading.Thread(target=sample, daemon=True)
    th.start()
    t0 = time.perf_counter()
    p = get_stt(provider_id)
    p.ensure_loaded("cpu")
    load_s = time.perf_counter() - t0
    rss_loaded = proc.memory_info().rss
    out = {"provider": provider_id, "load_s": round(load_s, 2), "files": []}
    opts = STTOptions(device="cpu")
    for f in SHORT[:1]:  # warm-up run, not measured
        x, sr = sf.read(f, dtype="float32")
        p.transcribe(x, sr, opts)
    for f in SHORT + LONG:
        x, sr = sf.read(f, dtype="float32")
        t = time.perf_counter()
        r = p.transcribe(x, sr, opts)
        dt = time.perf_counter() - t
        out["files"].append({"file": Path(f).name, "audio_s": round(len(x) / sr, 2), "infer_s": round(dt, 3),
                             "text": r.text, "n_words_ts": len(r.words)})
    stop = True
    th.join()
    out["rss_after_load_mb"] = round(rss_loaded / 2**20)
    out["peak_rss_mb"] = round(peak["rss"] / 2**20)
    print("RESULT_JSON " + json.dumps(out, ensure_ascii=False))


def main() -> None:
    runs = {}
    for pid in ("parakeet-ctc-0.6b-vi-onnx", "parakeet-ctc-0.6b-vi"):
        print(f"== {pid}", flush=True)
        r = subprocess.run([sys.executable, __file__, "--worker", pid], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(ROOT))
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("RESULT_JSON ")), None)
        if not line:
            print(r.stdout[-2000:], r.stderr[-3000:])
            raise SystemExit(f"{pid} failed")
        runs[pid] = json.loads(line[len("RESULT_JSON "):])
    o, t = runs["parakeet-ctc-0.6b-vi-onnx"], runs["parakeet-ctc-0.6b-vi"]
    same = sum(a["text"] == b["text"] for a, b in zip(o["files"], t["files"]))

    def agg(run, files):
        a = sum(f["audio_s"] for f in files)
        i = sum(f["infer_s"] for f in files)
        return {"audio_s": round(a, 1), "infer_s": round(i, 2), "rtf": round(i / a, 4)}

    n = len(SHORT)
    summary = {
        "files": len(o["files"]), "identical_transcripts": same,
        "onnx": {"load_s": o["load_s"], "rss_after_load_mb": o["rss_after_load_mb"], "peak_rss_mb": o["peak_rss_mb"],
                 "short": agg(o, o["files"][:n]), "long": agg(o, o["files"][n:])},
        "pytorch": {"load_s": t["load_s"], "rss_after_load_mb": t["rss_after_load_mb"], "peak_rss_mb": t["peak_rss_mb"],
                    "short": agg(t, t["files"][:n]), "long": agg(t, t["files"][n:])},
        "diffs": [{"file": a["file"], "onnx": a["text"], "pytorch": b["text"]}
                  for a, b in zip(o["files"], t["files"]) if a["text"] != b["text"]],
    }
    out = ROOT.parent / "artifacts" / "parakeet_onnx_vs_pytorch.json"
    out.write_text(json.dumps({"summary": summary, "runs": runs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    else:
        main()
