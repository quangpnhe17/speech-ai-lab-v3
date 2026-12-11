# Benchmark report f1af76ef-7b8a-40a8-a6e3-1a77a7224470

- Completed: 2026-12-09T09:31:55.113+00:00
- Execution: file (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 1804.9 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Concat | completed | 0.3056 | 0.2545 | 298 / 86 / 1070 | 0.9819 | N/A | N/A | 32 |
| Timestamp ownership | completed | 0.1227 | 0.0786 | 290 / 137 / 157 | 0.9712 | N/A | N/A | 109 |
| Overlap alignment | completed | 0.0996 | 0.0554 | 282 / 146 / 46 | 0.9693 | N/A | N/A | 2 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Concat | overlap 10s/2s | none | concat |
| Timestamp ownership | overlap 10s/2s | none | timestamp |
| Overlap alignment | overlap 10s/2s | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_long_30min | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|overlap|10.0|bs1#2e4dde | completed | 0.3056 | 0.2545 | 0.4643 | 0.0153 | 27.615 (1) | N/A | N/A | 98.6 | 2238.8 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|overlap|10.0|bs1#1248a0 | completed | 0.1227 | 0.0786 | 0.24 | 0.0144 | 25.979 (1) | N/A | N/A | 98.3 | 2238.8 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|overlap|10.0|bs1#208bd6 | completed | 0.0996 | 0.0554 | 0.2114 | 0.0146 | 26.374 (1) | N/A | N/A | 98.6 | 2231.2 | 2411.8 | 0.0 |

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
