"""Download public Vietnamese evaluation data into data/datasets/ (manifest + 16 kHz mono WAV).

  python scripts/prepare_datasets.py vivos --n 50            # VIVOS test subset (human references)
  python scripts/prepare_datasets.py vivos-long --minutes 30 # long audio built from VIVOS test utterances
  python scripts/prepare_datasets.py conversation --minutes 5 # real 2-speaker call (diarization)

Sources (verified 2026-12-09):
  * VIVOS (AILAB-VNUHCM), CC-BY-NC-SA-4.0, via the public HF mirror ademax/vivos-vie-speech2text and the
    datasets-server rows API. VIVOS is a *blind* test set for nvidia/parakeet-ctc-0.6b-Vietnamese
    (not in its training data). Reference = ``raw_transcription`` (original VIVOS, uppercase, no
    punctuation). The mirror's cased/punctuated ``transcription`` is kept as ``text_pnc`` but its origin
    is unverified, so punctuation scores based on it are indicative only.
  * datahiveai/vietnamese-conversations-sample, CC-BY-4.0: stereo phone calls, caller on the left
    channel, callee on the right. No transcripts. A reference speaker timeline is derived by energy
    VAD on each channel (approximate) and the mono downmix is diarized.
Signed audio URLs from the rows API expire quickly: they are fetched and downloaded immediately.
Data is research-only (NC licence for VIVOS). Never upload student/internal recordings to cloud
providers without permission.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.config import get_settings  # noqa: E402

ROWS = "https://datasets-server.huggingface.co/rows?dataset=ademax/vivos-vie-speech2text&config=default&split=test&offset={o}&length={n}"
CONV = "https://huggingface.co/datasets/datahiveai/vietnamese-conversations-sample/resolve/main/preview/vi_{i:06d}.mp3"
UA = {"User-Agent": "speech-ai-benchmark-lab/0.1"}


def _get(url: str, retries: int = 4) -> bytes:
    for a in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if a == retries - 1:
                raise
            wait = 15 * (a + 1) if "429" in str(e) else 2 * (a + 1)
            print(f"  retry {a + 1} in {wait}s: {e}")
            time.sleep(wait)
    raise RuntimeError("unreachable")


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "").strip()


def _write_dataset(name: str, items: list[dict], info: dict) -> Path:
    d = get_settings().data_dir / "datasets" / name
    with open(d / "manifest.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    (d / "dataset.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {len(items)} items -> {d}")
    return d


def fetch_vivos_rows(offsets: list[int]) -> list[tuple[int, dict]]:
    """Fetch the pages (100 rows each) that contain ``offsets`` - few requests, avoids HTTP 429."""
    wanted, rows = set(offsets), []
    for page in sorted({o // 100 * 100 for o in offsets}):
        data = json.loads(_get(ROWS.format(o=page, n=100)))
        for r in data["rows"]:
            if r["row_idx"] in wanted:
                rows.append((r["row_idx"], r["row"]))
        time.sleep(1.0)
    return rows


def vivos(n: int, name: str = "vivos-test") -> list[dict]:
    d = get_settings().data_dir / "datasets" / name / "audio"
    d.mkdir(parents=True, exist_ok=True)
    total = 1000
    step = max(1, total // n)  # spread over the test split to cover more of its 19 speakers
    offsets = [i * step for i in range(n)]
    items = []
    for o, row in fetch_vivos_rows(offsets):
        wav = d / f"vivos_test_{o:04d}.wav"
        if not wav.exists():
            wav.write_bytes(_get(row["audio"][0]["src"]))
        info = sf.info(str(wav))
        items.append({"id": f"vivos_test_{o:04d}", "audio_filepath": f"audio/{wav.name}",
                      "duration": round(info.duration, 3), "text": _nfc(row["raw_transcription"]).lower(),
                      "text_pnc": _nfc(row["transcription"]), "tags": ["single-speaker", "read-speech"]})
        print(f"  {o:4d} {info.duration:5.2f}s {items[-1]['text'][:60]}")
    _write_dataset(name, items, {"source": "VIVOS test (ademax/vivos-vie-speech2text mirror)",
                                 "license": "CC-BY-NC-SA-4.0", "in_parakeet_training": False,
                                 "reference_field": "raw_transcription (lowercased, NFC)",
                                 "notes": "Read speech, studio-quiet, 16 kHz. Blind test set for Parakeet per model card."})
    return items


def vivos_long(minutes: float, name: str = "vivos-long") -> None:
    d = get_settings().data_dir / "datasets" / name
    (d / "audio").mkdir(parents=True, exist_ok=True)
    target = minutes * 60
    parts, texts, dur, o = [], [], 0.0, 0
    gap = np.zeros(int(0.4 * 16000), dtype=np.float32)
    while dur < target and o < 1000:
        data = json.loads(_get(ROWS.format(o=o, n=100)))
        for r in data["rows"]:
            row = r["row"]
            a, sr = sf.read(__import__("io").BytesIO(_get(row["audio"][0]["src"])), dtype="float32")
            assert sr == 16000
            parts += [a, gap]
            texts.append(_nfc(row["raw_transcription"]).lower())
            dur += len(a) / sr + 0.4
            if dur >= target:
                break
        o += 100
        print(f"  {dur / 60:.1f} min")
    wav = d / "audio" / f"vivos_long_{int(minutes)}min.wav"
    sf.write(str(wav), np.concatenate(parts), 16000, subtype="PCM_16")
    _write_dataset(name, [{"id": f"vivos_long_{int(minutes)}min", "audio_filepath": f"audio/{wav.name}",
                           "duration": round(dur, 3), "text": " ".join(texts), "tags": ["long-audio", "synthetic-concat"]}],
                   {"source": "VIVOS test utterances concatenated with 0.4 s silence", "license": "CC-BY-NC-SA-4.0",
                    "in_parakeet_training": False, "notes": "Synthetic long audio for long-audio pipeline tests; "
                                                            "not natural long-form speech."})


def _channel_turns(x: np.ndarray, sr: int, spk: str, thr_db: float = -38.0, min_len: float = 0.3,
                   merge_gap: float = 0.5) -> list[dict]:
    hop = int(sr * 0.03)
    n = len(x) // hop
    e = 20 * np.log10(np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12) + 1e-12)
    active = e > max(thr_db, np.percentile(e, 20) + 15)
    turns, start = [], None
    for i, a in enumerate(active):
        t = i * hop / sr
        if a and start is None:
            start = t
        elif not a and start is not None:
            turns.append([start, t])
            start = None
    if start is not None:
        turns.append([start, n * hop / sr])
    merged = []
    for s, e_ in turns:
        if merged and s - merged[-1][1] <= merge_gap:
            merged[-1][1] = e_
        else:
            merged.append([s, e_])
    return [{"start": round(s, 3), "end": round(e_, 3), "speaker": spk} for s, e_ in merged if e_ - s >= min_len]


def conversation(minutes: float, index: int = 1, name: str = "conversation-2spk") -> None:
    s = get_settings()
    d = s.data_dir / "datasets" / name
    (d / "audio").mkdir(parents=True, exist_ok=True)
    mp3 = d / "audio" / f"vi_{index:06d}.mp3"
    if not mp3.exists():
        print("downloading", CONV.format(i=index))
        mp3.write_bytes(_get(CONV.format(i=index)))
    stereo = d / "audio" / f"vi_{index:06d}_stereo16k.wav"
    mono = d / "audio" / f"vi_{index:06d}_{int(minutes)}min_mono16k.wav"
    ff = s.ffmpeg_path or "ffmpeg"
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp3), "-t", str(minutes * 60),
                    "-ar", "16000", "-ac", "2", str(stereo)], check=True)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", str(stereo), "-ac", "1", str(mono)], check=True)
    x, sr = sf.read(str(stereo), dtype="float32")
    rttm = sorted(_channel_turns(x[:, 0], sr, "caller") + _channel_turns(x[:, 1], sr, "callee"), key=lambda t: t["start"])
    stereo.unlink()
    _write_dataset(name, [{"id": mono.stem, "audio_filepath": f"audio/{mono.name}", "duration": round(len(x) / sr, 3),
                           "text": None, "rttm": rttm, "tags": ["two-speakers", "telephone", "spontaneous"]}],
                   {"source": "datahiveai/vietnamese-conversations-sample", "license": "CC-BY-4.0",
                    "in_parakeet_training": False, "reference_rttm": "approximate: energy VAD per stereo channel",
                    "notes": "No reference transcript -> WER N/A. Telephone-band audio."})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["vivos", "vivos-long", "conversation"])
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--minutes", type=float, default=5)
    ap.add_argument("--index", type=int, default=1)
    a = ap.parse_args()
    if a.what == "vivos":
        vivos(a.n)
    elif a.what == "vivos-long":
        vivos_long(a.minutes)
    else:
        conversation(a.minutes, a.index)
