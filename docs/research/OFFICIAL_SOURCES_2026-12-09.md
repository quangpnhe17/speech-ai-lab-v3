# Research facts for the Vietnamese STT benchmark (all verified 2026-12-09 unless marked otherwise)

Method: these facts come from pages fetched with WebFetch. The fetch tool summarizes each page, so a few facts were reported by the summarizer rather than read as verbatim text. "NOT VERIFIED" means the official source was checked and did not state the fact.

## 1. NVIDIA Parakeet CTC 0.6B Vietnamese
Source: https://huggingface.co/nvidia/parakeet-ctc-0.6b-Vietnamese (verified 2026-12-09)

- **Architecture:** FastConformer-CTC with about 600M parameters, 8x depthwise-separable conv subsampling, and CTC loss. The card names the version "Parakeet-CTC-0.6B-unified ASR Vietnamese_1.1".
- **Training data:** about 2,000 h from 10 datasets:
  - Common Voice 20.0
  - VietMed-L (16 h)
  - LSVSC
  - FLEURS
  - InfoRe 2
  - FOSD (FPT)
  - VAIS
  - VLSP 2020
  - VSV-1100
  - MS-SNSD (a noise dataset)
- **VIVOS:** not in the training list. The card lists it only as a *blind* test set.
- **Reported WER:** scored with punctuation and capitalization ignored, per the figure caption.
  - Blind test sets (avg 9.30): Gigaspeech2 11.23, VLSP2021 Task2 8.99, ViMD 11.02, **VIVOS 5.96**.
  - In-domain test sets (avg 9.73): MCV-Vi-20 8.58, FOSD 9.67, LSVSC 5.15, FLEURS 6.86, VLSP2021 Task1 13.60, VietMed 14.52 (the card says this set was fixed for misalignment).
- **Punctuation and capitalization:** training transcripts got PnC from Qwen3 (FLEURS kept its original PnC). The card does not explicitly say that the output contains PnC, so output PnC is **NOT VERIFIED (implied only)**.
- **Timestamps:** yes. `timestamps=True` returns word, segment and character timestamps.
- **Input:** .wav, .mp3, .flac, .ogg and .m4a, mono. The card says no pre-processing is needed. The required sample rate is **not stated on the card (16 kHz NOT VERIFIED)**.
- **Max length:** depends on GPU memory, with no fixed limit. The card has no long-form notes.
- **Streaming:** not mentioned on the card, so it is not a streaming or cache-aware model as far as the card says.
- **License:** NVIDIA Open Model License, commercial and non-commercial use.

### NeMo chunked and buffered inference
Source: https://docs.nvidia.com/nemo/speech/latest/asr/inference.html (verified 2026-12-09). The search led here; the old nemo-framework user-guide path was not the live page.

- **Pipeline API:** `nemo.collections.asr.inference` provides "buffered CTC/RNNT/TDT pipelines (overlapping chunks with **any offline model**)" and "cache-aware CTC/RNNT pipelines (processes each frame once using cached activations)". So buffered inference applies to non-cache-aware models like Parakeet-CTC-vi. Cache-aware pipelines need models trained for cache-aware streaming.
- **Scripts:** `examples/asr/asr_chunked_inference` for buffered inference, and `examples/asr/asr_cache_aware_streaming/speech_to_text_cache_aware_streaming_infer.py`.
- **Buffered script parameters:** the exact arguments of `speech_to_text_buffered_infer_ctc.py` (`chunk_len_in_secs`, `total_buffer_in_secs`, `model_stride`) appear only in third-party mirrors, so they are **NOT VERIFIED from official docs**.
- **Long audio:** the docs recommend `model.change_attention_model(self_attention_model="rel_pos_local_attn", att_context_size=[128,128])` for audio over 1 h, and `model.change_subsampling_conv_chunking_factor(1)` for subsampling OOM.
- **Canary-only page:** https://docs.nvidia.com/nemo-framework/user-guide/latest/nemotoolkit/asr/streaming_decoding/canary_chunked_and_streaming_decoding.html covers Canary AED only, not CTC.

## 2. Google Gemini API audio
Source: https://ai.google.dev/gemini-api/docs/audio, which 301-redirects to https://aistudio.google.com/docs/audio (verified 2026-12-09)

- **Formats:** audio/wav, mp3, aiff, aac, ogg, flac, mpeg, m4a, l16, opus, alaw, mulaw and webm.
- **Tokens:** "32 tokens per second of audio (1 minute = 1,920 tokens)".
- **Downsampling:** "Downsampled to 16 Kbps". Multi-channel audio is combined to a single channel.
- **Max length:** "9.5 hours of audio per prompt".
- **Inline limit:** "Maximum request size is 20 MB total (including prompts and all files)". Use the Files API above 20 MB or for reuse.
- **Timestamps:** prompts can reference segments in MM:SS. Clipping uses `start_offset`/`end_offset`. Native word-level timestamp output is **NOT VERIFIED**.
- **Streaming and languages:** the audio page points to the Live API for real-time use and to Cloud Speech-to-Text for real-time transcription. The audio page has no language list.
- **Example model ids:** `gemini-4-hydrogen`, plus a mention of `gemini-3.5-transcribe`.

### Live API
Source: https://aistudio.google.com/docs/live-guide (verified 2026-12-09)

- **Input audio:** raw 16-bit PCM, 16 kHz, little-endian (`audio/pcm;rate=16000`). Output audio is 24 kHz.
- **Transcription:** `input_audio_transcription` and `output_audio_transcription` in the setup config, plus an optional `custom_vocabulary` (up to 1,000 terms, best results with 100 or fewer).
- **Vietnamese:** listed (`vi`).
- **Models:** gemini-4-live, gemini-3.8-live, gemini-3.8-live-extended-thinking, gemini-3.1-flash-live-preview, gemini-2.5-flash-native-audio-preview-12-2025.
- **Session limits:** audio-only sessions are 15 min (extendable with session management).

### Models and deprecations
Sources: https://aistudio.google.com/docs/models and https://aistudio.google.com/docs/deprecations (redirected from ai.google.dev; verified 2026-12-09)

- **`gemini-3.5-flash-lite`:** EXISTS. Released 2026-07-21, no shutdown announced.
- **Other current models:**
  - gemini-4-carbon, gemini-4-neon, gemini-4-hydrogen
  - gemini-3.8-flash (released 2026-09-02)
  - gemini-3.6-flash (2026-07-21)
  - gemini-3.1-flash-lite (2026-05-07, shutdown 2027-05-07)
  - gemini-3.1-pro-preview
  - gemini-3-flash-preview
  - gemini-3.5-transcribe and gemini-3.5-transcribe-live
  - gemini-2.5-flash-lite (not deprecated, "until further notice")
- **gemini-2.5-flash:** shutdown 2026-12-01. Requests now route to gemini-3.5-flash-lite.
- **gemini-2.5-pro:** shutdown 2026-12-01. Requests route to gemini-3.8-flash.
- **gemini-2.0-flash, -001, -lite and -lite-001:** shutdown 2026-06-01. The models page lists them as shut down.
- **gemini-1.5-\*:** not on the deprecations page at all. Status is **NOT VERIFIED** (presumed long gone).
- **gemini-4-argon:** deprecated 2026-12-15, routes to gemini-4-carbon.
- **CONFLICT:** the models page says gemini-2.5-flash/pro are "Deprecated" with no date. The deprecations page gives 2026-12-01.

## 3. Amazon Transcribe
- **Language support:** vi-VN is supported for **batch and streaming**. Transcribing numbers is batch-only, acronyms are batch and streaming, and custom language models, redaction and Call Analytics are not available ("no").
  - Source: https://docs.aws.amazon.com/transcribe/latest/dg/supported-languages.html (verified 2026-12-09)
  - vi-VN has no asterisk, so the regional streaming exclusions do not apply to it.
- **Diarization:** batch and streaming in the feature matrix, with no language-restriction footnote. Up to 30 speakers (spk_0 to spk_29). Vietnamese-specific diarization quality is **NOT VERIFIED**.
  - Sources: https://docs.aws.amazon.com/transcribe/latest/dg/feature-matrix.html and https://docs.aws.amazon.com/transcribe/latest/dg/diarization.html (verified 2026-12-09)
- **Partial-result stabilization:** levels low, medium and high. Items carry a `Stable` flag, and `IsPartial` marks segments. The page lists no language restriction.
  - Source: https://docs.aws.amazon.com/transcribe/latest/dg/streaming-partial-results.html (verified 2026-12-09)
- **Punctuation:** output items have type `punctuation` and automatic punctuation appears in examples (English). No per-language punctuation toggle was found. Vietnamese punctuation output is **NOT VERIFIED**.
  - Source: https://docs.aws.amazon.com/transcribe/latest/dg/how-input.html (verified 2026-12-09)
- **Formats:** streaming takes FLAC, Ogg Opus and PCM s16le (not WAV). Batch takes AMR, FLAC, M4A, MP3, MP4, Ogg, WebM and WAV.
  - Sources: https://docs.aws.amazon.com/transcribe/latest/dg/how-input.html and https://docs.aws.amazon.com/transcribe/latest/dg/streaming.html (verified 2026-12-09)
- **Sample rates:** streaming must declare a sample rate. 8 kHz is for telephony, and 16,000 to 48,000 Hz is supported for high fidelity. 16 kHz is recommended. Recommended chunks are 50 to 200 ms.
- **Pricing:**
  - Billing is per second with no minimum, and rates vary by region.
  - The page shows only US East (N. Virginia) examples: streaming $0.01/min, batch $0.006/min. These are example figures, not the full tier table.
  - **ap-southeast-1 prices NOT VERIFIED** (the region dropdown was not rendered).
  - Source: https://aws.amazon.com/transcribe/pricing/ (verified 2026-12-09)

## 4. Silero VAD
- **Latest version:** 6.3 on PyPI, released 2026-11-23.
  - Source: https://pypi.org/project/silero-vad/ (verified 2026-12-09)
- **License:** MIT ("Copyright (c) 2020-present Silero Team").
  - Source: https://raw.githubusercontent.com/snakers4/silero-vad/master/LICENSE (verified 2026-12-09)
  - **CONFLICT:** a badge on GitHub and PyPI reads "CC BY-NC 4.0". The LICENSE file and PyPI classifier say MIT.
- **Sample rates:** 8 kHz and 16 kHz. Multiples of 16 kHz are decimated to 16 kHz.
  - Sources: https://github.com/snakers4/silero-vad and https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/utils_vad.py (verified 2026-12-09)
- **Chunk size:** 512 samples at 16 kHz and 256 at 8 kHz. The error message reads "Supported values: 256 for 8000 sample rate, 512 for 16000".
- **`get_speech_timestamps` defaults:**
  - threshold=0.5
  - sampling_rate=16000
  - min_speech_duration_ms=250
  - max_speech_duration_s=inf
  - min_silence_duration_ms=100
  - speech_pad_ms=30
  - return_seconds=False
  - time_resolution=1
  - neg_threshold=None
  - window_size_samples=512 (deprecated, no effect)
  - min_silence_at_max_speech=98
  - use_max_poss_sil_at_max_speech=True
- **`VADIterator` (streaming) defaults:** model, threshold=0.5, sampling_rate=16000 (only 8000 or 16000), min_silence_duration_ms=100, speech_pad_ms=30, neg_threshold=None (becomes max(threshold-0.15, 0.01)).
- **pip:** `pip install silero-vad`. The core requires **torch>=1.12.0**.
  - Extras: `[audio]` (torchaudio>=0.12.0,<2.10, plus torchcodec on py3.9+), `[codec]`, `[onnx-cpu]` (onnxruntime>=1.16.1, numpy), `[onnx-gpu]` and `[all]`.
  - torchaudio is not a core dependency. It is upper-bounded at <2.10 in the `[audio]` extra.

## 5. Whisper, faster-whisper and PhoWhisper
- **Whisper README:** `transcribe()` "processes the audio with a sliding 30-second window". License is MIT.
  - Source: https://github.com/openai/whisper (verified 2026-12-09)
- **Whisper paper, section 4.5 (long-form):**
  - Window shift uses predicted timestamps. "inaccurate transcription in one window may negatively impact transcription in the subsequent windows."
  - Heuristics: beam size 5, temperature fallback 0 to 1.0 in steps of 0.2 (triggered by avg logprob < -1 or gzip compression ratio > 2.4), previous-text conditioning when T < 0.5, no-speech threshold 0.6 combined with logprob < -1, and an initial timestamp constrained to 0 to 1 s.
  - Section 6 lists "complete hallucination" as a failure mode.
  - Hallucination *specifically on silence* is **NOT VERIFIED** in official OpenAI sources (it is widely reported but was not stated in the pages read).
  - Source: https://arxiv.org/html/2212.04356v1 (verified 2026-12-09)
- **faster-whisper:** `vad_filter=True` uses Silero VAD (bundled `silero_vad_v6.onnx`, run via onnxruntime). The README says the default only removes silence longer than 2 s.
  - VadOptions defaults: threshold 0.5, min_speech_duration_ms 0, max_speech_duration_s inf, min_silence_duration_ms 2000, speech_pad_ms 400.
  - `BatchedInferencePipeline` has VAD on by default. License is MIT.
  - Sources: https://github.com/SYSTRAN/faster-whisper and https://raw.githubusercontent.com/SYSTRAN/faster-whisper/master/faster_whisper/vad.py (verified 2026-12-09)
- **PhoWhisper:** fine-tuned Whisper on 843.79 h.
  - Table 1 training hours: CMV-Vi (Common Voice 14) 3.04 h, **VIVOS 13.94 h**, VLSP 2020 Task-1 240.91 h, private data 585.90 h (26K speakers, 63 provinces).
  - VIVOS validation is 0.98 h and VIVOS test is 0.75 h. Train plus validation (14.92 h) equals the official VIVOS train set, so the **VIVOS test set appears held out**. This is an inference from the table and not stated explicitly.
  - Noise augmentation was applied to a random half of the training data.
  - Sources: https://arxiv.org/html/2406.02555v1 and https://github.com/VinAIResearch/PhoWhisper (verified 2026-12-09)
- **PhoWhisper WER (CMV-Vi / VIVOS / VLSP20-T1 / VLSP20-T2):**

  | Model | CMV-Vi | VIVOS | VLSP20-T1 | VLSP20-T2 |
  |---|---|---|---|---|
  | tiny | 19.05 | 10.41 | 20.74 | 49.85 |
  | base | 16.19 | 8.46 | 19.70 | 43.01 |
  | small | 11.08 | 6.33 | 15.93 | 32.96 |
  | medium | 8.27 | 4.97 | 14.12 | 26.85 |
  | large | 8.14 | 4.67 | 13.75 | 26.68 |

  License is BSD-3-Clause.
- **Leakage conclusion:**
  - **PhoWhisper is in-domain on VIVOS**, since it trained on VIVOS train with the same recording conditions and style. The test set is not used for training, but the comparison is not zero-shot.
  - **Parakeet-vi treats VIVOS as blind**, meaning it is not in its training list.
  - Whether VIVOS train and test speakers are disjoint is **NOT VERIFIED**. The dataset card gives 46 train and 19 test speakers but does not state disjointness.

## 6. JiWER
- **Version:** 4.0.0 on PyPI, released 2025-06-19, Python >= 3.8. It uses RapidFuzz for edit distance.
  - Source: https://pypi.org/project/jiwer/ (verified 2026-12-09)
- **API:** `jiwer.process_words(ref, hyp)` returns an output with .wer, .mer, .wil and .alignments. `jiwer.process_characters(ref, hyp)` returns an output with .cer and .alignments. `alignments` is a list of lists of `AlignmentChunk(type, ref_start_idx, ref_end_idx, hyp_start_idx, hyp_end_idx)`, where type is one of equal, substitute, delete or insert. `jiwer.visualize_alignment(out)` prints the alignment.
  - Sources: https://jitsi.github.io/jiwer/usage/ and https://jitsi.github.io/jiwer/ (verified 2026-12-09)
- **CER and spaces:** `cer_default` = `Strip()` + `ReduceToListOfListOfChars()`. It strips leading and trailing whitespace only. Interior spaces remain characters, so **spaces are counted in CER** (inferred from the transform definitions, not stated verbatim). `wer_default` = RemoveMultipleSpaces + Strip + ReduceToListOfListOfWords.
  - Source: https://jitsi.github.io/jiwer/reference/transformations/ (verified 2026-12-09)
- **Empty references:** defined behavior since 4.0 (for example, `cer('', 'abcde') == 5`).

## 7. VIVOS corpus
Source: https://huggingface.co/datasets/AILAB-VNUHCM/vivos (verified 2026-12-09)

- **License:** CC BY-NC-SA 4.0, research purposes. Users must agree not to try to identify speakers.
- **Splits:** train has 46 speakers, 11,660 utterances and 14:55 h. **Test has 19 speakers, 760 utterances and about 45 min.**
- **Recording:** read speech in a quiet room with a high-quality microphone. Prepared by AILAB, VNUHCM University of Science. Citation: Luong & Vu 2016.
- **Loading:** the HF viewer is broken because dataset scripts (`vivos.py`) are no longer supported, so a manual download or parquet conversion is needed.
- **In known models:** Parakeet-vi lists VIVOS as test only (blind). PhoWhisper trained on VIVOS train/validation and tests on VIVOS test (see section 5).

## 8. Vietnamese punctuation restoration candidates (not verified for quality)
- **dragonSwing/vibert-capu:** https://huggingface.co/dragonSwing/vibert-capu
  - Card license is cc-by-sa-4.0 (a search snippet said MIT, so this is a **CONFLICT**; the card says cc-by-sa-4.0).
  - Base model viBERT (FPTAI/vibert-base-cased), fine-tuned on OSCAR-2109.
  - Restores . , : ? and capitalization. Self-reported F1: period 0.82, comma 0.71, Upper 0.89.
  - Verified 2026-12-09.
- **ngohuudang/xlm-roberta-capu:** https://huggingface.co/ngohuudang/xlm-roberta-capu, cc-by-4.0 per search result. The card was not opened, so this is **NOT VERIFIED**.
- **PhucMap/ViPunctRestoration:** https://huggingface.co/PhucMap/ViPunctRestoration, Keras, MIT per search result. The card was not opened, so this is **NOT VERIFIED**.
- **Background:** the JointCapPunc paper (arXiv 2207.01312) has a joint capitalization and punctuation model and dataset. Not opened.
