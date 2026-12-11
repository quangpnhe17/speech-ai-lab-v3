# Benchmark report 23b9ca81-061b-4504-97c1-56406cb49505

- Completed: 2026-12-09T09:44:43.126+00:00
- Execution: replay (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 233.3 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Endpoint (speech-driven) | completed | 0.0624 | 0.0306 | 32 / 6 / 1 | 0.9904 | 0.7632 | 0.3721 | 0 |
| Adaptive 10 s (V2) | completed | 0.0768 | 0.0368 | 37 / 8 / 3 | 0.9872 | 0.5479 | 0.3333 | 0 |
| Fixed 10 s (Phase-1-like) | completed | 0.0928 | 0.0475 | 41 / 14 / 3 | 0.9776 | 0.4179 | 0.339 | 0 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Endpoint (speech-driven) | full | none | overlap_align |
| Adaptive 10 s (V2) | full | none | overlap_align |
| Fixed 10 s (Phase-1-like) | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_50_concat | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#47fe9d | completed | 0.0624 | 0.0306 | 0.2352 | 0.0308 | 7.191 (1) | N/A | N/A | N/A | N/A | N/A | N/A |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#4ffc39 | completed | 0.0768 | 0.0368 | 0.2496 | 0.0196 | 4.571 (1) | N/A | N/A | N/A | N/A | N/A | N/A |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#ea401a | completed | 0.0928 | 0.0475 | 0.256 | 0.0182 | 4.248 (1) | N/A | N/A | N/A | N/A | N/A | N/A |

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
