# Feature Scope V3

| Feature | V3 status | How |
|---|---|---|
| Overview, Live Transcription, File Transcription | Kept, improved | Speech-driven live default, natural paragraphs, save to dataset |
| Quality Benchmark (live / file / replay) | Core, rebuilt | Pipeline targets, presets, error analysis, post-hoc reference |
| Test Datasets + reference versions | New | `/datasets` |
| Benchmark History | Kept | Live runs, rerun = replay |
| Settings + Model Management | Merged | Settings › AI models; `/models` redirects |
| AI Knowledge Center (12 chapters) | Kept + chapter 13 | Segmentation & transcript quality |
| User Guide | Kept + datasets chapter + benchmark modes | |
| Vietnamese/English i18n | Kept | +V3 catalogues, parity tests |
| Summarization, Speaker Diarization | **Deferred** | Code kept; routes/APIs off unless `ENABLE_DEFERRED_FEATURES=true` / `VITE_ENABLE_DEFERRED=1`; Sortformer not listed |
| Amazon Bedrock | **Deferred** | Same flag |
| Text to Speech / Amazon Polly | **Out of active scope** | Code kept, hidden, not in any ASR comparison |
| Tri Duc Legacy Baseline | **BLOCKED** | Source missing (see TRIDUC_LEGACY_BASELINE.md) |

No data was deleted: benchmark history, recordings, uploads, datasets and models are untouched. Backup:
`D:\FPT_HocTap\ai-benchmark-backups\v2-snapshot-2026-12-09`.
