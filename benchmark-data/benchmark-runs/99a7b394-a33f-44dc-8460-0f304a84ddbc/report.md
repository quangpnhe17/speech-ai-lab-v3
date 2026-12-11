# Benchmark report 99a7b394-a33f-44dc-8460-0f304a84ddbc

- Completed: 2026-12-09T10:15:55.984+00:00
- Execution: replay (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 3.1 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Endpoint | completed | 0.1538 | 0.0556 | 2 / 0 / 0 | 1.0 | 1.0 | 0.6667 | 0 |
| Fixed 10 s | completed | 0.1538 | 0.0556 | 2 / 0 / 0 | 1.0 | 1.0 | 0.6667 | 0 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Endpoint | full | none | overlap_align |
| Fixed 10 s | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_test_0000 | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cpu|fp32|full|10.0|bs1#626867 | completed | 0.1538 | 0.0556 | 0.3846 | 0.3112 | 0.953 (1) | N/A | N/A | N/A | N/A | N/A | N/A |
| parakeet-ctc-0.6b-vi|cpu|fp32|full|10.0|bs1#e6046b | completed | 0.1538 | 0.0556 | 0.3846 | 0.2956 | 0.905 (1) | N/A | N/A | N/A | N/A | N/A | N/A |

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
