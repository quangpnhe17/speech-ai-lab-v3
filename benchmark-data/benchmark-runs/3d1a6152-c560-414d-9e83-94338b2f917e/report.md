# Benchmark report 3d1a6152-c560-414d-9e83-94338b2f917e

- Completed: 2026-12-09T04:43:10.616+00:00
- Mode: sequential
- Repeats: 3, warm-up runs: 1, concurrency: 2
- Items: 1, total audio: 32.4 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": null}

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cpu|fp32|full|10.0|bs1 | completed | 0.1528 | 0.0623 | 0.2778 | 0.0801 | 2.5937 (3) | N/A | N/A | 785.0 | 3533.2 | N/A | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1 | completed | 0.1528 | 0.0623 | 0.2778 | 0.0079 | 0.2563 (3) | N/A | 0.891 | 791.3 | 1806.2 | 2502.0 | 0.0 |

## Method

- Accuracy: Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); strict = case+punctuation significant (punctuation split as tokens); normalized = lowercase, punctuation removed; diacritics always preserved; jiwer 3.1.0. Corpus-level aggregation.
- RTF = processing time / audio duration, excluding model load (cold start reported separately).
- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.
- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).
