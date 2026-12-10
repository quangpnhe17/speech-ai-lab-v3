"""File transcription pipeline (shared by File Transcription and Benchmark).

Upload -> validation -> FFmpeg decode/resample to 16 kHz mono (normalized copy, original kept) ->
chunk plan -> provider calls (cancellable, real progress) -> merge -> transcript + metrics.
"""
from __future__ import annotations

import statistics
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from app.audio import chunking
from app.audio.ffmpeg import ALLOWED_EXTENSIONS, decode_to_wav, probe
from app.audio.io import read_all, read_segment, wav_duration
from app.core.config import get_settings
from app.core.errors import AppError
from app.providers.stt.base import CancelToken, STTOptions, STTProvider, STTResult
from app.storage import store

from app.audio import preprocess as pre
from app.audio import segmentation as seg
from app.transcript import processing as tp

CHUNK_STRATEGIES = seg.STRATEGIES + tuple(seg.ALIASES)
# V2 name kept: "chunking" configuration == segmentation configuration (superset, same first fields)
ChunkingConfig = seg.SegmentationConfig


@dataclass
class RunMetrics:
    audio_duration_s: float
    processing_s: float = 0.0
    cold_start_s: float = 0.0
    cold_start: bool = False
    preprocess_s: float = 0.0
    time_to_first_transcript_s: float | None = None
    chunk_latencies_s: list[float] = field(default_factory=list)
    chunks_total: int = 0
    chunks_skipped_silence: int = 0
    api_calls: int = 0
    failed_chunks: int = 0

    @property
    def rtf(self) -> float | None:
        return round(self.processing_s / self.audio_duration_s, 4) if self.audio_duration_s > 0 else None

    def to_dict(self) -> dict:
        lat = self.chunk_latencies_s
        d = {"audio_duration_s": round(self.audio_duration_s, 3), "processing_s": round(self.processing_s, 3),
             "rtf": self.rtf, "rtf_definition": "processing_s / audio_duration_s (excludes model cold start)",
             "cold_start": self.cold_start, "cold_start_s": round(self.cold_start_s, 3),
             "preprocess_s": round(self.preprocess_s, 3),
             "time_to_first_transcript_s": round(self.time_to_first_transcript_s, 3)
             if self.time_to_first_transcript_s is not None else None,
             "time_to_final_transcript_s": round(self.processing_s, 3),
             "chunks_total": self.chunks_total, "chunks_skipped_silence": self.chunks_skipped_silence,
             "failed_chunks": self.failed_chunks, "api_calls": self.api_calls,
             "chunk_latency": latency_stats(lat)}
        return d


def latency_stats(values: list[float]) -> dict:
    """Percentiles only when there are enough samples; always report the sample count."""
    n = len(values)
    out: dict = {"count": n}
    if not n:
        return out
    out.update(mean_s=round(statistics.fmean(values), 4), min_s=round(min(values), 4), max_s=round(max(values), 4))
    s = sorted(values)

    def pct(p: float) -> float:
        k = (n - 1) * p
        f, c = int(np.floor(k)), int(np.ceil(k))
        return round(s[f] + (s[c] - s[f]) * (k - f), 4)

    out["p50_s"] = pct(0.5) if n >= 2 else None
    out["p95_s"] = pct(0.95) if n >= 20 else None
    out["p99_s"] = pct(0.99) if n >= 100 else None
    out["percentile_note"] = "p50 needs >=2, p95 >=20, p99 >=100 samples"
    return out


def validate_and_normalize(src: Path, work_dir: Path) -> tuple[dict, Path, float]:
    """Probe + decode once to ``work_dir/normalized_16k.wav``. Returns (info, wav_path, decode_seconds)."""
    if src.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise AppError(f"Unsupported file type {src.suffix}. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
                       code="unsupported_format", status_code=415)
    info = probe(src)
    if info.duration_s > get_settings().max_audio_minutes * 60:
        raise AppError(f"Audio longer than MAX_AUDIO_MINUTES={get_settings().max_audio_minutes}",
                       code="audio_too_long", status_code=413)
    dst = work_dir / "normalized_16k.wav"
    secs = 0.0
    if not dst.exists():
        secs = decode_to_wav(src, dst, sample_rate=16000)
    return info.to_dict(), dst, secs


def run_transcription(provider: STTProvider, wav_path: Path, options: STTOptions, chunk_cfg: ChunkingConfig,
                      cancel: CancelToken | None = None,
                      on_progress: Callable[[int, int, dict | None], None] | None = None,
                      pre_cfg: pre.PreprocessConfig | None = None,
                      post_cfg: tp.PostprocessConfig | None = None) -> tuple[STTResult, RunMetrics]:
    """Audio -> (preprocessing) -> segmentation -> engine per chunk -> merge -> (repair) -> paragraphs.

    ``result.text`` is the merged transcript used for WER; ``result.pipeline`` keeps the raw chunk outputs, the
    merged raw text and the formatted (paragraph) text separately, plus the configuration actually applied.
    """
    post_cfg = post_cfg or tp.PostprocessConfig()
    duration = wav_duration(wav_path)
    m = RunMetrics(audio_duration_s=duration)
    # cold start (local models) is measured separately and excluded from processing time / RTF
    if hasattr(provider, "ensure_loaded"):
        m.cold_start, m.cold_start_s = provider.ensure_loaded(options.device)
    t0 = time.perf_counter()
    pipeline: dict = {"segmentation": chunk_cfg.to_dict(), "preprocessing": (pre_cfg or pre.PreprocessConfig()).to_dict(),
                      "postprocessing": post_cfg.to_dict()}
    if chunk_cfg.canonical == "full":
        m.chunks_total = 1
        use_file = _prefers_file(provider, duration) and (pre_cfg is None or pre_cfg.is_identity)
        res = provider.transcribe_file(wav_path, options, cancel) if use_file else None
        if res is None:
            audio, sr = read_all(wav_path)
            audio = pre.apply(audio, sr, pre_cfg)
            res = provider.transcribe(audio, sr, options, cancel)
        m.processing_s = time.perf_counter() - t0
        m.time_to_first_transcript_s = m.processing_s
        m.chunk_latencies_s.append(m.processing_s)
        m.api_calls = int(res.usage.get("api_calls", 0) or 0)
        whole = chunking.Chunk(0, 0.0, duration, 0.0, duration, "end")
        raw = {"text": res.text, "words": res.words, "segments": res.segments}
        proc = tp.process([(whole, raw)], tp.PostprocessConfig(**{**post_cfg.to_dict(), "merge": "concat",
                                                                     "repair_boundaries": False}))
        pipeline.update(segmentation_info={"strategy": "full", "chunks": 1},
                        raw_chunks=[{"index": 0, "start": 0.0, "end": round(duration, 3), "cut_reason": "end",
                                     "text": res.text}],
                        raw_text=res.text, formatted_text=proc["formatted_text"], paragraphs=proc["paragraphs"],
                        repaired_joins=0)
        res.pipeline = pipeline
        if on_progress:
            on_progress(1, 1, {"start": 0.0, "end": duration, "text": res.text})
        return res, m

    plan, seg_info = _plan(wav_path, duration, chunk_cfg)
    m.chunks_total = len(plan)
    results: list[tuple[chunking.Chunk, dict]] = []
    usage_total: dict = {}
    model_name, device = provider.model_name, None
    for i, ch in enumerate(plan):
        if cancel:
            cancel.raise_if_cancelled()
        audio, sr = read_segment(wav_path, ch.start_s, ch.end_s)
        audio = pre.apply(audio, sr, pre_cfg)
        if chunk_cfg.skip_silence and chunking.is_silence(audio, sr):
            m.chunks_skipped_silence += 1
            results.append((ch, {"text": "", "words": [], "segments": [], "skipped": True}))
            if on_progress:
                on_progress(i + 1, len(plan), None)
            continue
        tc = time.perf_counter()
        r = provider.transcribe(audio, sr, options, cancel)
        m.chunk_latencies_s.append(time.perf_counter() - tc)
        if m.time_to_first_transcript_s is None and r.text.strip():
            m.time_to_first_transcript_s = time.perf_counter() - t0
        for k, v in r.usage.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                usage_total[k] = usage_total.get(k, 0) + v
        model_name, device = r.model or model_name, r.device
        results.append((ch, {"text": r.text, "words": r.words, "segments": r.segments}))
        if on_progress:
            on_progress(i + 1, len(plan), {"start": ch.start_s, "end": ch.end_s, "text": r.text})
    proc = tp.process(results, post_cfg)
    m.processing_s = time.perf_counter() - t0
    m.api_calls = int(usage_total.get("api_calls", 0))
    usage_total["audio_seconds"] = round(duration, 3)
    pipeline.update(segmentation_info=seg_info,
                    raw_chunks=[{"index": c.index, "start": c.start_s, "end": c.end_s, "cut_reason": c.cut_reason,
                                 "text": r.get("text", ""), "skipped_silence": r.get("skipped", False)}
                                for c, r in results],
                    raw_text=proc["raw_text"], formatted_text=proc["formatted_text"], paragraphs=proc["paragraphs"],
                    repaired_joins=proc["repaired_joins"])
    res = STTResult(text=proc["text"], words=proc["words"], segments=proc["segments"], usage=usage_total,
                    model=model_name, device=device, inference_s=m.processing_s)
    res.pipeline = pipeline
    return res, m


def _prefers_file(provider: STTProvider, duration: float) -> bool:
    if provider.id == "aws-transcribe-batch":
        return True
    if provider.id == "gemini":
        return duration > 9 * 60  # beyond inline 20 MB limit for 16 kHz PCM16 WAV
    return False


def _plan(wav_path: Path, duration: float, cfg: ChunkingConfig) -> tuple[list[chunking.Chunk], dict]:
    if cfg.canonical not in seg.STRATEGIES:
        raise AppError(f"Unknown segmentation strategy {cfg.strategy}. Use one of {CHUNK_STRATEGIES}")
    if cfg.canonical in ("fixed", "overlap"):  # duration-only plans: no need to hold the audio in RAM
        return seg.plan(None, 16000, cfg, duration=duration)
    if duration > 2 * 3600:
        raise AppError("Audio-driven segmentation loads audio in RAM; limited to 2 h", code="audio_too_long")
    audio, sr = read_all(wav_path)
    return seg.plan(audio, sr, cfg)


def save_transcription(tid: str, *, source: dict, provider: STTProvider, options: STTOptions,
                       chunk_cfg: ChunkingConfig, result: STTResult, metrics: RunMetrics, resources: dict,
                       cost: dict) -> dict:
    d = store.entity_dir("transcriptions", tid, create=True)
    store.write_text(d / "transcript.txt", result.text)
    store.write_json(d / "segments.json", {"segments": result.segments, "words": result.words})
    pl = result.pipeline or {}
    # raw engine output and the readable (formatted) variant are stored separately; never overwritten
    store.write_text(d / "transcript_raw.txt", pl.get("raw_text", result.text))
    store.write_text(d / "transcript_formatted.txt", pl.get("formatted_text", result.text))
    store.write_json(d / "pipeline.json", pl)
    metrics_d = {**metrics.to_dict(), "resources": resources, "usage": result.usage, "cost": cost}
    store.write_json(d / "metrics.json", metrics_d)
    meta = {"id": tid, "created_at": store.now_iso(), "source": source, "provider": provider.id,
            "provider_name": provider.name, "model": result.model, "device": result.device,
            "options": {k: v for k, v in options.__dict__.items()}, "chunking": chunk_cfg.to_dict(),
            "pipeline": {k: pl.get(k) for k in ("segmentation", "preprocessing", "postprocessing", "segmentation_info")},
            "inference_mode": "batch" if chunk_cfg.canonical == "full" else "chunked",
            "text_preview": result.text[:200], "metrics": {"rtf": metrics.rtf, "processing_s": round(metrics.processing_s, 3),
                                                          "audio_duration_s": round(metrics.audio_duration_s, 3)}}
    store.write_json(d / "metadata.json", meta)
    return meta
