# Benchmark report f2418b6a-ec76-4de7-98de-76163ee7bd22

- Completed: 2026-12-09T10:14:03.857+00:00
- Execution: file (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 3, warm-up runs: 0, concurrency: 2
- Items: 1, total audio: 32.4 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi/cpu · silence 4-25s | completed | 0.0417 | 0.0361 | 3 / 3 / 3 | 0.9861 | N/A | N/A | 0 |
| parakeet-ctc-0.6b-vi/cuda · silence 4-25s | completed | 0.0417 | 0.0361 | 3 / 3 / 3 | 0.9861 | N/A | N/A | 0 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| parakeet-ctc-0.6b-vi/cpu · silence 4-25s | silence 4-25s | none | overlap_align |
| parakeet-ctc-0.6b-vi/cuda · silence 4-25s | silence 4-25s | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| d073885d-e57d-47e9-8fe8-4937543298b7 | 2c4a42199f2f8e4a… | N/A | unverified (typed for this run) |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cpu|fp32|silence|10.0|bs1#2d1cca | completed | 0.0417 | 0.0361 | 0.1944 | 0.2238 | 7.2457 (3) | N/A | N/A | 99.6 | 6050.6 | 8.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silence|10.0|bs1#2d1cca | completed | 0.0417 | 0.0361 | 0.1944 | 0.0095 | 0.307 (3) | N/A | 1.005 | 100.2 | 5420.2 | 2462.5 | 0.0 |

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
