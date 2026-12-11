# Benchmark report b5d8e2c3-b59d-4721-9fd1-aedf80e3d8d9

- Completed: 2026-12-09T09:30:34.237+00:00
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
| Fixed 10 s | completed | 0.1158 | 0.0688 | 307 / 188 / 56 | 0.9605 | N/A | N/A | 7 |
| Adaptive 10 s (V2 live) | completed | 0.0866 | 0.0461 | 271 / 99 / 42 | 0.9792 | N/A | N/A | 2 |
| V2 'vad' 10 s (3 s window) | completed | 0.0784 | 0.0406 | 249 / 80 / 44 | 0.9832 | N/A | N/A | 4 |
| Overlap 10/2 s | completed | 0.0996 | 0.0554 | 282 / 146 / 46 | 0.9693 | N/A | N/A | 2 |
| Silence 4-25 s | completed | 0.0839 | 0.0421 | 272 / 77 / 50 | 0.9838 | N/A | N/A | 4 |
| Silero VAD 4-25 s | completed | 0.0843 | 0.0416 | 278 / 70 / 53 | 0.9853 | N/A | N/A | 2 |
| Hybrid Silero +1 s overlap | completed | 0.0843 | 0.0416 | 278 / 70 / 53 | 0.9853 | N/A | N/A | 2 |
| Full file | completed | 0.0918 | 0.0461 | 292 / 85 / 60 | 0.9821 | N/A | N/A | 4 |

## Pipelines

| Target | Segmentation | Preprocessing | Post-processing |
|---|---|---|---|
| Fixed 10 s | fixed 10s | none | overlap_align |
| Adaptive 10 s (V2 live) | adaptive 10s | none | overlap_align |
| V2 'vad' 10 s (3 s window) | vad 10s | none | overlap_align |
| Overlap 10/2 s | overlap 10s/2s | none | overlap_align |
| Silence 4-25 s | silence 4-25s | none | overlap_align |
| Silero VAD 4-25 s | silero_vad 4-25s | none | overlap_align |
| Hybrid Silero +1 s overlap | hybrid 4-25s +1s ovl | none | overlap_align |
| Full file | full | none | overlap_align |

## Reproducibility

| Item | Audio SHA-256 | Reference version | Reference status |
|---|---|---|---|
| vivos_long_30min | N/A… | 1 | verified |

## Technical details (secondary)

| Target | Status | WER (norm) | CER (norm) | WER (strict) | RTF | Latency mean s (n) | p95 | Cold load s (N/A = already warm) | CPU avg % (1 core=100) | RSS peak MB | VRAM peak MB | Cost USD/audio-h |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| parakeet-ctc-0.6b-vi|cuda|fp32|fixed|10.0|bs1#451a94 | completed | 0.1158 | 0.0688 | 0.2589 | 0.0135 | 24.332 (1) | N/A | 22.57 | 776.5 | 2077.5 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|adaptive|10.0|bs1#4a7027 | completed | 0.0866 | 0.0461 | 0.2556 | 0.0149 | 26.886 (1) | N/A | N/A | 782.6 | 1800.6 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|vad|10.0|bs1#d46b58 | completed | 0.0784 | 0.0406 | 0.2474 | 0.0161 | 28.999 (1) | N/A | N/A | 777.4 | 1805.9 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|overlap|10.0|bs1#d7e1ba | completed | 0.0996 | 0.0554 | 0.2114 | 0.0165 | 29.78 (1) | N/A | N/A | 780.5 | 1716.9 | 2411.8 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silence|10.0|bs1#3c24a0 | completed | 0.0839 | 0.0421 | 0.235 | 0.0117 | 21.116 (1) | N/A | N/A | 775.5 | 1969.2 | 2469.7 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|silero_vad|10.0|bs1#eb791a | completed | 0.0843 | 0.0416 | 0.2356 | 0.0227 | 41.025 (1) | N/A | N/A | 99.3 | 2091.8 | 2470.6 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|hybrid|10.0|bs1#87bc75 | completed | 0.0843 | 0.0416 | 0.2356 | 0.0222 | 40.018 (1) | N/A | N/A | 96.3 | 2105.5 | 2470.6 | 0.0 |
| parakeet-ctc-0.6b-vi|cuda|fp32|full|10.0|bs1#a2bb2c | completed | 0.0918 | 0.0461 | 0.2219 | 0.0095 | 17.208 (1) | N/A | N/A | 79.7 | 2351.6 | 2490.7 | 0.0 |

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
