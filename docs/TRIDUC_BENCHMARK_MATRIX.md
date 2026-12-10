# Tri Duc Benchmark Matrix (experiment group G)

| Target | Engine | Segmentation | Merge | Status |
|---|---|---|---|---|
| Tri Duc Legacy Baseline (original) | Gemini (original model) | ~10 s fixed (per business description) | concat + previous transcript | **BLOCKED** — source missing |
| Reproduced Legacy Baseline | Gemini replacement model | as original | as original | **BLOCKED** — source + API key |
| Improved Gemini pipeline | same Gemini model | pause-driven (silence / Silero) | overlap_align, no previous-transcript prompt | **BLOCKED** — API key |
| Parakeet fixed 10 s | Parakeet CTC 0.6B vi | fixed 10 s | concat-equivalent (no overlap) | **VERIFIED** (VIVOS-long WER 11.58%) |
| Parakeet improved | Parakeet | silence / adaptive | overlap_align | **VERIFIED** (8.39% / 7.84%) |
| Amazon Transcribe | AWS | full (batch) / streaming | provider | **BLOCKED** — credentials |

Same audio, same reference, same normalization for every row; datasets: VIVOS-long, VIVOS-50 joined and (to collect) real
classroom discussions with a verified reference.
