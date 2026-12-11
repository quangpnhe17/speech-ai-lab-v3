# Benchmark report 833a2770-e737-43e1-bf76-0cfa924f2925

- Completed: 2026-12-09T06:16:41.935+00:00
- Mode: sequential
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 1804.9 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": null}

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|5.0|bs1 | completed | 0.1288 | 0.0729 | 0.306 | 0.0264 | 47.666 (1) | N/A | 0.918 | 776.0 | 7544.1 | 2391.3 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|10.0|bs1 | completed | 0.1158 | 0.0688 | 0.2589 | 0.0132 | 23.77 (1) | N/A | N/A | 782.7 | 7540.6 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|20.0|bs1 | completed | 0.1038 | 0.0547 | 0.2364 | 0.0092 | 16.678 (1) | N/A | N/A | 771.3 | 7540.1 | 2452.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|30.0|bs1 | completed | 0.0988 | 0.0531 | 0.2205 | 0.008 | 14.422 (1) | N/A | N/A | 784.2 | 7541.9 | 2491.0 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|overlap|10.0|bs1 | completed | 0.0996 | 0.0554 | 0.2114 | 0.0174 | 31.483 (1) | N/A | N/A | 774.1 | 7539.0 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|vad|10.0|bs1 | completed | 0.0784 | 0.0406 | 0.2474 | 0.0163 | 29.334 (1) | N/A | N/A | 765.5 | 7553.9 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|vad|20.0|bs1 | completed | 0.0843 | 0.0441 | 0.231 | 0.0102 | 18.335 (1) | N/A | N/A | 771.8 | 7559.5 | 2450.7 | 0.0 |

## Method

- Accuracy: Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); strict = case+punctuation significant (punctuation split as tokens); normalized = lowercase, punctuation removed; diacritics always preserved; jiwer 3.1.0. Corpus-level aggregation.
- RTF = processing time / audio duration, excluding model load (cold start reported separately).
- CPU: backend process CPU, 100% = one logical core. Cloud providers: local client resources only.
- Percentiles shown only with enough samples (p50>=2, p95>=20, p99>=100).
