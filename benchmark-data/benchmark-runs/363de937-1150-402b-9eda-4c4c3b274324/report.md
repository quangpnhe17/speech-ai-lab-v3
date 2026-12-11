# Benchmark report 363de937-1150-402b-9eda-4c4c3b274324

- Completed: 2026-12-09T10:15:32.964+00:00
- Execution: live (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: parallel
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 15.2 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

> WARNING: live benchmark: all targets ran at the same time on the same machine; speed numbers include contention and are not comparable with independent (sequential) runs

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Endpoint (speech-driven) | completed | 0.5278 | 0.4951 | 2 / 35 / 1 | 0.5139 | N/A | N/A | 0 |
| Adaptive 10 s (V2 live) | completed | 0.5139 | 0.4918 | 1 / 35 / 1 | 0.5139 | N/A | N/A | 0 |
| Fixed 10 s (Phase-1-like) | completed | 0.5417 | 0.4984 | 3 / 35 / 1 | 0.5139 | N/A | N/A | 0 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Endpoint (speech-driven) | full | none | overlap_align |
| Adaptive 10 s (V2 live) | full | none | overlap_align |
| Fixed 10 s (Phase-1-like) | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| 1eb900af-fd4f-4274-b0b1-570f37d19c1f | fbb434185ec57844… | N/A | unverified (typed for this run) |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cpu|fp32|full|bs1#1a8d5c | completed | 0.5278 | 0.4951 | 0.6389 | 0.4626 | 7.032 (1) | N/A | N/A | N/A | N/A | N/A | N/A |
| parakeet-ctc-0.6b-vi|cpu|fp32|full|bs1#07e432 | completed | 0.5139 | 0.4918 | 0.625 | 0.5011 | 7.616 (1) | N/A | N/A | N/A | N/A | N/A | N/A |
| parakeet-ctc-0.6b-vi|cpu|fp32|full|bs1#589efe | completed | 0.5417 | 0.4984 | 0.6528 | 0.7422 | 11.281 (1) | N/A | N/A | N/A | N/A | N/A | N/A |

## Method

- Accuracy: Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); strict = case+punctuation significant (punctuation split as tokens); normalized = lowercase, punctuation removed; diacritics always preserved; jiwer 3.1.0. Corpus-level aggregation.
- RTF = processing time / audio duration, excluding model load (cold start reported separately).
- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.
- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).
- Punctuation: marks after aligned words (classes sentence end, comma); only with a punctuated reference.
- Repeats: immediately repeated n-grams not present in the reference (overlap/retry duplication candidates).

## Limitations

- One dataset is not enough to rank engines; read speech, one speaker and clean audio give optimistic numbers.
- Draft (machine-generated) references are never scored; unverified references are labelled as such.
- Live/replay speed numbers depend on what else ran on the machine at the same time.
