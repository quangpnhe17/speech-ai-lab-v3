"""Transcript processing stages (experiment groups D and E).

  raw chunk outputs --merge--> merged raw transcript --boundary repair (optional)--> --paragraphs--> formatted

* Raw chunk outputs and the merged raw transcript are always stored unchanged.
* ``merge`` strategies:
    concat         join chunk texts in order (Phase-1 style; duplicates from overlap are NOT removed)
    timestamp      keep only words whose midpoint lies in the chunk's ownership region (word timestamps needed)
    overlap_align  timestamp ownership + text alignment inside the overlap (V2 default, robust to CTC jitter)
* ``repair_boundaries``: an engine punctuates each chunk on its own, so a sentence split by a *forced* cut gets a
  spurious final mark and a capital letter. At forced cuts with no real pause (< ``repair_max_pause_s``), the
  trailing . ? ! … of the left chunk is removed and the first letter of the right chunk is lowercased. Words are
  never added or removed; normalized WER is unchanged by construction. Risk: a proper noun at the start of the
  next chunk is lowercased (documented, measured with strict WER).
* ``paragraphs``: a paragraph break only where a sentence ends AND the speaker paused >= ``paragraph_pause_s``
  (or a paragraph grew past ``max_sentences``). Inference chunk boundaries never create a line break by themselves.
  Pauses are a weak proxy for topic/turn changes; no speaker attribution is claimed.
"""
from __future__ import annotations

import copy
import re
from dataclasses import asdict, dataclass

from app.audio.chunking import Chunk, merge_chunk_words

MERGE_STRATEGIES = ("concat", "timestamp", "overlap_align")
_TERMINAL = ".?!…"
_SENT_SPLIT = re.compile(r"(?<=[.?!…])\s+")


@dataclass
class PostprocessConfig:
    merge: str = "overlap_align"
    repair_boundaries: bool = False
    repair_max_pause_s: float = 0.35
    paragraphs: bool = True
    paragraph_pause_s: float = 1.5
    max_sentences: int = 6

    def label(self) -> str:
        return f"{self.merge}{'+repair' if self.repair_boundaries else ''}"

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- merging
def merge(results: list[tuple[Chunk, dict]], strategy: str = "overlap_align") -> tuple[str, list[dict], list[dict]]:
    if strategy == "overlap_align":
        return merge_chunk_words(results)
    if strategy not in MERGE_STRATEGIES:
        raise ValueError(f"merge must be one of {MERGE_STRATEGIES}")
    words: list[dict] = []
    segments: list[dict] = []
    texts: list[str] = []
    for chunk, res in results:
        text = (res.get("text") or "").strip()
        cw = [{**w, "start": round(w["start"] + chunk.start_s, 3), "end": round(w["end"] + chunk.start_s, 3)}
              for w in res.get("words") or []]
        if strategy == "timestamp" and cw:
            cw = [w for w in cw if chunk.own_start_s - 1e-6 <= (w["start"] + w["end"]) / 2 < chunk.own_end_s + 1e-6
                  or (chunk.own_end_s == chunk.end_s and (w["start"] + w["end"]) / 2 >= chunk.own_start_s)]
            text = " ".join(w["word"] for w in cw)
        words.extend(cw)
        if text:
            texts.append(text)
            segments.append({"start": cw[0]["start"] if cw else chunk.start_s,
                             "end": cw[-1]["end"] if cw else chunk.end_s, "text": text, "chunk": chunk.index})
    return " ".join(texts).strip(), words, segments


# ---------------------------------------------------------------- boundary repair
def _strip_terminal(s: str) -> str:
    return s.rstrip().rstrip(_TERMINAL).rstrip()


def _lower_first(s: str) -> str:
    for i, ch in enumerate(s):
        if ch.isalpha():
            return s[:i] + ch.lower() + s[i + 1:]
    return s


def repair_boundaries(results: list[tuple[Chunk, dict]], max_pause_s: float = 0.35) -> tuple[list[tuple[Chunk, dict]], int]:
    """Return (repaired copies, number of joins repaired). Inputs are not modified."""
    out = [(c, copy.deepcopy(r)) for c, r in results]
    repaired = 0
    nonempty = [k for k, (_, r) in enumerate(out) if (r.get("text") or "").strip()]
    for a, b in zip(nonempty, nonempty[1:]):
        ca, ra = out[a]
        cb, rb = out[b]
        # every chunk between a and b is empty; the join counts as forced if any cut in between was forced
        if not any(out[k][0].cut_reason == "forced" for k in range(a, b)):
            continue
        wa, wb = ra.get("words") or [], rb.get("words") or []
        if wa and wb:
            pause = (wb[0]["start"] + cb.start_s) - (wa[-1]["end"] + ca.start_s)
            if pause >= max_pause_s:
                continue
        if not ra["text"].rstrip().endswith(tuple(_TERMINAL)):
            continue
        ra["text"] = _strip_terminal(ra["text"])
        rb["text"] = _lower_first(rb["text"].lstrip())
        if wa:
            wa[-1]["word"] = _strip_terminal(wa[-1]["word"]) or wa[-1]["word"]
        if wb:
            wb[0]["word"] = _lower_first(wb[0]["word"])
        repaired += 1
    return out, repaired


def join_live_text(prev: str, cur: str, joins_previous: bool) -> tuple[str, str]:
    """Live variant of boundary repair for two consecutive finals; returns (prev', cur')."""
    if joins_previous and prev.rstrip().endswith(tuple(_TERMINAL)):
        return _strip_terminal(prev), _lower_first(cur.lstrip())
    return prev, cur


# ---------------------------------------------------------------- paragraphs
def paragraphs(text: str, words: list[dict] | None = None, pause_s: float = 1.5,
               max_sentences: int = 6) -> list[dict]:
    """Group sentences into paragraphs. With word timestamps, a break needs sentence end + pause."""
    text = (text or "").strip()
    if not text:
        return []
    if words:
        paras: list[dict] = []
        cur: list[dict] = []
        sentences = 0
        for i, w in enumerate(words):
            cur.append(w)
            ends = w["word"].rstrip().endswith(tuple(_TERMINAL))
            if ends:
                sentences += 1
            nxt = words[i + 1] if i + 1 < len(words) else None
            gap = (nxt["start"] - w["end"]) if nxt else 0.0
            if nxt is None or (ends and (gap >= pause_s or sentences >= max_sentences)):
                paras.append({"start": cur[0]["start"], "end": cur[-1]["end"],
                              "text": " ".join(x["word"] for x in cur).strip()})
                cur, sentences = [], 0
        return paras
    sents = [s for s in _SENT_SPLIT.split(text) if s.strip()]
    return [{"start": None, "end": None, "text": " ".join(sents[i:i + max_sentences])}
            for i in range(0, len(sents), max_sentences)]


def formatted_text(paras: list[dict]) -> str:
    return "\n\n".join(p["text"] for p in paras)


def process(results: list[tuple[Chunk, dict]], cfg: PostprocessConfig) -> dict:
    """Run merge (+ optional repair) and formatting. Returns raw and formatted variants side by side."""
    raw_text, raw_words, raw_segments = merge(results, cfg.merge)
    out = {"raw_text": raw_text, "words": raw_words, "segments": raw_segments, "repaired_joins": 0}
    text, words = raw_text, raw_words
    if cfg.repair_boundaries:
        rep, n = repair_boundaries(results, cfg.repair_max_pause_s)
        text, words, _ = merge(rep, cfg.merge)
        out["repaired_joins"] = n
    out["text"] = text  # merged transcript after optional repair (same words as raw_text)
    paras = paragraphs(text, words, cfg.paragraph_pause_s, cfg.max_sentences) if cfg.paragraphs else \
        [{"start": None, "end": None, "text": text}]
    out["paragraphs"] = paras
    out["formatted_text"] = formatted_text(paras)
    return out
