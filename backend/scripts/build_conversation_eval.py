"""Build the evaluation corpus for conversation segmentation (speaker-turn line breaks).

Source: data/datasets/conversation-2spk/source/vi_00000{1..8}.mp3 - DataHive "Vietnamese Conversations (Sample)",
CC-BY-4.0, unscripted phone calls between people who know each other. Each participant was recorded SEPARATELY
(LiveKit, one Ogg track per participant) and stored as caller=left / callee=right on a shared timeline, so per-channel
voice activity is a reliable "who spoke when" reference without any manual annotation.

Output: data/datasets/conversation-eval/{tune,test}/<case>.wav + cases.json
  tune = calls 1-4, test = calls 5-8 (thresholds are chosen on tune only and reported on test).

Cases
  real_<call>            first 600 s of the call, channels mixed to mono (what a single microphone would hear)
  single_continuous      one speaker, real speech stretches joined with 0.15-0.5 s pauses        -> 0 changes
  same_long_pause        one speaker, stretches separated by 2-4 s pauses                         -> 0 changes
  alternating_gaps       A/B alternating with 0.3-1.0 s gaps
  no_silence_switch      A/B alternating, each stretch trimmed to speech, joined with NO gap (10 ms crossfade)
  overlap                A/B alternating, next speaker starts 0.4-1.0 s before the previous one ends
  noise_10db / noise_5db no_silence_switch + white / pink noise at that SNR (speech-active power)

Reference turn changes (``ref_changes``): speech regions of both channels (Silero VAD, threshold 0.5, min speech
200 ms, min silence 200 ms) sorted by onset; a region fully inside the other speaker's region (overlapped
backchannel "ừ", "vâng") or shorter than 0.5 s is not a turn; a change is the onset of a turn whose speaker differs
from the previous turn's speaker. ``ref_changes_all`` keeps every region (stricter, includes backchannels).

Usage: python scripts/build_conversation_eval.py [--seconds 600]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.audio import vad  # noqa: E402
from app.audio.ffmpeg import _ffmpeg  # noqa: E402

ROOT = Path(__file__).resolve().parents[2] / "data" / "datasets"
SRC = ROOT / "conversation-2spk" / "source"
DST = ROOT / "conversation-eval"
SR = 16000
SPLITS = {"tune": [1, 2, 3, 4], "test": [5, 6, 7, 8]}
VAD_P = vad.VadParams(threshold=0.5, min_speech_ms=200, min_silence_ms=200, speech_pad_ms=30)
MIN_TURN_S = 0.5


def decode_stereo(mp3: Path, seconds: float | None) -> np.ndarray:
    cmd = [_ffmpeg(), "-v", "error", "-i", str(mp3)] + (["-t", str(seconds)] if seconds else []) + \
          ["-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).copy()


def regions(ch: np.ndarray) -> list[tuple[float, float]]:
    return vad.silero_regions(ch.astype(np.float32), SR, VAD_P)


def reference(reg_a: list, reg_b: list) -> dict:
    regs = [("A", a, b) for a, b in reg_a] + [("B", a, b) for a, b in reg_b]
    regs.sort(key=lambda r: r[1])

    def contained(r) -> bool:
        return any(o[0] != r[0] and o[1] <= r[1] + 0.05 and o[2] >= r[2] - 0.05 for o in regs)

    def changes(rs) -> list[float]:
        out, prev = [], None
        for spk, a, _ in rs:
            if prev is not None and spk != prev:
                out.append(round(a, 3))
            prev = spk
        return out

    turns = [r for r in regs if not contained(r) and r[2] - r[1] >= MIN_TURN_S]
    return {"ref_turns": [{"speaker": s, "start": round(a, 3), "end": round(b, 3)} for s, a, b in regs],
            "ref_changes": changes(turns), "ref_changes_all": changes(regs)}


def clean_stretches(reg_self: list, reg_other: list, lo=1.5, hi=8.0) -> list[tuple[float, float]]:
    """Speech regions of one channel during which the other channel is silent (+-0.3 s)."""
    out = []
    for a, b in reg_self:
        if not (lo <= b - a <= hi):
            continue
        if any(oa < b + 0.3 and ob > a - 0.3 for oa, ob in reg_other):
            continue
        out.append((a, b))
    return out


def crossfade_join(parts: list[np.ndarray], fade: int = 160) -> np.ndarray:
    out = parts[0].copy()
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    for p in parts[1:]:
        if len(out) >= fade and len(p) >= fade:
            mix = out[-fade:] * (1 - ramp) + p[:fade] * ramp
            out = np.concatenate([out[:-fade], mix, p[fade:]])
        else:
            out = np.concatenate([out, p])
    return out


def build_sequence(pieces: list[tuple[str, np.ndarray]], gaps: list[float]) -> tuple[np.ndarray, list[dict], list[float]]:
    """gaps[i] >= 0: silence before piece i+1; < 0: overlap (next starts earlier). Returns audio, turns, changes."""
    total = sum(len(p) for _, p in pieces) + int(sum(max(0.0, g) for g in gaps) * SR) + SR
    out = np.zeros(total, dtype=np.float32)
    pos, turns, changes = 0, [], []
    for i, (spk, p) in enumerate(pieces):
        if i:
            pos = max(0, pos + int(gaps[i - 1] * SR))
        out[pos:pos + len(p)] += p
        turns.append({"speaker": spk, "start": round(pos / SR, 3), "end": round((pos + len(p)) / SR, 3)})
        if i and spk != pieces[i - 1][0]:
            changes.append(round(pos / SR, 3))
        pos += len(p)
    return out[:pos + SR // 2], turns, changes


def trim(x: np.ndarray) -> np.ndarray:
    r = vad.silero_regions(x, SR, vad.VadParams(threshold=0.5, min_speech_ms=100, min_silence_ms=100, speech_pad_ms=10))
    if not r:
        return x
    return x[int(r[0][0] * SR):int(r[-1][1] * SR)]


def add_noise(x: np.ndarray, snr_db: float, kind: str, rng) -> np.ndarray:
    active = x[np.abs(x) > 1e-3]
    p_sig = float(np.mean(active ** 2)) if len(active) else float(np.mean(x ** 2))
    n = rng.standard_normal(len(x)).astype(np.float32)
    if kind == "pink":
        f = np.fft.rfft(n)
        f /= np.sqrt(np.maximum(np.arange(len(f)), 1))
        n = np.fft.irfft(f, len(x)).astype(np.float32)
    n *= np.sqrt(p_sig / (10 ** (snr_db / 10)) / max(float(np.mean(n ** 2)), 1e-12))
    return np.clip(x + n, -1, 1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=600.0)
    args = ap.parse_args()
    rng = np.random.default_rng(17)
    for split, calls in SPLITS.items():
        out_dir = DST / split
        out_dir.mkdir(parents=True, exist_ok=True)
        cases: list[dict] = []
        pool_a: list[np.ndarray] = []
        pool_b: list[np.ndarray] = []
        for c in calls:
            st = decode_stereo(SRC / f"vi_00000{c}.mp3", args.seconds)
            a, b = st[:, 0], st[:, 1]
            ra, rb = regions(a), regions(b)
            mono = np.clip((a + b) / 2, -1, 1)
            # level-normalise the mix like a recorder would (peak -1 dBFS)
            mono = mono * (0.89 / max(float(np.max(np.abs(mono))), 1e-6))
            name = f"real_call{c}"
            sf.write(str(out_dir / f"{name}.wav"), mono, SR, subtype="PCM_16")
            ref = reference(ra, rb)
            cases.append({"id": name, "kind": "real", "audio": f"{name}.wav", "duration": round(len(mono) / SR, 3),
                          **ref, "speech_s": {"A": round(sum(y - x for x, y in ra), 1),
                                              "B": round(sum(y - x for x, y in rb), 1)}})
            for x0, x1 in clean_stretches(ra, rb):
                pool_a.append(a[int(x0 * SR):int(x1 * SR)].copy())
            for x0, x1 in clean_stretches(rb, ra):
                pool_b.append(b[int(x0 * SR):int(x1 * SR)].copy())
            print(split, name, len(ref["ref_changes"]), "changes", len(ref["ref_changes_all"]), "incl. backchannels")
        # A/B pools come from different calls' left/right channels; within a split every call has its own pair of
        # speakers, so A-vs-B pieces are always different people (left and right of the SAME call are paired).
        rng.shuffle(pool_a)
        rng.shuffle(pool_b)

        def norm(p: np.ndarray) -> np.ndarray:
            return p * (0.5 / max(float(np.max(np.abs(p))), 1e-6))

        def take(pool: list, k: int) -> list[np.ndarray]:
            return [norm(pool.pop()) for _ in range(min(k, len(pool)))]

        def write(name: str, kind: str, audio: np.ndarray, turns: list, changes: list) -> None:
            sf.write(str(out_dir / f"{name}.wav"), audio, SR, subtype="PCM_16")
            cases.append({"id": name, "kind": kind, "audio": f"{name}.wav", "duration": round(len(audio) / SR, 3),
                          "ref_turns": turns, "ref_changes": changes, "ref_changes_all": changes})

        # single speaker: the same channel's stretches (one person) -> pick from ONE call so it is one speaker
        st1 = decode_stereo(SRC / f"vi_00000{calls[0]}.mp3", args.seconds)
        ra1, rb1 = regions(st1[:, 0]), regions(st1[:, 1])
        solo = [norm(st1[int(x0 * SR):int(x1 * SR), 0].copy()) for x0, x1 in clean_stretches(ra1, rb1)]
        n = min(14, len(solo))
        au, tu, ch = build_sequence([("A", p) for p in solo[:n]], list(rng.uniform(0.15, 0.5, n)))
        write("single_continuous", "single", au, tu, ch)
        au, tu, ch = build_sequence([("A", p) for p in solo[n:2 * n] or solo[:n]], list(rng.uniform(2.0, 4.0, n)))
        write("same_long_pause", "single", au, tu, ch)
        # two speakers of ONE call (left vs right channel): a real pair of different people
        st2 = decode_stereo(SRC / f"vi_00000{calls[1]}.mp3", args.seconds)
        ra2, rb2 = regions(st2[:, 0]), regions(st2[:, 1])
        pa = [norm(st2[int(x0 * SR):int(x1 * SR), 0].copy()) for x0, x1 in clean_stretches(ra2, rb2)]
        pb = [norm(st2[int(x0 * SR):int(x1 * SR), 1].copy()) for x0, x1 in clean_stretches(rb2, ra2)]
        k = min(8, len(pa), len(pb))
        alt = [x for pair in zip([("A", p) for p in pa[:k]], [("B", p) for p in pb[:k]]) for x in pair]
        au, tu, ch = build_sequence(alt, list(rng.uniform(0.3, 1.0, len(alt))))
        write("alternating_gaps", "two", au, tu, ch)
        alt_t = [(s, trim(p)) for s, p in alt]
        au = crossfade_join([p for _, p in alt_t])
        pos, tu, ch = 0, [], []
        for i, (s, p) in enumerate(alt_t):
            st_ = pos - (160 if i else 0)
            tu.append({"speaker": s, "start": round(st_ / SR, 3), "end": round((st_ + len(p)) / SR, 3)})
            if i:
                ch.append(round(st_ / SR, 3))
            pos = st_ + len(p)
        write("no_silence_switch", "two", au, tu, ch)
        write("noise_10db", "noise", add_noise(au, 10, "white", rng), tu, ch)
        write("noise_5db", "noise", add_noise(au, 5, "pink", rng), tu, ch)
        au, tu, ch = build_sequence(alt_t, list(-rng.uniform(0.4, 1.0, len(alt_t))))
        write("overlap", "overlap", au, tu, ch)
        json.dump({"source": "datahiveai/vietnamese-conversations-sample (CC-BY-4.0)", "split": split, "calls": calls,
                   "sample_rate": SR, "min_turn_s": MIN_TURN_S, "vad": VAD_P.__dict__, "cases": cases},
                  open(out_dir / "cases.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(split, "done", len(cases), "cases")


if __name__ == "__main__":
    main()
