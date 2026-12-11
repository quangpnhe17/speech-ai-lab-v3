# Benchmark report 7585dd89-e84d-4de4-a0b5-44cc32ffd6bb

- Completed: 2026-12-09T09:32:40.426+00:00
- Execution: file (file = offline as fast as possible; replay = real-time feed through the live pipeline; live = microphone, all targets at once)
- Mode: sequential
- Evaluation version: v3.0
- Repeats: 1, warm-up runs: 0, concurrency: 1
- Items: 50, total audio: 213.7 s
- Machine: AMD Ryzen 7 5800H with Radeon Graphics (8C/16T), RAM 27.9 GB, GPU: NVIDIA GeForce RTX 3050 Ti Laptop GPU
- Versions: {"python": "3.11.17", "torch": "2.8.0+cu126", "torchaudio": "2.8.0+cu126", "nemo_toolkit": "2.6.2", "fastapi": "0.166.0", "numpy": "2.4.6", "jiwer": "3.1.0", "google-genai": "3.8.0", "boto3": "1.44.21", "amazon-transcribe": "0.6.4", "faster-whisper": null, "pyannote.audio": null, "silero-vad": "6.3"}

## Quality (primary)

| Target | Status | WER (norm) | CER (norm) | S / D / I | Completeness | Sentence F1 | Comma F1 | Repeats |
|---|---|---|---|---|---|---|---|---|
| None | completed | 0.0576 | 0.0278 | 28 / 7 / 1 | 0.9888 | 0.963 | 0.6 | 0 |
| Peak norm | completed | 0.0576 | 0.0278 | 28 / 7 / 1 | 0.9888 | 0.963 | 0.6 | 0 |
| RMS -20 dBFS | completed | 0.0576 | 0.0278 | 28 / 7 / 1 | 0.9888 | 0.963 | 0.5854 | 0 |
| High-pass 80 Hz | completed | 0.0576 | 0.0278 | 28 / 7 / 1 | 0.9888 | 0.963 | 0.6 | 0 |
| DC removal | completed | 0.0576 | 0.0278 | 28 / 7 / 1 | 0.9888 | 0.963 | 0.6 | 0 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| None | full | none | overlap_align |
| Peak norm | full | peak | overlap_align |
| RMS -20 dBFS | full | rms-20 | overlap_align |
| High-pass 80 Hz | full | hp80 | overlap_align |
| DC removal | full | dc | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_test_0000 | N/A… | 1 | verified |
| vivos_test_0020 | N/A… | 1 | verified |
| vivos_test_0040 | N/A… | 1 | verified |
| vivos_test_0060 | N/A… | 1 | verified |
| vivos_test_0080 | N/A… | 1 | verified |
| vivos_test_0100 | N/A… | 1 | verified |
| vivos_test_0120 | N/A… | 1 | verified |
| vivos_test_0140 | N/A… | 1 | verified |
| vivos_test_0160 | N/A… | 1 | verified |
| vivos_test_0180 | N/A… | 1 | verified |
| vivos_test_0200 | N/A… | 1 | verified |
| vivos_test_0220 | N/A… | 1 | verified |
| vivos_test_0240 | N/A… | 1 | verified |
| vivos_test_0260 | N/A… | 1 | verified |
| vivos_test_0280 | N/A… | 1 | verified |
| vivos_test_0300 | N/A… | 1 | verified |
| vivos_test_0320 | N/A… | 1 | verified |
| vivos_test_0340 | N/A… | 1 | verified |
| vivos_test_0360 | N/A… | 1 | verified |
| vivos_test_0380 | N/A… | 1 | verified |
| vivos_test_0400 | N/A… | 1 | verified |
| vivos_test_0420 | N/A… | 1 | verified |
| vivos_test_0440 | N/A… | 1 | verified |
| vivos_test_0460 | N/A… | 1 | verified |
| vivos_test_0480 | N/A… | 1 | verified |
| vivos_test_0500 | N/A… | 1 | verified |
| vivos_test_0520 | N/A… | 1 | verified |
| vivos_test_0540 | N/A… | 1 | verified |
| vivos_test_0560 | N/A… | 1 | verified |
| vivos_test_0580 | N/A… | 1 | verified |
| vivos_test_0600 | N/A… | 1 | verified |
| vivos_test_0620 | N/A… | 1 | verified |
| vivos_test_0640 | N/A… | 1 | verified |
| vivos_test_0660 | N/A… | 1 | verified |
| vivos_test_0680 | N/A… | 1 | verified |
| vivos_test_0700 | N/A… | 1 | verified |
| vivos_test_0720 | N/A… | 1 | verified |
| vivos_test_0740 | N/A… | 1 | verified |
| vivos_test_0760 | N/A… | 1 | verified |
| vivos_test_0780 | N/A… | 1 | verified |
| vivos_test_0800 | N/A… | 1 | verified |
| vivos_test_0820 | N/A… | 1 | verified |
| vivos_test_0840 | N/A… | 1 | verified |
| vivos_test_0860 | N/A… | 1 | verified |
| vivos_test_0880 | N/A… | 1 | verified |
| vivos_test_0900 | N/A… | 1 | verified |
| vivos_test_0920 | N/A… | 1 | verified |
| vivos_test_0940 | N/A… | 1 | verified |
| vivos_test_0960 | N/A… | 1 | verified |
| vivos_test_0980 | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#35b6f3 | completed | 0.0576 | 0.0278 | 0.2656 | 0.0285 | 0.1217 (50) | 0.1391 | N/A | 97.4 | 2244.5 | 2422.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#644501 | completed | 0.0576 | 0.0278 | 0.2656 | 0.0272 | 0.1163 (50) | 0.1423 | N/A | 98.9 | 2245.8 | 2422.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#e798f0 | completed | 0.0576 | 0.0278 | 0.2672 | 0.0271 | 0.1158 (50) | 0.1392 | N/A | 99.5 | 2245.8 | 2422.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#8cb843 | completed | 0.0576 | 0.0278 | 0.2656 | 0.0269 | 0.1149 (50) | 0.1493 | N/A | 95.5 | 2245.9 | 2422.1 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#0c2de9 | completed | 0.0576 | 0.0278 | 0.2656 | 0.0279 | 0.1194 (50) | 0.1455 | N/A | 98.0 | 2245.9 | 2422.1 | 0.0 |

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
