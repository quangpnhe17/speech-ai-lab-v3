# UX Improvement Report

## V3 (2026-12-09)

| Area | Before (V2) | V3 |
|---|---|---|
| Navigation | 12 items incl. Diarization, Summary, TTS, Models | 9 items in 4 groups (Workspace · Research & evaluation · Learning & help · System); Models inside Settings; deferred tools hidden |
| Live transcript | One timestamped row per 10 s chunk | Running text; paragraph only after a sentence end + ≥ 1.5 s pause; interim text in light italics; chunk view opt-in |
| Live segmentation | Fixed ~10 s (user had to understand "chunk seconds") | Speech-driven by default; time-based modes in Advanced settings with plain-language help |
| Benchmark | Provider/device table, file input only | Three input modes, pipeline targets with a one-line summary, presets that change one factor, legacy BLOCKED notice, live columns with per-target status |
| Results | Speed and cost in the overview | Quality first: WER, CER, S/D/I, completeness, sentence/comma F1, repeats; error analysis with highlighted words; post-hoc reference; speed/cost in Technical details |
| Data | None in UI | Test Datasets: metadata, versioned references, verification, categories still to collect, privacy notes |
| Overview | Hardware-oriented | Purpose, engine readiness, measured quality from real runs, recent runs, datasets, legacy status |

Visual review: 51 screenshots (`data/visual-review-v3/`, VI/EN desktop + VI mobile). Fixed during review: mobile overflow on
Test Datasets, glued words, dataset list spacing, observation order. Known: DocsShell bundle size (unchanged from V2).

---

# UX Improvement Report — V2

Date: 2026-12-09. Scope: the 10 existing screens, plus the two new modules (User Guide, AI Knowledge Center).
Method: source audit → redesign → browser review with Playwright screenshots (Chromium; 1440×900 desktop in vi and en,
390×844 mobile) → fixes → re-capture. Screenshot helper: `frontend/scripts/visual-review.mjs` (also checks horizontal
overflow and leftover translation keys on every screen).

## 1. Audit findings (before)

| Area | Finding |
|---|---|
| Language | Every UI string hardcoded in English; summary section names hardcoded in Vietnamese; dates via `toLocaleString()` without a locale. |
| Information design | Results shown as engineer metrics first (RTF 0.0683, S/D/I, RSS, p95, "warm"); no statement of local vs cloud or of API cost in plain words. |
| WER | "N/A" without explanation when no reference; "WER / CER" with no help. |
| Navigation | Flat list of 10 items; no grouping; no route for help or learning; breadcrumb = page name only. |
| State | Leaving the Live screen **stopped the recording** (component unmount); leaving Benchmark lost the progress view. |
| Errors | Raw backend message + code in toasts (e.g. `GEMINI_API_KEY not set (provider_not_configured)`); no guidance. |
| Statuses | Raw values (`queued`, `not_loaded`, `recording`). |
| Live screen | 8 technical fields (WebSocket, backlog, queue, mic sample rate…) on screen by default; no explanation of the chunk delay. |
| Benchmark | Run settings, targets with 7 technical columns, and cost analysis competed for attention; results table had 12 columns. |
| History | UUID as the first column; "Rerun" of a cloud run re-used the old cost confirmation silently. |
| Model Management | `not_loaded / loaded / configured` states, raw `capabilities` dump; local vs cloud not explained. |
| Accessibility | Clickable timestamps were `span`s; no skip link; icon-only buttons without labels; no `lang` attribute. |
| Mobile | Sidebar always visible (232 px), pages overflowed on phones. |

## 2. Global changes

- **Grouped navigation** (Workspace / AI tools / Learning & help / System) with breadcrumb *group › page*; collapsible icon
  rail (automatic on documentation pages); off-canvas drawer on screens < 900 px; skip link; `aria-current`.
- **Header**: VI/EN switcher, backend status, and pills for a running recording / benchmark / transcription that link back.
- **Progressive disclosure everywhere**: Basic view by default; *Cài đặt nâng cao / Advanced settings* and
  *Chi tiết kỹ thuật / Technical details* collapsible sections (state remembered). No technical value was removed.
- **Human-readable metrics** (`utils/format.ts`): "Thời lượng ghi âm: 30 phút", "Thời gian nhận diện: 2 phút 03 giây",
  "nhanh gấp 14,6 lần thời gian thực", "Tỷ lệ lỗi nhận diện từ: 5,76%", "Không có phí API (chưa tính điện, phần cứng và vận hành)",
  "Xử lý trực tiếp trên máy / qua dịch vụ AI bên ngoài". All computed from real data; no hardcoded example values.
- **Rules kept**: WER is never turned into accuracy; no WER/CER without a reference (sentence shown instead); RTF is not
  presented as live latency; cloud client CPU/RAM labelled as client-side only; zero API fee ≠ zero cost.
- **Errors in three parts** (`ErrorNotice`): what happened, what to do, technical details on demand, plus a link to the matching
  troubleshooting section. No stack traces. Browser microphone errors are mapped too.
- **Statuses** localized for jobs, recordings and models (user view: *Có thể sử dụng ngay, Cần tải mô hình, Đang tải mô hình,
  Đã nạp, Chưa cấu hình dịch vụ, Không khả dụng, Lỗi mô hình*).
- **Contextual help** (sparingly): guide button in every page header; `?` icons next to WER, RTF, device, precision and chunking;
  "Tìm hiểu công nghệ này" next to the selected model; "Xem hướng dẫn thiết lập" whenever a service is not configured.
- **Visual style**: neutral palette, 6–8 px radius, no gradients/glow/glass, Lucide icons only, no emoji, tabular numbers,
  one primary action per screen.

## 3. Screen by screen

| # | Screen | Main changes |
|---|---|---|
| 01 | Overview | Readiness panel (backend, FFmpeg, usable STT, GPU — each failing check links to the fix); five quick actions; "ready to use" vs "needs configuration" lists with setup links; recent recordings/benchmarks; hardware details moved into a collapsed section (polled only when open). |
| 02 | Live | Recorder card first: status dot + label, timer, waveform, large Start/Pause/Resume/Stop, a one-line hint per state (connecting, loading model, recording, paused, **processing the last audio**, completed, error) and "recognizing what was just said". Setup column: technology (local/cloud explained), microphone + permission state with fix instructions. Device, precision, chunk length, drafts moved to Advanced. After stop: player, recording length, "final text after X", copy / TXT / WAV, and next steps (summarize, diarize, compare, re-transcribe). WebSocket, queue, backlog, CPU/RAM/GPU, latency stats, event log under Technical details. Kept alive across navigation. |
| 03 | File | Numbered flow: 1 choose file → 2 choose technology → Start. Accuracy evaluation (reference) and Advanced (device, precision, chunking with explanations, batch) collapsed. Audio metadata in plain words (duration, size, format, "converted to 16 kHz mono, original kept"). Result: six metric tiles, transcript with copy / edit-a-copy (raw transcript never overwritten) / TXT / SRT / JSON, next steps; full metrics and WER/CER table under Technical details. |
| 04 | Benchmark | Sections: 1 input data, 2 reference transcript, 3 technologies (only technology + device by default; precision/chunking/batch columns behind a checkbox), Advanced (repeats, warm-ups, mode explained, cold start), progress, cost-estimate tab. Unconfigured technology blocks the run with a setup link. Kept alive across navigation. |
| 04b | Benchmark result | Overview table (technology, word error rate, transcription time, speed vs real time, API cost, local/cloud, status); **data-based observations** (fastest, lowest WER, cheapest API — ties named, single-run disclaimer, no ranking of untested technologies); error and speed charts in plain language; transcript comparison with wrong / missing / added words and counts; Technical details with the full 12-column table, latency/CPU charts, machine and configuration; cost projection collapsed; export menu (MD/CSV/JSON/TXT) and re-run in the header. |
| 05 | History | File/dataset name first (short id below), time, audio length, technologies in plain names, status; search; View / Run again / Export / Delete; compare ≥ 2 runs; empty state with a call to action. Re-running a run with cloud targets asks again. |
| 06 | Diarization | Notice that speaker count and turns are AI estimates and labels are anonymous; timeline; **talk-time per speaker**; turns with toggleable labels; export; summarize; DER and alignment details under Technical details. |
| 07 | Summarization | Steps (choose content, choose service), cloud-only notice, not-configured guidance; original and summary side by side; localized section headings; copy and Markdown export; tokens, model, prompt, latency, cost under Technical details. |
| 08 | Text to Speech | Text → language → voice → engine → Generate; Polly has no Vietnamese and is not part of the ASR benchmark (stated); not-configured empty state with setup link; only live DescribeVoices voices; no request is sent when Polly is not configured. |
| 09 | Model Management | Explanation of local models vs cloud services; separate tables; user-facing statuses; Download / Load / Reload / Unload / Check; one-model-on-GPU policy stated; "connection checks never run billed recognition"; links to the knowledge article and setup guide per model. |
| 10 | Settings | Groups: Language (with the UI-language ≠ data-language note), AI technologies, Recording, Benchmark, Cost, Storage ("nothing is deleted automatically"), Advanced (API base URL, concurrency, read-only backend config with secrets as set/unset). |
| 11 | User Guide | New, see §4. |
| 12 | AI Knowledge Center | New, see §4. |

## 4. Documentation platform (User Guide, Knowledge Center)

Reference patterns studied (information architecture, not branding): AWS docs, Microsoft Learn, Stripe docs, GitHub Docs and
Hugging Face docs — left category navigation with search, constrained article width, right-hand "on this page" with
active-section highlight, previous/next, clear callouts, copyable code, anchored headings.

- 3 columns on desktop (categories + search · article ≤ 780 px · sticky TOC); TOC becomes a collapsible block < 1280 px;
  categories become a drawer < 900 px. Global sidebar collapses to an icon rail on these pages.
- Accent-insensitive search (`nhan dien` = `nhận diện`), results with section and snippet.
- Knowledge Center: Basic / Technical switch (remembered), chapter numbers, reading time, last-verified date, callouts that
  separate vendor claims / project measurements / assumptions, Mermaid diagrams with click-to-enlarge, KaTeX formulas,
  highlighted code with copy, responsive tables, references with type and verification date, related articles,
  "try it in the app" links, continue-reading.
- Six calculators on `/knowledge/tools` and inside chapters.

## 5. Issues found in the browser review and fixed

| Issue (seen in screenshots) | Fix |
|---|---|
| Header breadcrumb stacked vertically | Sidebar `nav` CSS leaked into the breadcrumb `nav` → scoped to `.side-nav` |
| TTS icon squeezed to a dot by the long Vietnamese label | Icons `flex-shrink: 0`, sidebar 252 px, label ellipsis |
| Words in the transcript comparison ran together | Vue whitespace condensing removed the trailing space → explicit `' '` |
| "Lowest error rate" named only CPU although GPU had the same 5.76% | Ties are now named together (fastest / lowest WER / cheapest) |
| Mermaid diagram boxes without labels | A second DOMPurify pass removed `<foreignObject>` content → rely on Mermaid `strict` sanitization |
| 9–18 px horizontal overflow on phones (Live, benchmark result) | Collapsible subtitle `min-width: 0` (hidden < 600 px), header actions shrink |
| 412 console error on Text to Speech when Polly is not configured | Voices are requested only once Polly is configured |
| Contextual-help anchors guessed before content existed (11 broken) | Re-pointed to real section ids; a unit test now checks every help link and anchor |

After the fixes: no horizontal overflow on any checked page at 390 px, no raw keys on any screen (vi and en), no console
errors on page load.

## 6. Known limitations

- Only Chromium was used for the visual review; Safari/Firefox not captured.
- No test with a real screen reader yet.
- Wide left-to-right Mermaid diagrams use small text at article width; the click-to-enlarge dialog is the workaround.
