# Test Report

## V3 (2026-12-09) — all runs executed on this machine, no cloud calls

| Suite | Result | Notes |
|---|---|---|
| Backend pytest (`backend/tests`) | **65 passed, 2 skipped** (67 s) | 31 V2 tests + 29 V3 unit + 5 V3 integration. Skipped: `test_gemini_real`, `test_aws_transcribe_batch_real` (no credentials; never marked PASS with mocks) |
| Frontend vitest | **43 / 43** | 37 V2 + 6 V3 (natural paragraphs, 9-item navigation, V3 i18n keys); i18n parity, docs anchors/links, contextual help links |
| `vue-tsc --noEmit` | clean | |
| `vite build` (production) | success | DocsShell chunk 2.2 MB (Mermaid/KaTeX, as in V2) |
| Playwright E2E | **22 / 22** (3.1 min) | 9 V2 app + 8 V2 i18n/docs (updated for V3 navigation) + 5 new V3 |
| Visual review (`scripts/visual-review.mjs`) | 51 screenshots, VI/EN desktop + VI mobile | Fixed: mobile overflow on Test Datasets, words glued together in live transcript and error-analysis diff, dataset list line height, observation order (quality before speed). Remaining "raw key" hits are false positives (`datasets.py`, `docs.nvidia.com` in documentation text) |

### V3 tests by requirement

| Requirement | Test |
|---|---|
| Energy/Silero VAD, min-silence, padding, live tail pause | `test_v3_unit.py::test_energy_vad_*`, `test_silero_regions_on_real_vivos_audio`, `test_live_tail_pause_detection` |
| Segmentation (pause-driven, forced cuts, hybrid overlap, fixed/legacy alias, contiguity) | `test_silence_strategy_*`, `test_hybrid_*`, `test_fixed_and_legacy_vad_alias_are_reproducible`, `test_duration_only_plans_*` |
| Preprocessing off by default, input untouched, RMS/DC/high-pass, clipping analysis | `test_preprocessing_*`, `test_rms_normalization_*`, `test_signal_analysis_*` |
| Merging: overlap duplicates vs genuine repetition | `test_concat_keeps_overlap_duplicates_while_alignment_removes_them`, `test_genuine_repetition_without_overlap_is_kept` |
| Boundary repair only at forced cuts; raw preserved; paragraphs not per chunk | `test_boundary_repair_*`, `test_paragraphs_never_break_on_chunk_boundaries`, `test_process_keeps_raw_and_formatted_separately` |
| WER/CER with diacritics, error alignment, repeats, aligned punctuation F1 | `test_wer_counts_*`, `test_error_analysis_*`, `test_repeats_*`, `test_punctuation_aligned_*` |
| Datasets, append-only references, AI draft never scored | `test_dataset_items_and_append_only_reference_versions`, `test_corpus_items_expose_an_implicit_first_version`, `test_dataset_api_from_upload_with_reference_versions` |
| Benchmark configuration keys/presets, legacy BLOCKED | `test_target_keys_*`, `test_presets_change_one_variable`, `test_legacy_status_*` |
| Live benchmark: one source → many targets, eligibility (cloud without consent, same model on CPU+GPU), no audio lost, per-target files, from-live, post-hoc reference, analysis, rerun needs consent again | `test_v3_integration.py::test_live_benchmark_one_source_many_targets_with_isolation` (real Parakeet, real WebSocket) |
| Cloud-only live session refused without consent | `test_live_cloud_target_alone_requires_consent` |
| Replay at real-time pace through the live pipeline | `test_replay_benchmark_runs_the_live_pipeline_in_real_time` |
| File benchmark pipeline targets, punctuated reference, reproducibility block, report | `test_file_benchmark_pipeline_targets_and_reproducibility` |
| E2E: live benchmark on the Benchmark screen (fake mic = real speech), parallel columns, language switch while recording, reference, saved result + error analysis | `e2e/v3.spec.ts` test 1 |
| E2E: natural paragraphs, navigation during recording, save recording to dataset | `e2e/v3.spec.ts` test 2 |
| E2E: dataset creation, versioned reference, verification | `e2e/v3.spec.ts` test 3 |
| E2E: replay + rerun keeps original, cancellation | `e2e/v3.spec.ts` test 4 |
| E2E: cloud consent / missing credentials / legacy blocked | `e2e/v3.spec.ts` test 5, `e2e/app.spec.ts` |

### Updated (not deleted) V2 tests
- OpenAPI test: summary/diarization/TTS routes are now asserted **absent** (deferred by default).
- Navigation test: 9 V3 items; `/models` asserted to redirect to Settings › AI models.
- Live E2E: transcript selector `.para`; records 20 s instead of 8 s because the overlap check compares with the whole
  32 s fake-mic clip (speech during *Pause* is not recorded by design). Measured before the change: 0.34 < 0.4.
- Language test uses `/datasets`; benchmark-result test checks quality columns first and speed in Technical details.

### Defects found by tests and fixed
| Defect | Fix |
|---|---|
| `from-live` crashed on runs without wall time (`None` in statistics) | filter `None` |
| 0.15 s pause split speech at 30 ms frame resolution | one-frame tolerance in VAD merging |
| Live/analysis text glued together ("nơi.Khách") | explicit spaces in templates |
| Dataset detail vanished after saving a reference version | refresh list without clearing the open item |
| Creating a dataset then reloading lost the selection | selection written to the URL |
| NeMo extracted the 2.4 GB checkpoint into `C:\...\Temp`; killed runs left 5 × 2.27 GB → disk full | backend temp dir moved to `backend/.tmp` (D:), orphan copies removed |

### Environment notes / limitations
- Under heavy memory pressure (two backends + Vite + tests; commit charge 5 GB free) the Parakeet load in pytest crashed
  natively (access violation in torch allocation) twice; after freeing model memory the full suite passed. Not a code defect,
  but a real operational risk on a 28 GB machine running several model processes.
- E2E ran against a second V3 backend on port 8010 and Vite on 5174: the process on port 8000 is an older V2 backend that
  the agent was not permitted to stop.
- Microphone: only Chromium's fake capture device fed with real VIVOS speech. **A real microphone was not tested by the agent.**
- Cloud (Gemini, Amazon Transcribe): NOT VERIFIED (no credentials).

---

# V2 report (kept)

# Test Report — V2

Date: 2026-12-09 · Machine: Windows 11, Ryzen 7 5800H, RTX 3050 Ti Laptop 4 GB · Node 22.13 · Python 3.11.17 (backend venv).
All results below come from real runs on this machine against the real backend and the real Parakeet model (no mocks for AI inference).
Cloud providers (Gemini, AWS) were **not** called — no credentials.

## 1. Summary

| Suite | Baseline (before V2) | V2 result | Command |
|---|---|---|---|
| Backend pytest | 30 passed, 2 skipped | **31 passed, 2 skipped** (+1: GPU OOM error code) | `cd backend; .venv/Scripts/python.exe -m pytest -q` |
| Frontend unit (Vitest) | 10 passed | **37 passed** (7 files) | `cd frontend; npx vitest run` |
| Type check | clean | **clean** | `cd frontend; npx vue-tsc --noEmit` |
| Production build | OK | **OK** (Mermaid lazy-loaded) | `cd frontend; npm run build` |
| E2E (Playwright, Chromium, fake mic, real model) | 9/9 | **17/17** (9 updated + 8 new) | `cd frontend; npx playwright test` |
| Browser visual review | — | 16 screens × (vi desktop, en desktop, vi mobile): no overflow, no raw keys, no console errors | `node scripts/visual-review.mjs <outDir>` |

The 2 skipped backend tests are the paid cloud tests (run only with `LAB_ALLOW_CLOUD_TESTS=1` and credentials).

## 2. Regression (existing features)

| Feature | Evidence | Status |
|---|---|---|
| Parakeet CPU inference | E2E *MP3 upload → Parakeet CPU transcription with WER* (word overlap > 0.8 with reference) | VERIFIED |
| Parakeet GPU inference | E2E *benchmark CPU vs GPU* (second target on CUDA) | VERIFIED |
| Live recording (start/pause/resume/stop, playback WAV) | E2E *live transcription…*, *stop before one full chunk…* | VERIFIED |
| MP3 upload + metadata | E2E (44.1 kHz shown) | VERIFIED |
| Invalid upload rejected with a clear message | E2E (localized “could not be read / not supported”) | VERIFIED |
| Benchmark + results + MD/CSV report | E2E | VERIFIED |
| Cancellation (partial results kept) | E2E | VERIFIED |
| Model load / unload | E2E | VERIFIED |
| Benchmark history | E2E | VERIFIED |
| Missing credentials handling (412 `provider_not_configured`, UI shows *not configured*) | E2E | VERIFIED |
| Gemini / Transcribe / Bedrock / Polly real calls | — | NOT VERIFIED (BLOCKED: no credentials) |

## 3. Internationalization tests

| Test | Where | Status |
|---|---|---|
| vi/en catalogues have identical keys, no empty message, same `{placeholders}` | `tests/unit/i18n.spec.ts` | PASS |
| Every static `t('…')` key in `src/` exists; dynamic key prefixes exist; enumerated status/error/nav keys complete | `tests/unit/i18n.spec.ts` | PASS |
| Default Vietnamese, instant switch, no navigation/reload, route kept, persisted after reload | E2E v2 #10 | PASS |
| No raw keys on 13 routes in vi and en | E2E v2 #11 + visual review | PASS |
| Switching language **during recording** (+ opening the guide): still recording, WebSocket open, transcript produced | E2E v2 #12 | PASS |
| Switching language **while viewing a benchmark result** keeps the result and URL | E2E v2 #13 | PASS |
| Locale formatting (5,76% / 4,7 GB / 2 phút 03 giây / nhanh gấp 6,7 lần thời gian thực / USD) | `tests/unit/utils.spec.ts` | PASS |
| Backend error localization (code → title/action, raw message only in technical details, unknown-code fallback) | `utils.spec.ts`, `components.spec.ts` (ErrorNotice in vi and en) | PASS |
| Switching language during an active benchmark job | covered by design (BenchmarkView kept alive, reactive i18n); not a separate automated test | COMPLETED, NOT VERIFIED by a dedicated test |

## 4. UX tests

| Test | Where | Status |
|---|---|---|
| Human-readable metrics on result pages (speed vs real time, duration, cost wording) | E2E #4, v2 #13 | PASS |
| WER/CER unavailable → “Chưa có văn bản chuẩn để đánh giá độ chính xác.” | E2E v2 #14 | PASS |
| Cloud credentials missing → setup-guide link | `components.spec.ts` (ProviderSelect) | PASS |
| Basic view / Technical details / Advanced settings collapsibles | E2E #5 opens *Technical details* to read WebSocket state | PASS |
| Recording state preserved across navigation (header pill back to Live) | E2E v2 #12 | PASS |
| Contextual help navigation (page header → guide) | E2E v2 #15 | PASS |
| Every contextual-help link in the UI points to an existing article **section** | `content.spec.ts` | PASS |
| Copy transcript / export | Export verified by E2E #7 (report download); copy buttons exercised manually in the browser review | PARTIAL (copy not automated) |

## 5. User Guide & Knowledge Center tests

| Test | Where | Status |
|---|---|---|
| 12 knowledge chapters + 12 guide articles, each with vi and en bodies | `content.spec.ts` | PASS |
| Every article renders at Basic and Technical level in both languages; every `[ref:]` has a source; calculators known; internal links and `#anchors` resolve | `content.spec.ts` | PASS |
| vi and en share identical section anchors | `content.spec.ts` | PASS |
| No placeholder text (TODO / lorem / coming soon) in knowledge chapters; ≥ 3 sources each | `content.spec.ts` | PASS |
| Renderer safety: raw HTML/script escaped, `javascript:`/`http:`/relative links dropped, https links get `noopener`; tables wrapped; code highlighted; KaTeX; Mermaid placeholders; level filtering | `markdown.spec.ts` | PASS |
| Search Vietnamese with and without diacritics, English | `content.spec.ts`, E2E v2 #16 | PASS |
| Guide: index, search, article, prev/next, internal links | E2E v2 #15 | PASS |
| Knowledge: diagram rendering, Basic → Technical switch, references open in new tab, anchor navigation, language switch keeps anchor | E2E v2 #16 | PASS |
| Calculator accuracy and validation (model memory, PCM size, RTF, WER/CER incl. WER > 100 % and tone marks, concurrency, cost) | `calculators.spec.ts`, E2E v2 #17 | PASS |
| Responsive layout (390 px: drawer, collapsible TOC, no horizontal overflow) | `scripts/check-overflow.mjs`, screenshots | PASS |

## 6. Content quality review

Checked for all 12 chapters (automated checks above + reading during integration):
correct model/framework/runtime/service distinctions (Parakeet = model, NeMo = framework, PyTorch = runtime library,
Gemini/Transcribe = services); ASR vs TTS kept apart (Polly never in the ASR benchmark); native streaming vs chunk-based
inference distinguished; project numbers match `BENCHMARK_REPORT.md` with run ids and caveats (PhoWhisper 0.64 % not used for
ranking; fp16 autocast slower and less accurate; VIVOS is clean read speech; Gemini/AWS untested). Unverifiable claims are in
*Giả định / chưa kiểm chứng* blocks; sources carry verification dates (see `AI_KNOWLEDGE_RESEARCH.md`).

## 7. Issues found by testing and fixed

| Found by | Issue | Fix |
|---|---|---|
| content.spec | 11 contextual-help anchors in the UI did not exist in the content | Re-pointed to real section ids; test keeps them in sync |
| Browser review | Breadcrumb stacked vertically; squeezed TTS nav icon; words glued in transcript diff; tie in “lowest WER” reported as one winner; Mermaid labels removed by double sanitization; 9–18 px mobile overflow; 412 request on TTS | See `UX_IMPROVEMENT_REPORT.md` §5 |
| Guide author review | Re-running a benchmark with cloud targets re-used the old confirmation | Re-run now asks for confirmation again |

## 8. Not verified / blocked

- **BLOCKED** — any real Gemini / AWS call (credentials). Setup guides and the least-privilege IAM policy are checked against
  official docs only.
- **NOT VERIFIED** — Safari/Firefox rendering, real screen readers, Docker/WSL2 (unchanged from V1).
