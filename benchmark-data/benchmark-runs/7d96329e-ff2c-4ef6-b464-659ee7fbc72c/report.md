# Benchmark report 7d96329e-ff2c-4ef6-b464-659ee7fbc72c

- Completed: 2026-12-09T09:32:08.758+00:00
- Execution: file (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 233.3 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Fixed 10 s raw | completed | 0.0928 | 0.0475 | 41 / 14 / 3 | 0.9776 | 0.4179 | 0.339 | 0 |
| Fixed 10 s + boundary repair | completed | 0.0928 | 0.0475 | 41 / 14 / 3 | 0.9776 | 0.3939 | 0.339 | 0 |
| Silence 4-25 s raw | completed | 0.0784 | 0.0391 | 38 / 8 / 3 | 0.9872 | 0.5846 | 0.2273 | 0 |
| Silence 4-25 s + boundary repair | completed | 0.0784 | 0.0391 | 38 / 8 / 3 | 0.9872 | 0.5846 | 0.2273 | 0 |
| Full file (Parakeet internal ~30 s) | completed | 0.0896 | 0.0409 | 41 / 8 / 7 | 0.9872 | 0.5397 | 0.3137 | 1 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Fixed 10 s raw | fixed 10s | none | overlap_align |
| Fixed 10 s + boundary repair | fixed 10s | none | overlap_align+repair |
| Silence 4-25 s raw | silence 4-25s | none | overlap_align |
| Silence 4-25 s + boundary repair | silence 4-25s | none | overlap_align+repair |
| Full file (Parakeet internal ~30 s) | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_50_concat | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|10.0|bs1#4282ba | completed | 0.0928 | 0.0475 | 0.256 | 0.0116 | 2.695 (1) | N/A | N/A | 99.0 | 2232.4 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|10.0|bs1#251b39 | completed | 0.0928 | 0.0475 | 0.2528 | 0.0116 | 2.716 (1) | N/A | N/A | 101.1 | 2232.4 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silence|10.0|bs1#69aaa4 | completed | 0.0784 | 0.0391 | 0.2176 | 0.0109 | 2.552 (1) | N/A | N/A | 92.7 | 2236.5 | 2465.2 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silence|10.0|bs1#448804 | completed | 0.0784 | 0.0391 | 0.2176 | 0.011 | 2.568 (1) | N/A | N/A | 76.7 | 2239.7 | 2465.2 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#16c2d6 | completed | 0.0896 | 0.0409 | 0.2352 | 0.0097 | 2.258 (1) | N/A | N/A | 83.3 | 2256.5 | 2490.1 | 0.0 |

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
