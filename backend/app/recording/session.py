"""Live recording sessions: ONE audio source, N independent recognition targets.

Used by Live Transcription (1 target), Live Benchmark (N targets, one microphone) and Replay Benchmark (a stored
file fed at real-time pace instead of a microphone). There is a single capture/persistence path; targets never
touch the microphone or each other.

  audio frames (WS or replay feeder) --> audio.pcm on disk (flushed, never blocks on AI) --> per-target segmenter
     \--> session noise floor + per-frame speech flags (shared, cheap)
  per target: segmenter -> ChunkTask list (sample ranges, no audio copies) -> own worker -> provider in the shared
  bounded pools (local: MAX_INFERENCE_WORKERS, cloud: MAX_CLOUD_WORKERS) -> final / partial events tagged with the
  target id. A slow target only grows its OWN backlog; audio is on disk, so nothing is lost and other targets
  are not blocked (they still share the same CPU/GPU, which is reported, never hidden).

Live segmentation strategies (per target):
  endpoint  speech-driven: close a segment when a pause >= min_pause_s follows speech (energy detector against
            the session's running noise floor, or Silero VAD), cutting in the middle of the pause; force a cut at
            max_segment_s at the quietest point of the last 2 s. Never cuts on a time grid.
  adaptive  V2 behaviour: target chunk_seconds, cut at the quietest point of the last min(2 s, pending/2).
  fixed     hard cut every chunk_seconds (Phase-1-like control).

Partial results = re-decoding the still-open segment (local engines only, never cloud: no hidden cost), only when
NO target has pending work. This is buffered inference, NOT native streaming. Native streaming providers
(Amazon Transcribe streaming) receive the audio as it arrives and produce their own partial/final events.

Protocol
  client -> {"type":"start", "targets":[{id,label,provider,device,precision,live:{...},postprocessing:{...}}],
             "confirm_cloud":bool, "sample_rate":16000, "name"}            (V2 form {provider,...} still accepted)
  client -> binary: uint32 LE sequence number + PCM16 LE mono 16 kHz; {"type":"pause"|"resume"|"stop"|"ping"}
  server -> ready{targets} | ack | partial{target} | final{target} | stats | target_status | backpressure | gap |
            error{target?} | paused | resumed | stopping | stopped{targets}
"""
from __future__ import annotations

import asyncio
import json
import logging
import struct
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect

from app.audio import chunking, vad
from app.audio import preprocess as pre
from app.audio.io import pcm16_file_to_wav, read_pcm16_range
from app.core.config import get_settings
from app.core.errors import AppError, classify_exception
from app.jobs.manager import manager as job_manager
from app.providers.registry import get_stt
from app.providers.stt.base import STTOptions
from app.services.transcription import latency_stats
from app.storage import store
from app.transcript import processing as tp

log = logging.getLogger(__name__)
SESSIONS: dict[str, "RecordingSession"] = {}
FRAME_S = 0.1


@dataclass
class ChunkTask:
    index: int
    start: int  # sample index
    end: int
    cut_reason: str = "forced"
    created_at: float = field(default_factory=time.perf_counter)


def _live_cfg(raw: dict | None) -> dict:
    d = {"strategy": "endpoint", "chunk_seconds": 10.0, "min_pause_s": 0.6, "min_segment_s": 1.5,
         "max_segment_s": 20.0, "detector": "energy", "partials": True}
    d.update({k: v for k, v in (raw or {}).items() if v is not None})
    return d


class LiveTarget:
    def __init__(self, session: "RecordingSession", cfg: dict) -> None:
        self.s = session
        self.cfg = cfg
        self.id = str(cfg.get("id") or "main")
        self.label = cfg.get("label") or cfg["provider"]
        self.provider = get_stt(cfg["provider"])
        self.live = _live_cfg(cfg.get("live"))
        self.post = tp.PostprocessConfig(**{k: v for k, v in (cfg.get("postprocessing") or {}).items()
                                            if k in tp.PostprocessConfig.__dataclass_fields__})
        self.pre_cfg = pre.PreprocessConfig(**{k: v for k, v in (cfg.get("preprocessing") or {}).items()
                                               if k in pre.PreprocessConfig.__dataclass_fields__})
        self.mode = "native_streaming" if self.provider.capabilities.native_streaming else "chunked"
        self.device = cfg.get("device") if self.provider.provider_type == "local" else None
        self.options = STTOptions(device=self.device, precision=cfg.get("precision") or "fp32", timestamps=True,
                                  model=cfg.get("model"), extra=cfg.get("extra") or {})
        self.partials = bool(self.live.get("partials", True)) and self.provider.provider_type == "local"
        self.status = "pending"  # pending | loading | running | failed | ineligible | finishing | completed
        self.reason: str | None = None
        self.queue: deque[ChunkTask] = deque()
        self.wake = asyncio.Event()
        self.chunk_start = 0
        self.next_index = 0
        self.finals: list[dict] = []
        self.latencies: list[float] = []
        self.inferred_audio_s = 0.0  # audio seconds actually sent to the engine (for the real-time factor)
        self.inference_s = 0.0  # wall seconds spent inside the engine for those segments
        self.queue_waits: list[float] = []
        self.finalization_lags: list[float] = []  # audio seconds between segment end and the final event
        self.errors: list[dict] = []
        self.worker_busy = False
        self.cold_start_s = 0.0
        self.first_final_at: float | None = None
        self.partial_count = 0
        self.partial_stability: list[float] = []
        self._last_partial: dict | None = None
        self._last_partial_end = 0
        self._worker: asyncio.Task | None = None
        self._partial_task: asyncio.Task | None = None
        self._stream = None
        self._send_q: asyncio.Queue | None = None
        self._sender: asyncio.Task | None = None
        self._stream_offset = 0.0
        self._last_check = 0
        self._done = asyncio.Event()

    # ------------------------------------------------------------------ info
    @property
    def sr(self) -> int:
        return self.s.sr

    @property
    def active(self) -> bool:
        return self.status in ("running", "finishing")

    def describe(self) -> dict:
        return {"id": self.id, "label": self.label, "provider": self.provider.id, "provider_name": self.provider.name,
                "type": self.provider.provider_type, "device": self.device, "precision": self.options.precision,
                "mode": self.mode, "live": self.live, "postprocessing": self.post.to_dict(),
                "preprocessing": self.pre_cfg.to_dict(), "partials": self.partials if self.mode == "chunked" else True,
                "status": self.status, "reason": self.reason}

    def backlog_seconds(self) -> float:
        pending = sum(t.end - t.start for t in self.queue)
        return round((pending + max(0, self.s.received - self.chunk_start)) / self.sr, 2)

    def pending_work(self) -> bool:
        return bool(self.queue) or self.worker_busy

    def rtf(self) -> float | None:
        """Real-time factor of the engine itself (inference seconds / audio seconds). Chunked mode only: a
        native-streaming engine runs remotely alongside the audio, so no inference time is measurable."""
        if self.mode != "chunked" or self.inferred_audio_s <= 0:
            return None
        return round(self.inference_s / self.inferred_audio_s, 4)

    def stats(self) -> dict:
        s = self.s
        return {"target": self.id, "status": self.status, "processed_chunks": len(self.finals),
                "queue_size": len(self.queue), "backlog_s": self.backlog_seconds(), "worker_busy": self.worker_busy,
                "processed_audio_s": round(max((f["end"] for f in self.finals), default=0.0), 2),
                "last_latency_s": round(self.latencies[-1], 3) if self.latencies else None,
                "latency_mean_s": round(float(np.mean(self.latencies)), 3) if self.latencies else None,
                "rtf": self.rtf(),
                "time_to_first_final_s": round(self.first_final_at - s.started_wall, 3)
                if self.first_final_at else None,
                "error_count": len(self.errors)}

    async def emit(self, msg: dict) -> None:
        await self.s.send({**msg, "target": self.id})

    # ------------------------------------------------------------------ lifecycle
    async def start(self) -> None:
        self.status = "loading"
        await self.s.send({"type": "target_status", "target": self.id, "status": "loading"})
        try:
            if self.mode == "chunked":
                if hasattr(self.provider, "ensure_loaded"):
                    loop = asyncio.get_running_loop()
                    t0 = time.perf_counter()
                    await self.s.send({"type": "status", "target": self.id, "message": "loading model..."})
                    await loop.run_in_executor(job_manager.local_pool, self.provider.ensure_loaded, self.device)
                    self.cold_start_s = time.perf_counter() - t0
                self._worker = asyncio.create_task(self._inference_worker())
                if self.partials:
                    self._partial_task = asyncio.create_task(self._partial_loop())
            else:
                await self._open_stream()
            self.status = "running"
        except AppError as e:
            self.status, self.reason = "failed", f"{e.code}: {e.message}"
            self.errors.append({"code": e.code, "message": e.message})
            await self.emit({"type": "error", "code": e.code, "message": e.message})
        except Exception as e:  # noqa: BLE001 - isolate this target, keep the session alive
            self.status, self.reason = "failed", f"{type(e).__name__}: {e}"
            self.errors.append({"code": classify_exception(e, "provider_error"), "message": str(e)})
            await self.emit({"type": "error", "code": "provider_error", "message": self.reason})
        await self.s.send({"type": "target_status", "target": self.id, "status": self.status, "reason": self.reason})

    async def _open_stream(self) -> None:
        self._stream_offset = self.s.received / self.sr

        async def on_event(kind: str, seg: dict):
            seg = {**seg, "start": round(seg["start"] + self._stream_offset, 3),
                   "end": round(seg["end"] + self._stream_offset, 3)}
            if kind == "final":
                if self.first_final_at is None and seg.get("text"):
                    self.first_final_at = time.time()
                lag = max(0.0, self.s.received / self.sr - seg["end"])
                self.latencies.append(lag)
                self.finalization_lags.append(lag)
                final = {"index": len(self.finals), **seg, "latency_s": round(lag, 3), "cut_reason": "provider",
                         "raw_text": seg.get("text", ""), "display_text": seg.get("text", ""),
                         "new_paragraph": False}
                self.finals.append(final)
                await self.emit({"type": "final", **final})
            else:
                await self.emit({"type": "partial", **seg})

        if hasattr(self.provider, "open_stream"):
            # provider-owned native stream (e.g. Gemini Live); same start/send/finish + on_event contract
            self._stream = self.provider.open_stream(self.sr, on_event, self.options)
        else:
            from app.providers.stt.aws_transcribe import AwsStreamingSession
            self._stream = AwsStreamingSession(self.sr, on_event)
        await self._stream.start()
        # audio is handed to the stream by this target's own sender task: a slow network to one vendor never
        # delays persistence of the shared audio or the other targets
        self._send_q = asyncio.Queue()
        self._sender = asyncio.create_task(self._send_loop(self._stream, self._send_q))

    async def _send_loop(self, stream, q: asyncio.Queue) -> None:
        while True:
            pcm = await q.get()
            if pcm is None:
                return
            if not self.active:
                continue
            try:
                await stream.send(pcm)
            except Exception as e:  # noqa: BLE001 - isolate this target
                await self.fail("provider_error", f"stream error: {type(e).__name__}: {e}")
                return

    async def _close_stream(self) -> None:
        """Flush queued audio into the stream, end it and wait for its last events."""
        stream, self._stream = self._stream, None
        if self._send_q is not None:
            self._send_q.put_nowait(None)
        if self._sender is not None:
            await self._sender
        self._send_q = self._sender = None
        if stream is not None:
            await stream.finish()

    async def fail(self, code: str, message: str) -> None:
        """Mark this target failed (mid-session). Other targets and the shared recording are unaffected."""
        self.errors.append({"code": code, "message": message})
        self.status, self.reason = "failed", message
        await self.emit({"type": "error", "code": code, "message": message})
        await self.s.send({"type": "target_status", "target": self.id, "status": self.status, "reason": self.reason})

    # ------------------------------------------------------------------ audio arrival
    async def on_audio(self, pcm: bytes) -> None:
        if not self.active:
            return
        if self.mode == "native_streaming":
            if self._send_q is not None:
                self._send_q.put_nowait(pcm)
            return
        await self._maybe_cut()

    async def _maybe_cut(self, force: bool = False) -> None:
        received = self.s.received
        pending = received - self.chunk_start
        if pending <= 0:
            return
        if force:
            return self._enqueue(ChunkTask(self.next_index, self.chunk_start, received, "end"))
        st = self.live["strategy"]
        if st == "fixed":
            n = int(float(self.live["chunk_seconds"]) * self.sr)
            if pending >= n:
                self._enqueue(ChunkTask(self.next_index, self.chunk_start, self.chunk_start + n, "forced"))
            return
        if st == "adaptive":
            n = int(float(self.live["chunk_seconds"]) * self.sr)
            if pending >= n:
                self._enqueue(ChunkTask(self.next_index, self.chunk_start, self._quiet_cut(received, pending),
                                        "forced"))
            return
        # endpoint (speech-driven)
        max_n = int(float(self.live["max_segment_s"]) * self.sr)
        if pending >= max_n:
            self._enqueue(ChunkTask(self.next_index, self.chunk_start, self._quiet_cut(received, pending), "forced"))
            return
        pause_n = int(float(self.live["min_pause_s"]) * self.sr)
        if pending < int(float(self.live["min_segment_s"]) * self.sr) or pending <= pause_n:
            return
        if received - self._last_check < int(0.2 * self.sr):  # check every ~200 ms
            return
        self._last_check = received
        if not self.s.speech_between(self.chunk_start, received - pause_n):
            return  # nothing said yet in this segment: keep waiting (silence is kept on disk regardless)
        tail = read_pcm16_range(self.s.pcm_path, self.sr, received - pause_n, received)
        if vad.tail_is_pause(tail, self.sr, pause_n / self.sr, self.s.noise_floor_db(), self.s.vad_params,
                             self.live.get("detector", "energy")):
            self._enqueue(ChunkTask(self.next_index, self.chunk_start, received - pause_n // 2, "pause"))

    def _quiet_cut(self, received: int, pending: int) -> int:
        win = min(2 * self.sr, pending // 2)
        tail = read_pcm16_range(self.s.pcm_path, self.sr, received - win, received)
        cut = chunking.find_silence_cut(tail, self.sr, 0, win / self.sr)
        return received - win + int(cut * self.sr)

    def _enqueue(self, task: ChunkTask) -> None:
        self.queue.append(task)
        self.next_index += 1
        self.chunk_start = task.end
        self._last_partial_end = task.end
        self._last_check = task.end
        self.wake.set()
        if len(self.queue) > get_settings().live_queue_max:
            asyncio.create_task(self.emit({
                "type": "backpressure", "queue_size": len(self.queue), "backlog_s": self.backlog_seconds(),
                "message": "This target is slower than real time; audio is stored on disk and will be "
                           "transcribed when it catches up."}))

    # ------------------------------------------------------------------ inference
    def _pool(self):
        return job_manager.local_pool if self.provider.provider_type == "local" else job_manager.cloud_pool

    async def _inference_worker(self) -> None:
        loop = asyncio.get_running_loop()
        try:
            while self.active:
                if not self.queue:
                    if self.s.state == "stopped_input":
                        break
                    self.wake.clear()
                    await self.wake.wait()
                    continue
                task = self.queue.popleft()
                self.worker_busy = True
                try:
                    await self._process(loop, task)
                finally:
                    self.worker_busy = False
                    await self.s.send({"type": "stats", **self.stats(), **self.s.session_stats()})
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 - a bug/crash in this target must never stall the session
            log.exception("target %s worker crashed", self.id)
            self.queue.clear()
            await self.fail(classify_exception(e, "provider_error"), f"worker crashed: {type(e).__name__}: {e}")
        finally:
            self._done.set()

    async def _process(self, loop, task: ChunkTask) -> None:
        wait = time.perf_counter() - task.created_at
        audio = read_pcm16_range(self.s.pcm_path, self.sr, task.start, task.end)
        start_s, end_s = task.start / self.sr, task.end / self.sr
        base = {"index": task.index, "start": round(start_s, 3), "end": round(end_s, 3), "cut_reason": task.cut_reason,
                "queue_wait_s": round(wait, 3)}
        if chunking.is_silence(audio, self.sr):
            final = {**base, "text": "", "raw_text": "", "display_text": "", "silence": True, "latency_s": 0.0,
                     "words": []}
        else:
            audio = pre.apply(audio, self.sr, self.pre_cfg)
            t0 = time.perf_counter()
            try:
                res = await loop.run_in_executor(self._pool(), self.provider.transcribe, audio, self.sr, self.options,
                                                 None)
            except Exception as e:  # noqa: BLE001 - provider timeout / network / OOM: report, keep going
                code = e.code if isinstance(e, AppError) else classify_exception(e, "provider_error")
                msg = e.message if isinstance(e, AppError) else f"{type(e).__name__}: {e}"
                self.errors.append({"chunk": task.index, "code": code, "message": msg, "start": base["start"],
                                    "end": base["end"]})
                await self.emit({"type": "error", "chunk": task.index, "code": code, "message": msg})
                # the audio range is kept: it appears in the transcript as an explicit gap marker
                final = {**base, "text": "", "raw_text": "", "display_text": "", "failed": True, "latency_s": None,
                         "words": []}
                self.finals.append(final)
                await self.emit({"type": "final", **final})
                return
            lat = time.perf_counter() - t0
            self.latencies.append(lat)
            self.inference_s += lat
            self.inferred_audio_s += end_s - start_s
            self.queue_waits.append(wait)
            text = res.text.strip()
            if self.first_final_at is None and text:
                self.first_final_at = time.time()
            words = [{**w, "start": round(w["start"] + start_s, 3), "end": round(w["end"] + start_s, 3)}
                     for w in res.words]
            final = {**base, "text": text, "raw_text": text, "display_text": text, "words": words,
                     "latency_s": round(lat, 3), "usage": res.usage}
            self._score_partial(text)
        self.finalization_lags.append(round(max(0.0, (self.s.received - task.end) / self.sr), 3))
        final["finalized_at_audio_s"] = round(self.s.received / self.sr, 3)
        self._link_with_previous(final)
        self.finals.append(final)
        await self.emit({"type": "final", **final})

    def _link_with_previous(self, final: dict) -> None:
        """Readable presentation of consecutive finals: boundary repair at forced cuts and paragraph decision."""
        prev = next((f for f in reversed(self.finals) if f.get("display_text")), None)
        final["new_paragraph"] = False
        if not prev or not final.get("display_text"):
            return
        last_end = prev["words"][-1]["end"] if prev.get("words") else prev["end"]
        first_start = final["words"][0]["start"] if final.get("words") else final["start"]
        gap = first_start - last_end
        if self.post.repair_boundaries and prev.get("cut_reason") == "forced" and gap < self.post.repair_max_pause_s:
            p_txt, c_txt = tp.join_live_text(prev["display_text"], final["display_text"], True)
            if p_txt != prev["display_text"]:
                prev["display_text"] = p_txt
                final["prev_index"], final["prev_display_text"] = prev["index"], p_txt
            final["display_text"] = c_txt
        ends_sentence = prev["display_text"].rstrip().endswith(tuple(".?!…"))
        final["new_paragraph"] = bool(self.post.paragraphs and ends_sentence and gap >= self.post.paragraph_pause_s)

    def _score_partial(self, final_text: str) -> None:
        """Stability: share of the last partial's words that the final kept at the same position."""
        lp = self._last_partial
        self._last_partial = None
        if not lp or not lp.get("text"):
            return
        pw, fw = lp["text"].lower().split(), final_text.lower().split()
        if pw:
            same = sum(1 for a, b in zip(pw, fw) if a == b)
            self.partial_stability.append(same / len(pw))

    async def _partial_loop(self) -> None:
        loop = asyncio.get_running_loop()
        interval = get_settings().live_partial_interval_seconds
        while self.s.state in ("recording", "paused") and self.active:
            await asyncio.sleep(interval)
            if self.s.state != "recording" or self.s.any_local_pending_work():
                # finals of every LOCAL target first (they share this machine's CPU/GPU): partials never delay
                # finals. Cloud targets are not waited for: their queue does not use local compute.
                continue
            start, end = self.chunk_start, self.s.received
            if end - start < self.sr or end - self._last_partial_end < self.sr * 0.5:
                continue
            audio = read_pcm16_range(self.s.pcm_path, self.sr, start, end)
            if chunking.is_silence(audio, self.sr):
                continue
            audio = pre.apply(audio, self.sr, self.pre_cfg)
            try:
                res = await loop.run_in_executor(job_manager.local_pool, self.provider.transcribe, audio, self.sr,
                                                 self.options, None)
            except Exception:  # noqa: BLE001 - a failed partial is not an error of the transcript
                continue
            self._last_partial_end = end
            if self.chunk_start == start:  # segment not finalized meanwhile
                self.partial_count += 1
                self._last_partial = {"start": start, "text": res.text.strip()}
                await self.emit({"type": "partial", "start": round(start / self.sr, 3), "end": round(end / self.sr, 3),
                                 "text": res.text.strip()})

    async def pause(self) -> None:
        if self.mode == "native_streaming" and self._stream:
            await self._close_stream()  # avoid billing / stream timeout while paused
        elif self.active:
            await self._maybe_cut(force=True)  # finalize audio spoken before the pause

    async def resume(self) -> None:
        if self.mode == "native_streaming" and self.active:
            await self._open_stream()

    async def finish(self) -> None:
        """Flush the last (possibly short) segment and wait until every queued segment is transcribed.
        Bounded by LIVE_FINISH_TIMEOUT_SECONDS so one stuck engine cannot hold back the others' results."""
        if self.status not in ("running",):
            self.wake.set()
            if self._partial_task:
                self._partial_task.cancel()
            if self._worker is None:
                self._done.set()
            return
        self.status = "finishing"
        try:
            await asyncio.wait_for(self._drain(), timeout=get_settings().live_finish_timeout_seconds)
        except asyncio.TimeoutError:
            left = len(self.queue)
            self.queue.clear()
            if self._worker:
                self._worker.cancel()
            self._done.set()
            await self.fail("timeout", f"engine did not finish within {get_settings().live_finish_timeout_seconds:g} s "
                                       f"after stop ({left} segment(s) not transcribed; audio is kept)")
            return
        except Exception as e:  # noqa: BLE001
            await self.fail(classify_exception(e, "provider_error"), f"finish failed: {type(e).__name__}: {e}")
            return
        finally:
            if self._partial_task:
                self._partial_task.cancel()
        if self.status == "finishing":
            self.status = "completed"

    async def _drain(self) -> None:
        if self.mode == "chunked":
            await self._maybe_cut(force=True)
            self.wake.set()
            if self._worker:
                await self._done.wait()
        elif self._stream:
            await self._close_stream()

    # ------------------------------------------------------------------ results
    def ordered_finals(self) -> list[dict]:
        return sorted(self.finals, key=lambda f: f["start"])

    def raw_text(self) -> str:
        return " ".join(f["raw_text"] for f in self.ordered_finals() if f.get("raw_text"))

    def display_text(self) -> str:
        out = ""
        for f in self.ordered_finals():
            t = f.get("display_text")
            if not t:
                continue
            out += ("\n\n" if f.get("new_paragraph") else " ") + t if out else t
        return out.strip()

    def summary(self) -> dict:
        s = self.s
        proc_tail = (time.perf_counter() - s.stop_requested_at) if s.stop_requested_at and s.stopped_at is None else \
            (s.stopped_at - s.stop_requested_at if s.stop_requested_at and s.stopped_at else None)
        return {"target": self.id, "label": self.label, "provider": self.provider.id, "status": self.status,
                "reason": self.reason, "mode": self.mode, "device": self.device, "live": self.live,
                "chunks": len(self.finals), "failed_chunks": sum(1 for f in self.finals if f.get("failed")),
                "transcript": self.raw_text(), "formatted": self.display_text(),
                "latency": latency_stats(self.latencies), "queue_wait": latency_stats(self.queue_waits),
                "rtf": self.rtf(), "inferred_audio_s": round(self.inferred_audio_s, 3),
                "inference_s": round(self.inference_s, 3),
                "processed_audio_s": round(max((f["end"] for f in self.finals), default=0.0), 3),
                "finalization_lag": latency_stats(self.finalization_lags),
                "partials": {"count": self.partial_count,
                             "stability_mean": round(float(np.mean(self.partial_stability)), 3)
                             if self.partial_stability else None,
                             "definition": "share of the last partial's words kept at the same position in the final"},
                "errors": self.errors[:50], "cold_start_s": round(self.cold_start_s, 3),
                "time_to_first_final_s": round(self.first_final_at - s.started_wall, 3) if self.first_final_at else None,
                "time_to_final_after_stop_s": round(proc_tail, 3) if proc_tail is not None else None,
                "realtime": self._realtime_verdict()}

    def _realtime_verdict(self) -> str:
        lags = self.finalization_lags
        if not lags:
            return "unknown"
        return "kept_up" if float(np.percentile(lags, 90)) < 5.0 else "fell_behind"


class RecordingSession:
    def __init__(self, recording_id: str, cfg: dict, base_dir: Path | None = None) -> None:
        s = get_settings()
        self.id = recording_id
        self.dir = base_dir or store.entity_dir("recordings", recording_id, create=True)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.pcm_path = self.dir / "audio.pcm"
        self.sr = s.live_sample_rate
        self.cfg = cfg
        self.vad_params = vad.VadParams()
        self.targets: list[LiveTarget] = []
        for i, tc in enumerate(_target_configs(cfg)):
            tc.setdefault("id", f"t{i + 1}" if len(_target_configs(cfg)) > 1 else "main")
            self.targets.append(LiveTarget(self, tc))
        self.received = 0
        self.expected_seq = 0
        self.gaps: list[dict] = []
        self.state = "idle"
        self.ws: WebSocket | None = None
        self.events: list[dict] | None = None  # replay: timeline of server events
        self.created_at = store.now_iso()
        self.started_wall = time.time()
        self.t0 = time.perf_counter()
        self.pauses: list[dict] = []
        self.stop_requested_at: float | None = None
        self.stopped_at: float | None = None
        self._pcm = open(self.pcm_path, "ab")
        self._grace_task: asyncio.Task | None = None
        self._send_lock = asyncio.Lock()
        self._frame_db: deque[float] = deque(maxlen=1000)  # ~30 s of 30 ms frames for the noise floor
        self._speech_frames: list[bool] = []  # one flag per 100 ms of persisted audio

    # ------------------------------------------------------------------ messaging
    async def send(self, msg: dict) -> None:
        if self.events is not None:
            self.events.append({"t": round(time.perf_counter() - self.t0, 3),
                                "audio_s": round(self.received / self.sr, 3), **msg})
        ws = self.ws
        if ws is None:
            return
        try:
            async with self._send_lock:
                await ws.send_text(json.dumps(msg, ensure_ascii=False))
        except Exception:
            pass  # disconnected; transcript is kept in session and on disk

    def session_stats(self) -> dict:
        return {"received_s": round(self.received / self.sr, 2), "state": self.state}

    async def send_stats(self) -> None:
        main = self.targets[0].stats() if self.targets else {}
        await self.send({"type": "stats", **main, **self.session_stats(),
                         "targets": {t.id: t.stats() for t in self.targets},
                         "overflow_chunks": 0})

    def any_pending_work(self) -> bool:
        return any(t.pending_work() for t in self.targets if t.active)

    @staticmethod
    async def _guard(t: "LiveTarget", coro) -> None:
        try:
            await coro
        except Exception as e:  # noqa: BLE001
            log.exception("target %s failed", t.id)
            await t.fail(classify_exception(e, "provider_error"), f"{type(e).__name__}: {e}")

    def any_local_pending_work(self) -> bool:
        return any(t.pending_work() for t in self.targets if t.active and t.provider.provider_type == "local")

    # ------------------------------------------------------------------ shared signal state
    def noise_floor_db(self) -> float:
        return float(np.percentile(self._frame_db, 10)) if self._frame_db else -100.0

    def speech_between(self, a: int, b: int) -> bool:
        fa, fb = int(a / self.sr / FRAME_S), int(np.ceil(b / self.sr / FRAME_S))
        return any(self._speech_frames[fa:fb])

    def _analyze_frame(self, pcm: bytes) -> None:
        x = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        db = vad.frame_db(x, self.sr)
        self._frame_db.extend(db.tolist())
        thr = max(self.noise_floor_db() + self.vad_params.energy_margin_db, self.vad_params.energy_abs_floor_db)
        # 100 ms frames; partial frames at the end count proportionally
        n = max(1, round(len(x) / self.sr / FRAME_S))
        speech = bool(len(db)) and float(np.mean(db > thr)) >= 0.2
        self._speech_frames.extend([speech] * n)

    # ------------------------------------------------------------------ lifecycle
    def validate(self) -> None:
        """Eligibility per target (never fatal for the others)."""
        s = get_settings()
        cuda_local: str | None = None
        device_of: dict[str, str] = {}
        cuda_ok = None
        for t in self.targets:
            p = t.provider
            ok, reason = p.is_configured()
            if not ok:
                t.status, t.reason = "ineligible", f"not configured: {reason}"
                continue
            if p.provider_type == "cloud":
                if not s.allow_cloud:
                    t.status, t.reason = "ineligible", "cloud providers disabled (ALLOW_CLOUD=false)"
                    continue
                if not self.cfg.get("confirm_cloud"):
                    t.status, t.reason = "ineligible", "cloud_confirmation_required: audio would be sent to " + p.vendor
                    continue
            if p.provider_type == "local":
                dev = t.device or "cpu"
                if dev == "cuda":
                    if cuda_ok is None:
                        cuda_ok = bool(p.capabilities.gpu)
                    if not p.capabilities.gpu:
                        t.status, t.reason = "ineligible", "CUDA GPU not available for this engine"
                        continue
                    if s.local_gpu_exclusive and cuda_local and cuda_local != p.id:
                        t.status, t.reason = "ineligible", (f"only one local model may use the GPU at a time "
                                                            f"({cuda_local} already selected; 4 GB VRAM)")
                        continue
                    cuda_local = p.id
                if p.id in device_of and device_of[p.id] != dev:
                    t.status, t.reason = "ineligible", (f"{p.id} is already selected on {device_of[p.id]}: one model "
                                                        "instance cannot run on CPU and GPU at the same time")
                    continue
                device_of[p.id] = dev

    async def start(self) -> None:
        self.validate()
        self.state = "recording"
        self.started_wall = time.time()
        self.t0 = time.perf_counter()
        # targets start concurrently: a slow model load or cloud handshake does not delay the others
        await asyncio.gather(*(t.start() for t in self.targets if t.status == "pending"))
        self.write_metadata()
        main = self.targets[0]
        await self.send({"type": "ready", "recording_id": self.id, "provider": main.provider.id, "mode": main.mode,
                         "sample_rate": self.sr, "chunk_seconds": float(main.live.get("chunk_seconds") or 0),
                         "partials": main.partials, "resume_from_seq": self.expected_seq,
                         "cold_start_s": round(main.cold_start_s, 2),
                         "targets": [t.describe() for t in self.targets]})

    async def ingest(self, pcm: bytes) -> None:
        """Persist audio first, then let every target look at it."""
        if self.state != "recording":
            return
        self._pcm.write(pcm)
        self._pcm.flush()
        self.received += len(pcm) // 2
        self._analyze_frame(pcm)
        for t in self.targets:
            try:
                await t.on_audio(pcm)
            except Exception as e:  # noqa: BLE001 - one target's failure never stops the others
                log.exception("target %s failed on audio", t.id)
                await t.fail(classify_exception(e, "provider_error"), f"{type(e).__name__}: {e}")

    async def on_audio(self, data: bytes) -> None:
        if len(data) < 4:
            return
        seq = struct.unpack_from("<I", data, 0)[0]
        pcm = data[4:]
        if len(pcm) % 2:
            pcm = pcm[:-1]
        if seq < self.expected_seq:
            return  # duplicate after reconnect -> already persisted
        if seq > self.expected_seq:
            gap = {"expected": self.expected_seq, "got": seq, "at_s": round(self.received / self.sr, 2)}
            self.gaps.append(gap)
            await self.send({"type": "gap", **gap})
        self.expected_seq = seq + 1
        if self.state == "paused":
            return
        await self.ingest(pcm)
        if seq % 5 == 0:
            await self.send({"type": "ack", "seq": seq, "received_s": round(self.received / self.sr, 2)})

    async def pause(self) -> None:
        if self.state != "recording":
            return
        self.state = "paused"
        self.pauses.append({"at_audio_s": round(self.received / self.sr, 3), "wall": store.now_iso()})
        await asyncio.gather(*(self._guard(t, t.pause()) for t in self.targets))
        await self.send({"type": "paused", "received_s": round(self.received / self.sr, 2)})

    async def resume(self) -> None:
        if self.state != "paused":
            return
        self.state = "recording"
        await asyncio.gather(*(self._guard(t, t.resume()) for t in self.targets))
        await self.send({"type": "resumed", "received_s": round(self.received / self.sr, 2)})

    async def stop(self) -> dict:
        if self.state in ("stopped", "stopping", "stopped_input"):
            while self.state != "stopped":
                await asyncio.sleep(0.05)
            return self.summary()
        self.stop_requested_at = time.perf_counter()
        self.state = "stopped_input"  # no more audio accepted; workers drain their queues
        await self.send({"type": "stopping", "backlog_s": max((t.backlog_seconds() for t in self.targets), default=0)})
        await asyncio.gather(*(t.finish() for t in self.targets), return_exceptions=True)
        self._pcm.close()
        self.stopped_at = time.perf_counter()
        await asyncio.get_running_loop().run_in_executor(None, self._finalize_files)
        self.state = "stopped"
        summary = self.summary()
        await self.send({"type": "stopped", **summary})
        SESSIONS.pop(self.id, None)
        return summary

    def _finalize_files(self) -> None:
        wav = self.dir / "original.wav"
        pcm16_file_to_wav(self.pcm_path, wav, self.sr)
        self.pcm_path.unlink(missing_ok=True)
        for t in self.targets:
            td = self.dir / "targets" / _safe(t.id)
            store.write_json(td / "finals.json", {"target": t.describe(), "segments": t.ordered_finals()})
            store.write_text(td / "transcript_raw.txt", t.raw_text())
            store.write_text(td / "transcript_formatted.txt", t.display_text())
            store.write_json(td / "summary.json", t.summary())
        main = self.targets[0]
        # V2 layout (first target) kept for existing readers
        store.write_text(self.dir / "transcript.txt", main.raw_text())
        store.write_json(self.dir / "transcript.json", {"segments": main.ordered_finals()})
        self.write_metadata(final=True)

    def summary(self) -> dict:
        main = self.targets[0]
        ms = main.summary()
        return {"recording_id": self.id, "duration_s": round(self.received / self.sr, 3), "gaps": self.gaps,
                "chunks": ms["chunks"], "transcript": ms["transcript"], "formatted": ms["formatted"],
                "latency": ms["latency"], "queue_wait": ms["queue_wait"], "errors": ms["errors"], "mode": main.mode,
                "time_to_final_after_stop_s": ms["time_to_final_after_stop_s"],
                "time_to_first_final_s": ms["time_to_first_final_s"], "cold_start_s": ms["cold_start_s"],
                "targets": {t.id: t.summary() for t in self.targets}}

    def write_metadata(self, final: bool = False) -> None:
        main = self.targets[0]
        meta = {"id": self.id, "created_at": self.created_at, "status": "completed" if final else self.state,
                "provider": main.provider.id, "provider_name": main.provider.name, "mode": main.mode,
                "config": {k: v for k, v in self.cfg.items() if k not in ("type",)}, "sample_rate": self.sr,
                "duration_s": round(self.received / self.sr, 3), "pauses": self.pauses, "gaps": self.gaps,
                "targets": [t.describe() for t in self.targets], "kind": self.cfg.get("kind", "live"),
                "audio_file": "original.wav" if final else None,
                "name": self.cfg.get("name") or f"Recording {self.created_at[:19]}"}
        if final:
            meta["summary"] = self.summary()
        store.write_json(self.dir / "metadata.json", meta)

    # ------------------------------------------------------------------ disconnect handling
    def detach(self) -> None:
        self.ws = None
        if self.state in ("recording", "paused"):
            self._grace_task = asyncio.create_task(self._grace())

    async def _grace(self) -> None:
        await asyncio.sleep(get_settings().live_reconnect_grace_seconds)
        if self.ws is None and self.state in ("recording", "paused"):
            log.warning("recording %s: client did not reconnect, finalizing", self.id)
            await self.stop()


def _safe(k: str) -> str:
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in k)[:60] or "target"


def _target_configs(cfg: dict) -> list[dict]:
    """New form: cfg["targets"]. V2 form (single provider + chunk_seconds) maps to one 'adaptive' target so
    existing clients keep their exact behaviour."""
    if cfg.get("targets"):
        return [dict(t) for t in cfg["targets"]]
    live = {"strategy": "adaptive", "chunk_seconds": float(cfg.get("chunk_seconds") or get_settings().live_chunk_seconds),
            "partials": bool(cfg.get("partials", True))}
    if cfg.get("live"):
        live = cfg["live"]
    return [{"id": "main", "provider": cfg["provider"], "device": cfg.get("device"),
             "precision": cfg.get("precision", "fp32"), "live": live,
             "postprocessing": cfg.get("postprocessing") or {}}]


async def handle_ws(ws: WebSocket, recording_id: str) -> None:
    store.validate_id(recording_id)
    await ws.accept()
    session = SESSIONS.get(recording_id)
    if session:  # reconnect
        if session._grace_task:
            session._grace_task.cancel()
        session.ws = ws
        await session.send({"type": "resumed", "resume_from_seq": session.expected_seq,
                            "finals": session.targets[0].finals,
                            "targets_finals": {t.id: t.finals for t in session.targets},
                            "state": session.state, "mode": session.targets[0].mode})
    try:
        while True:
            msg = await ws.receive()
            if msg.get("type") == "websocket.disconnect":
                raise WebSocketDisconnect()
            if msg.get("bytes") is not None:
                if session and session.state in ("recording", "paused"):
                    await session.on_audio(msg["bytes"])
                continue
            data = json.loads(msg.get("text") or "{}")
            t = data.get("type")
            if t == "start" and session is None:
                if int(data.get("sample_rate", 16000)) != get_settings().live_sample_rate:
                    await ws.send_text(json.dumps({"type": "error", "code": "bad_sample_rate",
                                                   "message": "Client must resample to 16000 Hz"}))
                    continue
                try:
                    session = RecordingSession(recording_id, data)
                    SESSIONS[recording_id] = session
                    session.ws = ws
                    await session.start()
                    if not any(x.active for x in session.targets):
                        reasons = "; ".join(f"{x.label}: {x.reason}" for x in session.targets)
                        code = "cloud_confirmation_required" if "cloud_confirmation_required" in reasons else \
                            "no_runnable_target"
                        await session.send({"type": "error", "code": code, "message": reasons})
                        await session.stop()
                        session = None
                        break
                except AppError as e:
                    SESSIONS.pop(recording_id, None)
                    await ws.send_text(json.dumps({"type": "error", "code": e.code, "message": e.message}))
                    session = None
            elif t == "pause" and session:
                await session.pause()
            elif t == "resume" and session:
                await session.resume()
            elif t == "stop" and session:
                await session.stop()
                break
            elif t == "ping":
                await ws.send_text(json.dumps({"type": "pong", "t": data.get("t")}))
                if session:
                    await session.send_stats()
    except WebSocketDisconnect:
        if session and session.state not in ("stopped", "stopped_input"):
            session.detach()
    finally:
        try:
            await ws.close()
        except Exception:
            pass


async def run_replay(wav_path: Path, cfg: dict, out_dir: Path, speed: float = 1.0, cancel=None,
                     on_progress=None) -> dict:
    """Replay a stored 16 kHz mono WAV through the live pipeline at real-time pace (``speed`` x).

    Same code path as a microphone session (segmentation, queues, partials, finals) - only the audio source
    differs. Returns the session summary plus the full event timeline (wall time and audio time per event).
    """
    import soundfile as sf
    info = sf.info(str(wav_path))
    if info.samplerate != 16000 or info.channels != 1:
        raise AppError("Replay needs the normalized 16 kHz mono WAV", code="bad_sample_rate")
    sess = RecordingSession(store.new_id(), {**cfg, "kind": "replay", "name": cfg.get("name") or "replay"},
                            base_dir=out_dir)
    sess.events = []
    await sess.start()
    frame = 1600
    t_start = time.perf_counter()
    n = 0
    with sf.SoundFile(str(wav_path)) as f:
        while True:
            if cancel is not None and cancel.cancelled:
                break
            block = f.read(frame, dtype="int16")
            if len(block) == 0:
                break
            await sess.ingest(block.astype("<i2").tobytes())
            n += len(block)
            # keep to the original timeline (no drift accumulation)
            due = t_start + (n / 16000) / speed
            delay = due - time.perf_counter()
            if delay > 0:
                await asyncio.sleep(delay)
            if on_progress and n % (16000 * 5) < frame:
                on_progress(n / 16000, info.frames / 16000)
    summary = await sess.stop()
    return {"summary": summary, "events": sess.events, "speed": speed,
            "wall_s": round(time.perf_counter() - t_start, 3), "audio_s": round(n / 16000, 3)}


def recording_audio_path(recording_id: str) -> Path:
    d = store.entity_dir("recordings", recording_id)
    p = d / "original.wav"
    if not p.exists():
        raise AppError("Recording audio not finalized yet", code="not_ready", status_code=409)
    return p
