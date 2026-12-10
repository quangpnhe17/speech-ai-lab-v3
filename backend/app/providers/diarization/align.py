"""Combine speaker turns (diarization) with ASR word/segment timestamps.

Terminology (kept distinct on purpose):
  * VAD - where speech is, not who.
  * Punctuation - sentence marks in text; says nothing about speakers.
  * Speaker change detection - where the speaker changes.
  * Diarization - "who spoke when" with anonymous labels (speaker_0, speaker_1...).
  * Speaker identification - mapping a label to a real person. NOT done here (not required).

Each ASR word is assigned to the speaker turn with the largest time overlap (nearest turn if none).
Consecutive words of the same speaker form one utterance. Without word timestamps, segments are
assigned as a whole (coarser).
"""
from __future__ import annotations


def _overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def assign_speaker(start: float, end: float, turns: list[dict]) -> str | None:
    best, best_ov = None, 0.0
    for t in turns:
        ov = _overlap(start, end, t["start"], t["end"])
        if ov > best_ov:
            best, best_ov = t["speaker"], ov
    if best is None and turns:
        mid = (start + end) / 2
        best = min(turns, key=lambda t: min(abs(mid - t["start"]), abs(mid - t["end"])))["speaker"]
    return best


def build_utterances(turns: list[dict], words: list[dict], segments: list[dict], max_gap: float = 2.0) -> dict:
    units = words if words else segments
    granularity = "word" if words else "segment"
    utts: list[dict] = []
    for u in units:
        text = (u.get("word") if words else u.get("text")) or ""
        if not text.strip():
            continue
        spk = assign_speaker(u["start"], u["end"], turns)
        if utts and utts[-1]["speaker"] == spk and u["start"] - utts[-1]["end"] <= max_gap:
            utts[-1]["end"] = u["end"]
            utts[-1]["text"] += " " + text.strip()
        else:
            utts.append({"start": round(u["start"], 3), "end": round(u["end"], 3), "speaker": spk, "text": text.strip()})
    # stable, readable labels in order of first appearance: SPEAKER_1, SPEAKER_2 ...
    mapping: dict = {}
    for x in utts + [{"speaker": t["speaker"]} for t in turns]:
        if x["speaker"] is not None and x["speaker"] not in mapping:
            mapping[x["speaker"]] = f"SPEAKER_{len(mapping) + 1}"
    for x in utts:
        x["speaker"] = mapping.get(x["speaker"], "SPEAKER_?")
    norm_turns = [{**t, "speaker": mapping.get(t["speaker"], t["speaker"])} for t in turns]
    return {"utterances": utts, "turns": norm_turns, "speakers": sorted(set(mapping.values())),
            "alignment_granularity": granularity}


def format_utterances(utts: list[dict], show_speaker: bool = True) -> str:
    def ts(x: float) -> str:
        m, s = divmod(int(x), 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    lines = []
    for u in utts:
        head = f"[{ts(u['start'])} - {ts(u['end'])}]" + (f" {u['speaker']}" if show_speaker else "")
        lines.append(f"{head}\n{u['text']}\n")
    return "\n".join(lines)


def diarization_error_rate(reference: list[dict], hypothesis: list[dict], collar: float = 0.25) -> dict | None:
    """DER via pyannote.metrics (installed with NeMo) when a reference RTTM-like list is available."""
    try:
        from pyannote.core import Annotation, Segment
        from pyannote.metrics.diarization import DiarizationErrorRate
    except Exception:
        return None
    r, h = Annotation(), Annotation()
    for t in reference:
        r[Segment(t["start"], t["end"])] = t["speaker"]
    for t in hypothesis:
        h[Segment(t["start"], t["end"])] = t["speaker"]
    metric = DiarizationErrorRate(collar=collar, skip_overlap=False)
    uem = r.get_timeline().extent() | h.get_timeline().extent() if len(h) else r.get_timeline().extent()
    from pyannote.core import Timeline
    detail = metric.compute_components(r, h, uem=Timeline([uem]))
    total = float(detail["total"]) or 1e-9
    der = (float(detail["missed detection"]) + float(detail["false alarm"]) + float(detail["confusion"])) / total
    return {"der": round(der, 4), "collar_s": collar,
            "missed_s": round(float(detail["missed detection"]), 3), "false_alarm_s": round(float(detail["false alarm"]), 3),
            "confusion_s": round(float(detail["confusion"]), 3), "total_ref_s": round(float(detail["total"]), 3)}
