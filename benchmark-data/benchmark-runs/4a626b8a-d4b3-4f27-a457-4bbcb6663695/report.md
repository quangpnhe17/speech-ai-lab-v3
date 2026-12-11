# Benchmark report 4a626b8a-d4b3-4f27-a457-4bbcb6663695

- Completed: 2026-12-09T09:33:01.180+00:00
- Execution: file (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 1, total audio: 300.0 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| Fixed 10 s | completed | N/A | N/A | N/A / N/A / N/A | N/A | N/A | N/A | N/A |
| Silence 4-25 s | completed | N/A | N/A | N/A / N/A / N/A | N/A | N/A | N/A | N/A |
| Silero VAD 4-25 s | completed | N/A | N/A | N/A / N/A / N/A | N/A | N/A | N/A | N/A |
| Full file | completed | N/A | N/A | N/A / N/A / N/A | N/A | N/A | N/A | N/A |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Fixed 10 s | fixed 10s | none | overlap_align |
| Silence 4-25 s | silence 4-25s | none | overlap_align |
| Silero VAD 4-25 s | silero_vad 4-25s | none | overlap_align |
| Full file | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vi_000001_5min_mono16k | N/A… | N/A | none |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|10.0|bs1#451a94 | completed | N/A | N/A | N/A | 0.0154 | 4.635 (1) | N/A | N/A | 95.9 | 2241.7 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silence|10.0|bs1#3c24a0 | completed | N/A | N/A | N/A | 0.012 | 3.59 (1) | N/A | N/A | 94.7 | 2246.4 | 2469.6 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silero_vad|10.0|bs1#eb791a | completed | N/A | N/A | N/A | 0.0253 | 7.581 (1) | N/A | N/A | 96.5 | 2260.4 | 2468.0 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#a2bb2c | completed | N/A | N/A | N/A | 0.0099 | 2.983 (1) | N/A | N/A | 81.1 | 2269.7 | 2490.5 | 0.0 |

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
