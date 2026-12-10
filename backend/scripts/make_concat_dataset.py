"""Build data/datasets/vivos-50-concat: the 50 VIVOS-test items joined with 0.4 s of silence (~4 min).

Continuous audio with sentence boundaries at known places and a punctuated reference (text_pnc of the corpus
mirror, origin not verified). Used for boundary/punctuation (group E) and live/replay (group F) experiments.
Same construction as vivos-long (synthetic long audio, read speech - NOT natural conversation).
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2] / "data" / "datasets"
src, dst = ROOT / "vivos-test", ROOT / "vivos-50-concat"
items = [json.loads(l) for l in open(src / "manifest.jsonl", encoding="utf-8") if l.strip()]
parts, text, pnc = [], [], []
gap = np.zeros(int(0.4 * 16000), dtype=np.float32)
for it in items:
    x, sr = sf.read(str(src / it["audio_filepath"]), dtype="float32")
    assert sr == 16000
    parts += [x, gap]
    text.append(it["text"])
    pnc.append(it.get("text_pnc") or it["text"])
audio = np.concatenate(parts[:-1])
(dst / "audio").mkdir(parents=True, exist_ok=True)
sf.write(str(dst / "audio" / "vivos_50_concat.wav"), audio, 16000, subtype="PCM_16")
item = {"id": "vivos_50_concat", "audio_filepath": "audio/vivos_50_concat.wav", "duration": round(len(audio) / 16000, 3),
        "text": " ".join(text), "text_pnc": " ".join(pnc), "tags": ["single-speaker", "read-speech", "synthetic-long"]}
with open(dst / "manifest.jsonl", "w", encoding="utf-8") as f:
    f.write(json.dumps(item, ensure_ascii=False) + "\n")
json.dump({"source": "VIVOS test (50-item subset) concatenated with 0.4 s silence", "license": "CC-BY-NC-SA-4.0",
           "in_parakeet_training": False, "category": "read_speech",
           "notes": "Synthetic continuous audio; text_pnc from the corpus mirror (punctuation origin not verified)."},
          open(dst / "dataset.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(item["duration"], "s")
