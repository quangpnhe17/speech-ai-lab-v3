# Implementation Plan V3 — Quality-first Vietnamese STT Lab

Date: 2026-12-09. Supersedes the feature direction of `IMPLEMENTATION_PLAN.md` (V1/V2). Kept: stack (FastAPI
modular monolith + Vue 3/TS/Element Plus/Pinia/Vue I18n/Lucide), filesystem storage, job manager, provider registry.

## Phase 0 — Audit findings (verified by reading code and re-running tests, not from old reports)

| Area | Finding | Action |
|---|---|---|
| Baseline tests | Backend 31 passed / 2 skipped (41 s, real Parakeet). Frontend vitest 37/37, `vue-tsc` clean. | Re-verified; regression target. |
| Backup | No Git. Snapshot of source + data (627 files, 117.7 MB, no venv/node_modules/model weights) at `D:\FPT_HocTap\ai-benchmark-backups\v2-snapshot-2026-12-09`. | Done before any change. |
| Live segmentation | `recording/session.py`: accumulate `live_chunk_seconds` (10 s), cut at the quietest 30 ms frame (5-frame smoothing) of the last `min(2 s, pending/2)`. Time-driven. | Keep as strategy **adaptive**; add speech-driven **endpoint** strategy. |
| Live display | `TranscriptView.vue` renders one row per inference chunk with a timestamp → a line break after every chunk. | New natural-paragraph view; per-chunk view only in technical details. |
| File strategy `vad` | `chunking.plan_vad` is a lowest-energy cut near a target length (3 s search window). Not a VAD. | Renamed **adaptive**; `vad` stays an alias so old runs remain reproducible. |
| Real VAD | `silero-vad` not installed. | Installed 6.3 into the venv with `--no-deps` (uses existing torch 2.8, nothing upgraded). |
| Merging | Word-timestamp overlap splice (good), text-prefix dedupe fallback. Live: plain `" ".join`. No raw/formatted separation. | Merge strategies as a pipeline stage; raw preserved, formatted derived. |
| Punctuation at chunk joins | Parakeet punctuates each decode independently → a sentence cut by a chunk gets a spurious `.` + capital letter. | Optional boundary repair, only at forced (non-pause) cuts; measured. |
| Benchmark | Targets = provider/device/precision/chunking. No preprocessing/merge/post-process variables, no Live or Replay mode, no audio hash / reference version. | Pipeline targets, 3 input modes, reproducibility record. |
| Datasets | Read-only manifests (vivos-test 50, vivos-long 30 min, conversation-2spk without reference). No UI, no reference versioning. | Test Datasets screen + reference versions + verification state. |
| Cloud consent | Enforced for file/benchmark jobs; live WebSocket relied on the client dialog only. | Server-side check for live too. |
| Credentials | No `GEMINI_API_KEY`, no AWS credentials on this machine. | Gemini/AWS = BLOCKED (not mocked). |
| Trí Đức source | `D:\triduc` exists (Sep 2025 snapshot) but contains only a microservice skeleton (api-gateway, sample-service, Login/Users pages). No STT code (no GeminiService, SpeechToTextDialog, WebSocket handler, AudioConstants). | Legacy Baseline = **BLOCKED**; adapter + provenance recorded. Nothing copied, nothing modified. |
| Deferred modules | Summary, Diarization, TTS routes in main navigation; models lazily loaded (no startup cost). | Hidden behind a feature flag; code kept. |

## Phases (execution order)

1. Quality evaluation foundation — aligned error analysis, sentence-boundary/punctuation P/R/F1 on aligned tokens, duplicate/insertion-run detection, evaluation version, audio hash, reference version.
2. Test datasets — create datasets, add items from uploads/recordings, metadata, reference versions (never overwritten), verification state, AI output only as draft.
3. Audio processing — segmentation strategies fixed / adaptive / silence / silero_vad / overlap / hybrid / full; preprocessing toggles (DC, high-pass, peak/RMS normalization) applied to an in-memory copy only; audio quality analysis (clipping, levels, noise floor).
4. Transcript processing — merge strategies (concat / timestamp / overlap_align), boundary repair, paragraph formatting; raw + formatted stored separately.
5. Benchmark refactor — pipeline targets, presets, file mode, replay mode, post-hoc reference evaluation, error analysis API, report with configuration and limitations.
6. Live benchmark — one microphone stream, N independent targets in one session, per-target queues/workers on the shared bounded pools, eligibility checks (one model instance per device, one local model on a 4 GB GPU), server-side cloud consent, finalization of every target before "completed".
7. Live transcription — speech-driven endpoint segmentation by default, natural paragraphs, partial vs final styling, save to dataset, open in benchmark.
8. Legacy baseline — BLOCKED (see `TRIDUC_LEGACY_BASELINE.md`).
9. UI/UX & knowledge — 9-item navigation, Settings + Models, Test Datasets screen, guide/knowledge updates, i18n.
10. Validation — unit/integration/E2E, real Parakeet experiments, browser visual review, reports.
