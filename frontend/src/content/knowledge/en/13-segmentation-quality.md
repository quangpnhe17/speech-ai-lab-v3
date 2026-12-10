---
title: Audio segmentation, text segmentation and transcript quality
description: Why an audio chunk is not a sentence; VAD, endpointing, partial/final results, transcript merging and evaluation.
---

## Overview {#overview}

A speech-to-text system usually has to split audio into pieces because of memory, latency or service limits. How it splits matters for quality: a cut in the wrong place can **lose words at the boundary**, **repeat words** or **put a full stop in the middle of a sentence**. This chapter explains the concepts, the strategies implemented in the lab and the results measured on the project's data [ref:lab-results].

## Four different concepts {#four-concepts}

| Concept | What it is | Example in the lab |
|---|---|---|
| Audio frame | Small unit for capture and transport | 100 ms of 16 kHz PCM over the WebSocket |
| Inference chunk | The audio one AI call receives | 4–25 s with the pause-driven strategy |
| Speech segment | A stretch of voice found by VAD / silence detection | 0.6 s of silence closes a stretch |
| Text segment | A sentence or paragraph meaningful to a reader | A paragraph starts after a sentence and a long pause |

These units **do not coincide**. A WebSocket message is not a recognition call; a recognition call is not a sentence; a pause is not necessarily the end of a sentence, and even less a change of speaker.

## Why a chunk is not a sentence {#why-chunk-not-sentence}

People pause in the middle of a sentence to think, and say several sentences without pausing. If every chunk is displayed on its own line, the text breaks in odd places:

> “Today we will discuss applying artificial intelligence in” / “education and its effects…”

The lab therefore **never breaks lines per chunk**. Text is joined into running prose; a new paragraph starts only when a sentence ends (. ? !) **and** the speaker paused long enough (1.5 s by default). This is still an approximation: pauses do not reveal topics or speakers.

## What VAD can and cannot do {#vad-no-meaning}

Voice Activity Detection answers one question: *is there a human voice in this audio?* Silero VAD is a small model working on 512-sample windows at 16 kHz (256 at 8 kHz), with parameters such as a probability threshold, minimum speech duration, minimum silence duration and speech padding [ref:silero]. VAD **does not understand content**: it does not know whether a sentence has ended or whether the speaker changed.

::: warning Never delete audio because of VAD
In the lab VAD only chooses **where cutting is allowed**. Audio that VAD considers silent stays on disk and inside the chunks, so the first and last sounds of words are not lost.
:::

## Live endpointing {#endpointing}

Endpointing decides **when a stretch of speech is finished** and can be sent for recognition. The lab's `endpoint` strategy:

1. Tracks the audio energy against the *noise floor measured in this session* (or uses Silero VAD).
2. Once speech has occurred and is followed by ≥ 0.6 s of silence, cuts **in the middle of the pause**.
3. If someone speaks for more than 20 s without pausing, force-cuts at the quietest point of the last 2 s and marks the cut as “forced”.

Compared with cutting every 10 s, text appears right after the speaker pauses and cuts usually fall in natural pauses.

::: technical
Recognition with Parakeet in the lab is **buffered / chunk-based inference**, not native streaming: the model card describes no streaming mode for the Vietnamese checkpoint [ref:parakeet-card]. NeMo offers buffered pipelines for offline models and cache-aware pipelines for models trained for streaming [ref:nemo-inference]. The WebSocket only *transports* audio; it does not make a model streaming.
:::

## File segmentation strategies {#strategies}

| Strategy | Where it cuts | Purpose |
|---|---|---|
| Fixed | Exactly every N s | Control; Phase-1-like for N = 10 |
| Adaptive (V2) | Near N s, at the quietest point of the last 2–3 s | The lab's previous strategy |
| Overlap | Every N s with a few seconds of overlap | Keeps context at boundaries |
| Silence / Silero VAD | The longest pause inside each 4–25 s stretch | Speech-driven, not clock-driven |
| Hybrid | As above, plus overlap only at forced cuts | No lost words where there is no pause |
| Full | The whole file | Most context; Parakeet splits ~30 s internally |

Whisper and many other models also process long audio with a sliding window; errors in one window can carry into the next [ref:whisper-paper].

## Partial and final results {#partial-final}

- **Partial (interim)**: text of the segment still being spoken; it may change. Shown in light italics.
- **Final**: text of a closed segment; never overwritten.

With Parakeet, partials come from re-recognizing the open segment when the machine is idle — there are no fake partials. Cloud engines get no partials in the lab (no hidden cost), except Amazon Transcribe streaming, which returns its own partials with partial-result stabilization [ref:aws-partial].

## Transcript stabilization {#stabilization}

The lab measures partial **stability**: the share of words of the last partial that keep their position in the final. A low value means the text “jumps” while the user reads it.

## Merging chunk results {#merging}

| Merge | How it works | Risk |
|---|---|---|
| Concatenate | Join chunk texts | With overlap: the shared part is repeated |
| Timestamp ownership | Keep words whose midpoint is in the chunk's own region | CTC timestamps jitter 0.1–0.3 s, losing/repeating words |
| Overlap alignment | Find the common word run in the overlap and join in its middle | Needs word timestamps |

Repeated words can come from: genuine repetition by the speaker, audio overlap, retries, or partial updates. The lab only flags a repeat as “suspected” when it does **not** appear in the reference.

## Punctuation and sentence-boundary metrics {#punctuation-metrics}

WER/CER (normalized mode) ignore punctuation, so they cannot tell whether a text is readable. The lab aligns reference and hypothesis words with JiWER [ref:jiwer] and compares the mark after each aligned word pair:

- **Sentence boundaries**: . ? ! … — precision, recall, F1.
- **Commas**: scored separately.

This needs a **punctuated** reference. The punctuation of VIVOS used in the lab comes from a dataset mirror whose origin is not verified, so it is an indicator only.

## Error analysis {#error-analysis}

The benchmark result screen highlights **wrong**, **missing** and **extra** words, lists long extra runs (≥ 3 words) to listen to again — these are *candidates* for generated content, not a verdict — and counts missing words in the first/last 10% of the recording, where onsets and endings are often lost.

## Vietnamese tokenization {#tokenization}

Vietnamese is written with spaces between **syllables**, so a “word” in the lab's WER is one syllable (the usual convention for VIVOS/VLSP). Tone marks are always kept: “dep” differs from “đẹp”.

## Results measured in the lab {#project-results}

::: project Controlled experiments (Parakeet, GPU, 2026-12-09)
- VIVOS-long 30 min: fixed 10 s WER **11.58%** (188 missing words); pause-driven **8.39%** (77 missing); Silero VAD **8.43%**; V2 adaptive with a 3 s window **7.84%**; whole file 9.18%.
- Merging 10/2 s overlapping chunks: concatenation **30.56%** (1070 extra words), timestamp ownership 12.27%, alignment 9.96%.
- 50 VIVOS sentences joined into 4 min: pause-driven cutting lowers WER 9.28% → 7.84% and raises sentence-boundary F1 0.42 → 0.58. Repairing punctuation at forced cuts did **not** help (F1 0.42 → 0.39).
- Preprocessing (normalization, high-pass, DC removal) did not change WER on clean VIVOS.
- Live recognition (4 min replayed in real time): pause-driven WER **6.24%**, sentence-boundary F1 **0.76**; V2 ~10 s cuts 7.68% / 0.55; fixed 10 s 9.28% / 0.42. Finals arrive ~0.5 s after the speaker pauses.
:::

## Limitations {#limitations}

VIVOS is read speech, one speaker, a quiet room; the long versions are concatenated audio with regular 0.4 s silences — favourable conditions for pause-driven cutting. Real conversations have several speakers, overlapping speech and fewer clear pauses. No strategy should be declared best for Tri Duc before measuring on real discussion recordings with a verified reference.
