# Benchmark report 200595e8-4e60-4610-b031-3d8a6f320bf5

- Completed: 2026-12-09T06:13:38.620+00:00
- Mode: sequential
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 1804.9 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": null}

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1 | completed | 0.0918 | 0.0461 | 0.2219 | 0.0083 | 15.021 (1) | N/A | 9.151 | 780.8 | 6707.9 | 2490.7 | 0.0 |
| parakeet-ctc-0.6b-vi|cpu|fp32|full|10.0|bs1 | completed | 0.0918 | 0.0461 | 0.2219 | 0.0683 | 123.196 (1) | N/A | 7.2 | 788.6 | 8235.2 | 8.1 | 0.0 |

## Method

- Accuracy: Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); strict = case+punctuation significant (punctuation split as tokens); normalized = lowercase, punctuation removed; diacritics always preserved; jiwer 3.1.0. Corpus-level aggregation.
- RTF = processing time / audio duration, excluding model load (cold start reported separately).
- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.
- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).
