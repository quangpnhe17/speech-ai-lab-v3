"""Render results.jsonl from profile_resources.py as a Markdown report. Usage: profile_report.py <results.jsonl>"""
import json
import sys
from pathlib import Path

p = Path(sys.argv[1])
rows = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
latest = {(r["model_label"], r["label"]): r for r in rows}  # last attempt wins
rows = list(latest.values())
models = list(dict.fromkeys(r["model_label"] for r in rows))
secs = rows[0]["seconds"] if rows else 0
L = [f"# Resource profile - {secs:.0f} s of audio per run, fresh process per (model, method)", "",
     "Columns: **Model RAM** = RSS after load - RSS before load (idle footprint). **Peak RAM** = highest RSS while "
     "transcribing (incl. child processes). **+Infer** = peak - after-load (extra working memory the method needs). "
     "**CPU** = process CPU during inference, 100% = 1 logical core. **GPU** = torch peak allocated/reserved (CUDA only).", ""]
for m in models:
    rs = [r for r in rows if r["model_label"] == m]
    ok = [r for r in rs if r.get("ok")]
    L += [f"## {m}", ""]
    if ok:
        L += [f"Model footprint (load): **{sum(r['model_mb'] for r in ok) / len(ok):.0f} MB** avg, "
              f"cold load **{sum(r['load_s'] for r in ok) / len(ok):.1f} s**; peak across methods "
              f"**{max(r['peak_mb'] for r in ok):.0f} MB**.", ""]
    L += ["| Group | Method | Peak RAM MB | Model RAM MB | +Infer MB | CPU avg % | CPU peak % | Infer s | RTF | GPU alloc/reserved MB |",
          "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rs:
        if not r.get("ok"):
            L.append(f"| {r['group']} | {r['label']} | FAIL: {str(r.get('error'))[:80]} |||||||")
            continue
        rtf = r["infer_s"] / r["seconds"]
        gpu = f"{r['gpu_peak_alloc_mb']:.0f} / {r['gpu_peak_reserved_mb']:.0f}" if "gpu_peak_alloc_mb" in r else "-"
        L.append(f"| {r['group']} | {r['label']} | {r['peak_mb']:.0f} | {r['model_mb']:.0f} | {r['infer_extra_mb']:.0f} | "
                 f"{r['cpu_avg_pct']:.0f} | {r['cpu_peak_pct']:.0f} | {r['infer_s']:.1f} | {rtf:.3f} | {gpu} |")
    L.append("")
out = p.with_name("REPORT.md")
out.write_text("\n".join(L), encoding="utf-8")
print(out)
