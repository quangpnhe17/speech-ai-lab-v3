# STT Quality Research — Vietnamese conversational speech

Date: 2026-12-09. Official sources were read on this date; the full fact sheet with every URL is
[`research/OFFICIAL_SOURCES_2026-12-09.md`](research/OFFICIAL_SOURCES_2026-12-09.md). Statements marked
**hypothesis** are not proven; measured results are in [`BENCHMARK_REPORT.md`](BENCHMARK_REPORT.md).

## 1. Problem statement

Tri Duc Phase 1 recorded discussions in ~10 s audio chunks, sent each chunk to Google Gemini with the previous transcript
as context and concatenated the outputs. Teachers found the text incomplete and hard to read. The goal of this phase is
only the foundation: **accurate, complete Vietnamese text with natural punctuation and paragraphs, following the flow of
speech**. Summaries, speaker identification and other AI features are deferred.

## 2. Current pipelines (verified in code)

| Pipeline | Segmentation | Engine | Merge | Display |
|---|---|---|---|---|
| Tri Duc Phase 1 (business description only, source NOT available) | ~10 s fixed chunks | Gemini + previous-transcript prompt | concatenation | per chunk |
| Lab V2 live | 10 s target, cut at quietest 30 ms frame in the last 2 s | Parakeet (or others) | `" ".join` | one row per chunk |
| Lab V2 file | `full` / `fixed` / `overlap` / `vad` (= lowest-energy cut near target, 3 s window, **not a VAD**) | any | word-timestamp + text alignment | — |
| Lab V3 live (default) | **speech-driven endpointing** (pause ≥ 0.6 s, max 20 s) | any | ordered finals, optional boundary repair | running text, paragraph only at sentence end + pause ≥ 1.5 s |
| Lab V3 file | fixed / adaptive / overlap / silence / silero_vad / hybrid / full | any | concat / timestamp / overlap_align | raw + formatted stored separately |

## 3. Root-cause hypotheses (Phase 1 quality)

| # | Hypothesis | Status after V3 experiments |
|---|---|---|
| H1 | Fixed 10 s cuts split words/sentences → deletions at boundaries | **Supported** on read speech: fixed 10 s has 188 deletions vs 77 with pause-driven cuts (VIVOS-long) |
| H2 | Each chunk is punctuated independently → spurious full stops mid-sentence | **Supported indirectly**: sentence-boundary F1 0.42 (fixed 10 s) vs 0.58 (pause-driven) on VIVOS-50 joined |
| H3 | Concatenating overlapping outputs duplicates text | **Supported**: concat on 10/2 s overlap → 1070 insertions, WER 30.6% |
| H4 | Simple post-hoc punctuation repair at forced cuts fixes readability | **Not supported**: F1 0.418 → 0.394 (only 1 join qualified) |
| H5 | Loudness normalization / high-pass improve recognition | **Not supported on clean read speech** (identical WER). Untested on noisy classroom audio |
| H6 | An LLM engine (Gemini) may paraphrase / summarize instead of transcribing verbatim | **Not tested** (no API key). The lab stores Gemini output as "raw provider output", not as verbatim |
| H7 | Previous-transcript context in the prompt can cause repetition | **Not tested** (Phase 1 prompt not available) |
| H9 | Speech-driven live endpointing gives better live transcripts than time-driven chunks | **Supported** (replay, read speech): WER 9.28% → 6.24%, sentence F1 0.42 → 0.76 |
| H8 | Browser capture problems (sample rate, AGC) degrade audio | **Partly checked**: capture resamples 48 kHz → 16 kHz with a windowed-sinc filter (unit-tested); AGC is ON in the lab's capture — its effect is not measured |

## 4. Audio preprocessing

- Decoding: FFmpeg → 16 kHz mono PCM16 WAV (soxr when available). The original file is never modified.
- Browser: AudioWorklet downmix + band-limited resampler to 16 kHz, 100 ms frames, sequence numbers and ACK/resend.
- New in V3: optional DC removal, high-pass (2nd-order Butterworth via SciPy), peak or RMS normalization — all **off by
  default**, applied only to the in-memory copy sent to the engine; signal analysis (peak/RMS dBFS, clipping ratio, noise
  floor, speech-level estimate). No noise reduction is offered (no evidence it helps).

## 5. Segmentation and VAD

- Silero VAD 6.3 (MIT license per LICENSE file; a CC BY-NC badge on the pages conflicts — noted), 16 kHz windows of 512
  samples; defaults threshold 0.5, min speech 250 ms, min silence 100 ms, pad 30 ms. The lab uses min silence 300 ms and
  pad 100 ms. Installed into the venv with `--no-deps` (requires only torch, which was already present).
- VAD decides "voice / no voice"; it understands neither sentences nor speakers. The lab uses it only to choose cut points;
  audio is never deleted because of VAD.
- Pause-driven packing: cut at the **longest** pause inside [min, max] segment length; forced cut (quietest point) only when
  no pause exists; `hybrid` adds overlap only around forced cuts.

## 6. Streaming

| Engine | Native streaming? | In the lab |
|---|---|---|
| Parakeet CTC 0.6B vi | Not described in the model card. NeMo offers buffered pipelines for offline models and cache-aware streaming for models trained for it | Buffered / chunk-based (endpointing) + re-decoded partials |
| Gemini API | Live API accepts 16 kHz PCM with `input_audio_transcription`, Vietnamese listed, 15 min audio-only sessions | **Not implemented** (no key to verify); Gemini runs chunk-based |
| Amazon Transcribe | Streaming supports vi-VN; partial-result stabilization; PCM 16–48 kHz | Implemented (V2), **not verified** (no credentials) |
| Whisper family | No native streaming; 30 s windows | Chunk-based |

A WebSocket transport is never called "streaming ASR" in the lab.

## 7. Transcript merging, punctuation, segmentation

- Raw chunk outputs, merged raw text and formatted text are stored separately (`transcript_raw.txt`,
  `transcript_formatted.txt`, `pipeline.json`); WER is computed on the merged text.
- Merge strategies are a benchmark variable (concat / timestamp / overlap_align).
- Live: finals are joined into running text; a paragraph starts only at a sentence end followed by a pause ≥ 1.5 s.
  A pause is not claimed to be a topic or speaker change.
- Punctuation restoration models exist for Vietnamese (e.g. `dragonSwing/vibert-capu`, CC-BY-SA per card) but were **not
  evaluated**: Parakeet already outputs punctuation and capitalization on our data (observed), which the model card does
  not explicitly state.
- LLM formatting is not used (no key, and it risks paraphrasing).

## 8. Quality evaluation

- WER/CER via JiWER 3.1 (installed; 4.0 is current upstream). NFC, diacritics always kept, 1 token = 1 syllable.
  Strict mode keeps case and punctuation; normalized mode lowercases and drops punctuation. WER can exceed 100%; it is never
  converted to "accuracy".
- New: aligned punctuation / sentence-boundary P/R/F1, repeated n-gram detection (not counted when in the reference),
  insertion runs ≥ 3 words flagged for manual review (hallucination *candidates*), deletions at the first/last 10%.
- Evaluation version `v3.0`, audio SHA-256 and reference version/status stored with every run.

## 9. Data leakage

- Parakeet vi: VIVOS is listed as a **blind** test set (reported WER 5.96%); the lab measures 5.76% on VIVOS-50.
- PhoWhisper: trained on 843.79 h including **VIVOS train (13.94 h)**; VIVOS test appears held out, but scores are
  in-domain. The earlier 0.64% WER is ~10× below the paper's 6.33% → treated as suspicious; never used for ranking.

## 10. Provider capability matrix

See [`PROVIDER_CAPABILITY_MATRIX.md`](PROVIDER_CAPABILITY_MATRIX.md).

## 11. Known limitations

- All quality numbers are on read, single-speaker, clean Vietnamese (VIVOS). No conversational dataset with a verified
  reference exists in the lab yet; the telephone conversation has no reference.
- The long-form test files are synthetic (regular 0.4 s silences), which favours pause-driven segmentation.
- Gemini, Amazon Transcribe and the Tri Duc legacy pipeline could not be measured (credentials / source missing).
- Real microphones were not tested by the agent — only Chromium's fake capture device fed with real speech.
