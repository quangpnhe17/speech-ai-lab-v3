# STT Quality Experiment Plan (experiment-driven development)

Runner: `backend/scripts/run_experiments.py [API] B D E C S FL` (public API; every run is in Benchmark History).
Engine: Parakeet CTC 0.6B vi, fp32, RTX 3050 Ti 4 GB (file) / CPU or GPU as noted. Evaluation `v3.0`
(NFC, syllable tokens, diacritics kept, normalized WER unless stated). Date: 2026-12-09.

| ID | Hypothesis | Input | Baseline | Variable | Controlled | Expected | Actual (run) | Evaluation | Limitations |
|---|---|---|---|---|---|---|---|---|---|
| EXP-B1 | Cutting at pauses loses fewer words than cutting on a time grid | vivos-long (30 min) | Fixed 10 s | Segmentation: fixed / adaptive / V2-vad / overlap / silence / Silero / hybrid / full | Model, device, precision, merge, audio, reference | Pause-driven < fixed | Fixed 11.58% (D 188) · adaptive 2 s 8.66% · V2-vad 3 s **7.84%** · overlap 9.96% · silence 8.39% (D 77) · Silero 8.43% (D 70) · hybrid = Silero (no forced cuts) · full 9.18% (`b5d8e2c3`) | corpus WER/CER, S/D/I | Synthetic: regular 0.4 s silences favour every pause-aware method; adaptive V2 slightly better than silence here — **not** a general ranking |
| EXP-B2 | Same on real conversation | conversation-2spk (5 min phone) | Fixed 10 s | Segmentation | as B1 | — | 30 / 20 / 21 / 1 chunks; **no WER** (no reference) (`4a626b8a`) | chunk counts only | Needs a verified reference |
| EXP-D1 | Concatenating overlapped outputs duplicates text; alignment fixes it | vivos-long | Concat | Merge: concat / timestamp / overlap_align | Overlap 10/2 s chunks, model | concat ≫ others | Concat **30.56%** (I 1070) · timestamp 12.27% (I 157) · alignment **9.96%** (I 46) (`f1af76ef`) | WER, insertions, repeats | Overlap merge needs word timestamps |
| EXP-E1 | Pause-driven chunks give better sentence boundaries; boundary repair helps fixed chunks | vivos-50-concat (233 s, punctuated ref) | Fixed 10 s raw | Segmentation + repair on/off | Model, audio, reference | repair ↑ F1 | Fixed raw WER 9.28%, sentence F1 0.418 · fixed+repair F1 **0.394** (1 join repaired) · silence raw WER **7.84%**, F1 **0.585** · silence+repair identical (0 forced joins) · full WER 8.96%, F1 0.540 (`7d96329e`) | aligned sentence/comma P/R/F1 | Punctuated reference from the corpus mirror (origin not verified); 50 sentences |
| EXP-C1 | Normalization / high-pass / DC removal improve recognition | vivos-test 50 utts | None | Preprocessing | Model, full-utterance decoding | no change on clean audio | WER 5.76% for all five; comma F1 0.60 vs 0.585 for RMS (`7585dd89`) | WER, CER, punctuation | Clean studio audio; noisy data needed |
| EXP-F2 | Speech-driven endpointing gives earlier text and better finals than time-driven live chunks | vivos-50-concat, replay 1× real time, GPU | Fixed 10 s | Live strategy: endpoint / adaptive 10 s / fixed 10 s | Same session code, model, audio | endpoint: lower lag, ≥ quality | Endpoint WER **6.24%**, sentence F1 **0.763**, lag 0.46 s · adaptive 7.68% / 0.548 / 0.97 s · fixed 9.28% / 0.418 / 0.14 s (+ up to 10 s chunk fill); all kept up with real time (`23b9ca81`) | WER, sentence F1, finalization lag, first text, partial stability | Replay = simulated microphone; one run each |
| EXP-A | Engine comparison (Parakeet / Gemini / Transcribe) | same audio | Parakeet | Engine | Segmentation, reference | — | **BLOCKED** (no Gemini key, no AWS credentials) | — | — |
| EXP-G | Legacy comparison | — | Tri Duc Phase 1 | — | — | — | **BLOCKED** (STT source missing) | — | see TRIDUC_LEGACY_BASELINE.md |

Hypotheses confirmed / rejected: see `STT_QUALITY_RESEARCH.md` §3.

Next experiments (need data): record ≥ 1 h of consented classroom discussion (several speakers, accents), produce verified
references in Test Datasets, then repeat B1, E1 and F2 on it; add noisy samples for C1; with credentials run A and G.
