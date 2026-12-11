# Benchmark report 984090bf-35e9-4e52-90e4-74165002e8d5

- Completed: 2026-12-09T06:09:28.673+00:00
- Mode: sequential
- Repeats: 3, warm-up runs: 1, concurrency: 1
- Items: 50, total audio: 213.7 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": null}

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cpu|fp32|full|10.0|bs1 | completed | 0.0576 | 0.0278 | 0.2656 | 0.1507 | 0.644 (150) | 0.9675 | 50.855 | 764.0 | 4514.0 | N/A | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1 | completed | 0.0576 | 0.0278 | 0.2656 | 0.0344 | 0.1472 (150) | 0.1575 | 11.384 | 771.1 | 5042.1 | 2424.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp16|full|10.0|bs1 | completed | 0.088 | 0.0623 | 0.2768 | 0.0367 | 0.1568 (150) | 0.2194 | 11.53 | 753.5 | 5779.3 | 2397.1 | 0.0 |

## Method

- Accuracy: Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); strict = case+punctuation significant (punctuation split as tokens); normalized = lowercase, punctuation removed; diacritics always preserved; jiwer 3.1.0. Corpus-level aggregation.
- RTF = processing time / audio duration, excluding model load (cold start reported separately).
- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.
- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).
