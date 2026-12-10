"""Run the V3 controlled experiments through the public API (results appear in Benchmark History).

Usage: python scripts/run_experiments.py [group ...]   groups: B D E C F A
Every run changes ONE variable; see docs/STT_QUALITY_EXPERIMENT_PLAN.md. Local engines only (no cloud calls).
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request

API = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith("http") else "http://127.0.0.1:8000"
P = "parakeet-ctc-0.6b-vi"


def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def run(name, source, targets, **kw):
    r = call("POST", "/api/benchmarks", {"name": name, "source": source, "targets": targets, "repeats": 1,
                                         "warmup_runs": 0, **kw})
    jid, bid = r["job"]["id"], r["benchmark_id"]
    while True:
        j = call("GET", f"/api/jobs/{jid}")
        if j["status"] in ("completed", "failed", "cancelled"):
            break
        time.sleep(2)
    res = call("GET", f"/api/benchmarks/{bid}")["results"] or {}
    print(f"\n## {name}  ({bid[:8]}, {j['status']})")
    for t in res.get("targets", []):
        a = (t.get("accuracy") or {})
        n, pa = a.get("normalized") or {}, a.get("punctuation_aligned") or {}
        print(f"- {t.get('label'):45s} WER {n.get('wer')}  CER {n.get('cer')}  S/D/I {n.get('substitutions')}/"
              f"{n.get('deletions')}/{n.get('insertions')}  sentF1 {(pa.get('sentence') or {}).get('f1')}  "
              f"commaF1 {(pa.get('comma') or {}).get('f1')}  rep {a.get('repeated_ngrams')}  chunks {t.get('chunks')} "
              f"RTF {t.get('rtf')}  repaired {t.get('repaired_joins')}  live {t.get('live_metrics')}")
    return bid


def T(label, device="cuda", **kw):
    t = {"label": label, "provider": P, "device": device, "precision": "fp32"}
    t.update(kw)
    return t


def seg(s, **kw):
    return {"strategy": s, "chunk_seconds": 10, "overlap_seconds": 0, "skip_silence": True, **kw}


LONG = {"type": "dataset", "name": "vivos-long"}
V50 = {"type": "dataset", "name": "vivos-test"}
GROUPS = {
    "B": lambda: run("EXP-B1 segmentation (VIVOS-long 30 min, GPU)", LONG, [
        T("Fixed 10 s", chunking=seg("fixed")), T("Adaptive 10 s (V2 live)", chunking=seg("adaptive")),
        T("V2 'vad' 10 s (3 s window)", chunking=seg("vad")), T("Overlap 10/2 s", chunking=seg("overlap", overlap_seconds=2)),
        T("Silence 4-25 s", chunking=seg("silence")), T("Silero VAD 4-25 s", chunking=seg("silero_vad")),
        T("Hybrid Silero +1 s overlap", chunking=seg("hybrid", overlap_seconds=1)), T("Full file", chunking=seg("full"))]),
    "D": lambda: run("EXP-D1 merge (VIVOS-long, overlap 10/2 s, GPU)", LONG, [
        T("Concat", chunking=seg("overlap", overlap_seconds=2), postprocessing={"merge": "concat"}),
        T("Timestamp ownership", chunking=seg("overlap", overlap_seconds=2), postprocessing={"merge": "timestamp"}),
        T("Overlap alignment", chunking=seg("overlap", overlap_seconds=2), postprocessing={"merge": "overlap_align"})]),
    "E": lambda: run("EXP-E1 sentence boundaries & repair (VIVOS-50 concatenated, 4 min, GPU)",
                     {"type": "dataset", "name": "vivos-50-concat"}, [
        T("Fixed 10 s raw", chunking=seg("fixed")),
        T("Fixed 10 s + boundary repair", chunking=seg("fixed"), postprocessing={"repair_boundaries": True}),
        T("Silence 4-25 s raw", chunking=seg("silence")),
        T("Silence 4-25 s + boundary repair", chunking=seg("silence"), postprocessing={"repair_boundaries": True}),
        T("Full file (Parakeet internal ~30 s)", chunking=seg("full"))]),
    "C": lambda: run("EXP-C1 preprocessing (VIVOS-50, full, GPU)", V50, [
        T("None", chunking=seg("full")), T("Peak norm", chunking=seg("full"), preprocessing={"normalize": "peak"}),
        T("RMS -20 dBFS", chunking=seg("full"), preprocessing={"normalize": "rms", "target_dbfs": -20}),
        T("High-pass 80 Hz", chunking=seg("full"), preprocessing={"highpass_hz": 80}),
        T("DC removal", chunking=seg("full"), preprocessing={"dc_remove": True})]),
    "F": lambda: run("EXP-F1 live strategies (replay 1x, 5 VIVOS sentences joined? no: 10 items, CPU)",
                     {"type": "dataset", "name": "vivos-test", "limit": 10}, [
        T("Endpoint (speech-driven)", device="cpu", live={"strategy": "endpoint", "partials": True}),
        T("Adaptive 10 s (V2)", device="cpu", live={"strategy": "adaptive", "chunk_seconds": 10, "partials": True}),
        T("Fixed 10 s (Phase-1-like)", device="cpu", live={"strategy": "fixed", "chunk_seconds": 10, "partials": True})],
        execution="replay", replay_speed=1.0),
    "FL": lambda: run("EXP-F2 live strategies on 4 min of continuous speech (replay 1x, GPU)",
                      {"type": "dataset", "name": "vivos-50-concat"}, [
        T("Endpoint (speech-driven)", live={"strategy": "endpoint", "partials": True}),
        T("Adaptive 10 s (V2)", live={"strategy": "adaptive", "chunk_seconds": 10, "partials": True}),
        T("Fixed 10 s (Phase-1-like)", live={"strategy": "fixed", "chunk_seconds": 10, "partials": True})],
        execution="replay", replay_speed=1.0),
    "S": lambda: run("EXP-B2 segmentation on telephone conversation (no reference: completeness by length only)",
                     {"type": "dataset", "name": "conversation-2spk"}, [
        T("Fixed 10 s", chunking=seg("fixed")), T("Silence 4-25 s", chunking=seg("silence")),
        T("Silero VAD 4-25 s", chunking=seg("silero_vad")), T("Full file", chunking=seg("full"))]),
}

if __name__ == "__main__":
    for g in [a for a in sys.argv[1:] if not a.startswith("http")] or ["B", "D", "E", "C"]:
        GROUPS[g]()
