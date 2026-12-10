# Live Benchmark Design (V3)

```
Microphone ─(one getUserMedia + AudioWorklet, useRecorder.ts)─ WebSocket frames (seq/ACK/resend)
  → RecordingSession: persist audio.pcm, noise floor, speech flags        (single capture, never blocks on AI)
  → LiveTarget × N: own segmenter, own queue, own worker, own partial loop, own errors
  → shared bounded pools: local (MAX_INFERENCE_WORKERS=1) / cloud (4)
  → events tagged with target id → side-by-side columns (LiveBenchmarkPanel.vue)
```

* Live Transcription and Live Benchmark use the same `useRecorder` capture and the same `RecordingSession` (1 vs N targets).
* Eligibility at start (never fatal for other targets): provider configured; cloud only with `confirm_cloud` (server-side
  check) and `ALLOW_CLOUD`; one model instance cannot be on CPU and GPU at once; only one local model on a 4 GB GPU when
  `LOCAL_GPU_EXCLUSIVE`. Ineligible/failed targets are shown with the reason.
* Resource policy: local inference is serialized on one worker (no GPU thrashing); a slow target grows its own backlog;
  partials run only when no target has pending finals. Status "fell behind" when p90 finalization lag ≥ 5 s.
* Stop: input closes, every target flushes its last segment and drains its queue, files are written per target
  (`targets/{id}/finals.json`, `transcript_raw.txt`, `transcript_formatted.txt`, `summary.json`), then `stopped`.
* After stop: reference transcript (optional), **Save as benchmark result** (`POST /api/benchmarks/from-live`, no
  re-inference, execution `live`, contention warning), save to a dataset. Rerun of a live run = replay of the saved audio.
* Replay (`run_replay`): same session code fed from a WAV at `speed`× real time, one target at a time, event timeline stored.
* Not built (by design): multiple microphones, distributed workers, Redis/Kafka.
