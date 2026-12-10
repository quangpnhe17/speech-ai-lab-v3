# Provider Capability Matrix (verified 2026-12-09)

Legend: **Doc** = supported according to official documentation · **Impl** = implemented in the lab ·
**Run** = runtime verified in the lab on this machine · **NV** = not verified · **BLOCKED** = cannot run here ·
**No** = unsupported / not offered. Sources: [`research/OFFICIAL_SOURCES_2026-12-09.md`](research/OFFICIAL_SOURCES_2026-12-09.md).

| | Parakeet CTC 0.6B vi | Gemini (gemini-3.5-flash-lite) | Amazon Transcribe batch | Amazon Transcribe streaming | PhoWhisper-small | faster-whisper | Tri Duc Legacy |
|---|---|---|---|---|---|---|---|
| Location | Local (NeMo 2.6.2, torch 2.8 cu126) | Cloud | Cloud | Cloud | Local (Transformers) | Local (CTranslate2) | Cloud (Gemini) |
| Vietnamese | Doc + Run | Doc (audio understanding); Run: BLOCKED | Doc (vi-VN) | Doc (vi-VN) | Doc + Run | Doc (multilingual) | — |
| Batch / file | Impl + Run | Impl, NV | Impl, NV | — | Impl + Run | Impl, NV (not installed) | BLOCKED |
| Native streaming | No (not in model card) | Doc: Live API with input transcription (vi listed); **not implemented** | No | Doc + Impl, NV | No | No | No (chunked per business description) |
| Buffered / chunk-based live | Impl + Run (endpoint / adaptive / fixed) | Impl, NV | — | — | Impl + Run | Impl, NV | — |
| Partial results | Lab re-decoding (local only), Run | No in lab (cost) | — | Doc (stabilization), NV | Lab re-decoding | Lab re-decoding | — |
| Timestamps | Doc + Run (word/segment) | Chunk-level only (LLM estimates optional, flagged) | Doc (word), NV | Doc, NV | Segment | Doc (word), NV | — |
| Punctuation | Observed in output (model card: training text punctuated by Qwen3; output NV in docs) | Generative output | Doc, NV for vi | Doc, NV for vi | Yes (observed) | Yes | — |
| Context handling | Within one decode only | Prompt (previous transcript possible, not used) | — | — | 30 s window | 30 s window | Previous transcript in prompt (business description) |
| CPU / GPU | Both, Run (GPU 4 GB OK with one model resident) | — | — | — | Both, Run | NV | — |
| Model / credential readiness | Model downloaded (2.44 GB) | **No API key** | **No credentials / bucket** | **No credentials** | Downloaded | Not installed | **Source missing** |
| Lifecycle | NVIDIA Open Model License | gemini-3.5-flash-lite released 2026-07-21, no shutdown announced; gemini-2.5-flash shut down 2026-12-01; 2.0-flash 2026-06-01 | Managed | Managed | BSD-3-Clause | MIT | — |
| Known weaknesses | Full attention: memory grows with length (lab splits ~30 s); fp16 autocast raised WER (V2 B1) | May paraphrase / omit / hallucinate; output not guaranteed verbatim | Number transcription batch only for vi | — | Trained on VIVOS train → in-domain on VIVOS | Hallucination on silence (Whisper family) | Unknown |

Amazon Polly / TTS is out of scope and not part of the ASR comparison.
