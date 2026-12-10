"""Audio segmentation strategies for file / replay inference (experiment group B).

Terms (see docs/AUDIO_PROCESSING_DESIGN.md): an *audio frame* is the 100 ms transport unit, an *inference chunk*
is what one ASR call receives, a *speech segment* is a stretch of voice found by VAD/silence detection and a
*text segment* is a sentence/paragraph for a reader. A chunk is NOT a sentence; segmentation here only decides
where audio may be cut. Chunks always cover the whole audio contiguously (or with overlap) - nothing is dropped.

Strategies
  full       whole file in one request (the provider may still split internally, e.g. Parakeet ~30 s)
  fixed      hard cuts every N s (control condition; Phase-1-like when N=10)
  adaptive   target N s, cut at the quietest point of the last ``search_window_s`` (the lab's V2 live strategy;
             legacy name "vad" = the V2 file variant with a 3 s window)
  overlap    fixed windows with overlap, merged by word alignment
  silence    speech-driven: cut at the LONGEST pause (energy detector, adaptive noise floor) inside
             [min_segment_s, max_segment_s]; forced cut at the quietest point only when no pause exists
  silero_vad same as silence but pauses come from Silero VAD
  hybrid     Silero/energy pauses + ``overlap_seconds`` of overlap added only around FORCED cuts, so a word that
             is split by a forced cut can be recovered by the overlap merge
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from app.audio import vad
from app.audio.chunking import Chunk, find_silence_cut, plan_fixed, plan_vad

STRATEGIES = ("full", "fixed", "adaptive", "overlap", "silence", "silero_vad", "hybrid")
ALIASES = {"vad": "adaptive"}  # V2 name kept so old benchmark configurations stay reproducible


@dataclass
class SegmentationConfig:
    strategy: str = "full"
    chunk_seconds: float = 10.0  # fixed / adaptive / overlap target
    overlap_seconds: float = 0.0
    skip_silence: bool = True  # do not call the engine on chunks without any voice (audio is still kept)
    search_window_s: float | None = None  # adaptive; None = 3 s for legacy "vad", 2 s for "adaptive"
    min_segment_s: float = 4.0  # silence / silero_vad / hybrid
    max_segment_s: float = 25.0
    min_pause_s: float = 0.3
    vad_threshold: float = 0.5

    @property
    def canonical(self) -> str:
        return ALIASES.get(self.strategy, self.strategy)

    def label(self) -> str:
        s = self.canonical
        if s == "full":
            return "full"
        if s == "overlap":
            return f"overlap {self.chunk_seconds:g}s/{self.overlap_seconds:g}s"
        if s in ("fixed", "adaptive"):
            return f"{self.strategy} {self.chunk_seconds:g}s"
        extra = f" +{self.overlap_seconds:g}s ovl" if s == "hybrid" and self.overlap_seconds else ""
        return f"{s} {self.min_segment_s:g}-{self.max_segment_s:g}s{extra}"

    def to_dict(self) -> dict:
        return asdict(self)


def _vad_params(cfg: SegmentationConfig) -> vad.VadParams:
    return vad.VadParams(threshold=cfg.vad_threshold, min_silence_ms=int(cfg.min_pause_s * 1000))


def pack_by_pauses(samples: np.ndarray, sr: int, pauses: list[tuple[float, float]], cfg: SegmentationConfig,
                   overlap_on_forced: float = 0.0) -> list[Chunk]:
    """Greedy packing: from ``start`` choose the longest pause whose midpoint lies in
    [start + min_segment_s, start + max_segment_s]; cut at its midpoint (cut_reason="pause"). Without a usable
    pause, cut at the quietest point of the last 3 s before max_segment_s (cut_reason="forced")."""
    duration = len(samples) / sr
    cands = [((a + b) / 2, b - a) for a, b in pauses if b - a >= cfg.min_pause_s]
    chunks: list[Chunk] = []
    start, i = 0.0, 0
    while start < duration - 1e-6:
        if duration - start <= cfg.max_segment_s:
            end, reason = duration, "end"
        else:
            lo, hi = start + cfg.min_segment_s, start + cfg.max_segment_s
            in_win = [c for c in cands if lo <= c[0] <= hi]
            if in_win:
                end, reason = max(in_win, key=lambda c: (round(c[1], 2), c[0]))[0], "pause"
            else:
                end, reason = find_silence_cut(samples, sr, max(start + 1.0, hi - 3.0), hi), "forced"
        chunks.append(Chunk(i, round(start, 3), round(end, 3), round(start, 3), round(end, 3), reason))
        start, i = end, i + 1
    if overlap_on_forced > 0:
        for j, c in enumerate(chunks):
            if c.cut_reason == "forced" and j + 1 < len(chunks):
                nxt = chunks[j + 1]
                half = overlap_on_forced / 2
                c.end_s = round(min(duration, c.end_s + half), 3)
                nxt.start_s = round(max(0.0, nxt.start_s - half), 3)
                # ownership boundary stays at the original cut -> merge keeps one copy of the overlap words
    return chunks


def plan(samples: np.ndarray | None, sr: int, cfg: SegmentationConfig,
         duration: float | None = None) -> tuple[list[Chunk], dict]:
    """Returns (chunks, info). ``info`` records the detector actually used, for reproducibility.
    ``samples`` may be None for duration-only strategies (full / fixed / overlap) when ``duration`` is given."""
    duration = duration if duration is not None else len(samples) / sr
    s = cfg.canonical
    if samples is None and s not in ("full", "fixed", "overlap"):
        raise ValueError(f"strategy {s} needs the audio samples")
    info: dict = {"strategy": s, "requested": cfg.strategy, "label": cfg.label()}
    if s == "full":
        return [Chunk(0, 0.0, round(duration, 3), 0.0, round(duration, 3), "end")], info
    if s == "fixed":
        return plan_fixed(duration, cfg.chunk_seconds), info
    if s == "overlap":
        ov = cfg.overlap_seconds or min(2.0, cfg.chunk_seconds / 4)
        info["overlap_seconds"] = ov
        return plan_fixed(duration, cfg.chunk_seconds, ov), info
    if s == "adaptive":
        win = cfg.search_window_s or (3.0 if cfg.strategy == "vad" else 2.0)
        info["search_window_s"] = win
        return plan_vad(samples, sr, cfg.chunk_seconds, search_window_s=win), info
    if s in ("silence", "silero_vad", "hybrid"):
        detector = "energy" if s == "silence" else "silero"
        regions, used = vad.speech_regions(samples, sr, detector, _vad_params(cfg))
        pauses = vad.pauses_from_regions(regions, duration)
        info.update(detector=used, speech_regions=len(regions), pauses=len(pauses),
                    speech_s=round(sum(b - a for a, b in regions), 2))
        if used.startswith("silero"):
            info["silero_vad_version"] = vad.silero_version()
        chunks = pack_by_pauses(samples, sr, pauses, cfg, cfg.overlap_seconds if s == "hybrid" else 0.0)
        info["forced_cuts"] = sum(1 for c in chunks if c.cut_reason == "forced")
        return chunks, info
    raise ValueError(f"Unknown segmentation strategy {cfg.strategy}. Use one of {STRATEGIES}")
