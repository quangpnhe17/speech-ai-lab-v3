"""Chunking strategies and transcript merging.

Strategies:
  * ``full``      - whole file in one request (provider may still chunk internally).
  * ``fixed``     - fixed windows of N seconds, no overlap. Simple, may cut words at boundaries.
  * ``overlap``   - fixed windows with overlap; duplicates removed by word-timestamp ownership.
  * ``vad``       - windows cut at low-energy (silence) points close to the target length, so a
                    chunk rarely ends mid-word. Uses an energy VAD (no extra dependency); Silero VAD
                    is used instead when ``silero-vad`` is installed and ``use_silero`` is True.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Chunk:
    index: int
    start_s: float  # absolute start in the source audio
    end_s: float
    own_start_s: float  # region whose words this chunk "owns" when merging overlapping chunks
    own_end_s: float
    # why the chunk ENDS here: "pause" (a detected pause), "forced" (length limit / fixed grid, may split a
    # sentence or a word), "end" (end of audio). Used by boundary punctuation repair.
    cut_reason: str = "forced"

    @property
    def duration_s(self) -> float:
        return self.end_s - self.start_s


def plan_fixed(duration_s: float, chunk_s: float, overlap_s: float = 0.0) -> list[Chunk]:
    if chunk_s <= 0:
        raise ValueError("chunk_s must be > 0")
    if overlap_s < 0 or overlap_s >= chunk_s:
        raise ValueError("overlap must be in [0, chunk_s)")
    chunks: list[Chunk] = []
    step = chunk_s - overlap_s
    start, i = 0.0, 0
    while start < duration_s - 1e-6:
        end = min(start + chunk_s, duration_s)
        chunks.append(Chunk(i, round(start, 3), round(end, 3), 0, 0, "end" if end >= duration_s else "forced"))
        if end >= duration_s:
            break
        start += step
        i += 1
    # ownership boundaries = midpoints of overlaps
    for j, c in enumerate(chunks):
        c.own_start_s = c.start_s if j == 0 else round((c.start_s + chunks[j - 1].end_s) / 2, 3)
        c.own_end_s = c.end_s if j == len(chunks) - 1 else round((c.end_s + chunks[j + 1].start_s) / 2, 3)
    return chunks


def frame_energy_db(samples: np.ndarray, sr: int, frame_ms: int = 30) -> np.ndarray:
    hop = max(1, int(sr * frame_ms / 1000))
    n = len(samples) // hop
    if n == 0:
        return np.array([-100.0])
    x = samples[: n * hop].astype(np.float32).reshape(n, hop)
    rms = np.sqrt(np.mean(x * x, axis=1) + 1e-12)
    return 20 * np.log10(rms + 1e-12)


def find_silence_cut(samples: np.ndarray, sr: int, search_from_s: float, search_to_s: float,
                     frame_ms: int = 30) -> float:
    """Return the time (seconds, relative to ``samples``) of the quietest frame inside the window."""
    a = max(0, int(search_from_s * sr))
    b = min(len(samples), int(search_to_s * sr))
    if b - a < sr * frame_ms / 1000 * 2:
        return search_to_s
    e = frame_energy_db(samples[a:b], sr, frame_ms)
    # smooth to prefer longer pauses over single quiet frames
    if len(e) >= 5:
        e = np.convolve(e, np.ones(5) / 5, mode="same")
    k = int(np.argmin(e))
    return (a / sr) + (k + 0.5) * frame_ms / 1000


def plan_vad(samples: np.ndarray, sr: int, target_s: float, search_window_s: float = 3.0,
             min_chunk_s: float = 2.0) -> list[Chunk]:
    """Cut near ``target_s`` at the quietest point in the last ``search_window_s`` seconds."""
    duration = len(samples) / sr
    chunks: list[Chunk] = []
    start, i = 0.0, 0
    while start < duration - 1e-6:
        if duration - start <= target_s + min_chunk_s:
            end = duration
        else:
            lo = max(start + min_chunk_s, start + target_s - search_window_s)
            end = find_silence_cut(samples, sr, lo, start + target_s)
        # the quietest point of a short window is not necessarily a pause -> "forced" unless it is the end
        chunks.append(Chunk(i, round(start, 3), round(end, 3), round(start, 3), round(end, 3),
                            "end" if end >= duration - 1e-6 else "forced"))
        start, i = end, i + 1
    return chunks


def speech_ratio(samples: np.ndarray, sr: int, threshold_db: float = -45.0) -> float:
    e = frame_energy_db(samples, sr)
    return float(np.mean(e > threshold_db)) if len(e) else 0.0


def is_silence(samples: np.ndarray, sr: int, threshold_db: float = -50.0, min_ratio: float = 0.02) -> bool:
    """True when (almost) no frame is above the threshold. Used to skip sending pure silence."""
    if len(samples) == 0:
        return True
    return speech_ratio(samples, sr, threshold_db) < min_ratio


# ---------------------------------------------------------------- merging

def merge_chunk_words(chunk_results: list[tuple[Chunk, dict]]) -> tuple[str, list[dict], list[dict]]:
    """Merge per-chunk results that carry word timestamps (relative to chunk start).

    Each result dict: {"text": str, "words": [{"word","start","end"}], "segments": [...]}.
    Returns (text, words, segments) with absolute timestamps. Overlap duplicates are removed by
    keeping only words whose midpoint falls inside the chunk's ownership region.
    """
    all_words: list[dict] = []
    all_segments: list[dict] = []
    texts: list[str] = []
    prev_chunk: Chunk | None = None
    for chunk, res in chunk_results:
        words = res.get("words") or []
        if words:
            absw = [{**w, "start": round(w["start"] + chunk.start_s, 3), "end": round(w["end"] + chunk.start_s, 3)}
                    for w in words]
            overlapping = prev_chunk is not None and all_words and chunk.start_s < prev_chunk.end_s - 1e-6
            if overlapping:
                absw = _splice_overlap(all_words, absw, chunk, prev_chunk)
            all_words.extend(absw)
            if absw:
                all_segments.append({"start": absw[0]["start"], "end": absw[-1]["end"],
                                     "text": " ".join(w["word"] for w in absw), "chunk": chunk.index})
            prev_chunk = chunk
        else:
            text = (res.get("text") or "").strip()
            if texts and chunk.own_start_s > chunk.start_s and text:
                text = dedupe_text_overlap(texts[-1], text)
            if text:
                texts.append(text)
                segs = res.get("segments") or []
                if segs:
                    for s in segs:
                        all_segments.append({**s, "start": round(s["start"] + chunk.start_s, 3),
                                             "end": round(s["end"] + chunk.start_s, 3), "chunk": chunk.index})
                else:
                    all_segments.append({"start": chunk.start_s, "end": chunk.end_s, "text": text,
                                         "chunk": chunk.index})
    if all_words:
        text = " ".join(w["word"] for w in all_words)
    else:
        text = " ".join(texts)
    return text.strip(), all_words, all_segments


def _norm_tok(w: str) -> str:
    return w.lower().strip(".,!?;:…\"'()- ")


def _splice_overlap(merged: list[dict], cur: list[dict], chunk: Chunk, prev: Chunk, margin: float = 0.6) -> list[dict]:
    """Join the already merged words with the words of an overlapping chunk (absolute times).

    CTC word timestamps jitter by ~0.1-0.3 s near chunk edges, so pure midpoint ownership duplicates or
    drops boundary words. Instead: take the tail of ``merged`` and the head of ``cur`` inside the overlap
    window (+margin), find the longest common run of normalized tokens and splice in its middle. Falls
    back to midpoint ownership when the two decodes share no token in the window. Mutates ``merged``
    (trims its tail) and returns the words of ``cur`` to append.
    """
    lo, hi = chunk.start_s - margin, prev.end_s + margin
    ti = len(merged)
    while ti > 0 and (merged[ti - 1]["start"] + merged[ti - 1]["end"]) / 2 >= lo:
        ti -= 1
    tail = merged[ti:]
    hj = 0
    while hj < len(cur) and (cur[hj]["start"] + cur[hj]["end"]) / 2 <= hi:
        hj += 1
    head = cur[:hj]
    a = [_norm_tok(w["word"]) for w in tail]
    b = [_norm_tok(w["word"]) for w in head]
    best_len, bi, bj = 0, 0, 0
    for i in range(len(a)):  # longest common contiguous run (windows are a few words: O(n^2) is fine)
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] and a[i + k] == b[j + k]:
                k += 1
            if k > best_len:
                best_len, bi, bj = k, i, j
    if best_len >= 1:
        cut = best_len // 2
        del merged[ti + bi + cut:]  # keep previous words up to the middle of the shared run
        return cur[bj + cut:]
    boundary = chunk.own_start_s  # fallback: timestamp ownership
    while merged and (merged[-1]["start"] + merged[-1]["end"]) / 2 >= boundary:
        merged.pop()
    return [w for w in cur if (w["start"] + w["end"]) / 2 >= boundary]


def dedupe_text_overlap(prev: str, cur: str, max_words: int = 12) -> str:
    """Remove from ``cur`` the longest prefix that equals a suffix of ``prev`` (case-insensitive).

    Fallback for providers without word timestamps when chunks overlap.
    """
    p = prev.split()
    c = cur.split()
    best = 0
    for n in range(1, min(max_words, len(p), len(c)) + 1):
        if [w.lower().strip(".,!?;:") for w in p[-n:]] == [w.lower().strip(".,!?;:") for w in c[:n]]:
            best = n
    return " ".join(c[best:])
