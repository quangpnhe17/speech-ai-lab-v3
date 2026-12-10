# Transcript Processing Design (V3) — `app/transcript/processing.py`

```
raw chunk outputs ─merge(concat|timestamp|overlap_align)→ merged raw ─(repair_boundaries)→ text ─paragraphs→ formatted
```

| Stored | File | Used for |
|---|---|---|
| Raw chunk outputs (+ cut reason) | `pipeline.json` / `runs.json raw_chunks` | Error analysis, debugging |
| Merged raw transcript | `transcript_raw.txt` | Unchanged engine words |
| Text (after optional repair) | `transcript.txt` | WER/CER (normalized WER identical to raw by construction) |
| Formatted (paragraphs) | `transcript_formatted.txt` | Reading |

* `overlap_align`: timestamp ownership + longest common token run inside the overlap (robust to CTC jitter).
* Repeats: overlap duplicates are removed only by alignment; a genuine repetition without overlap is kept (unit-tested).
* `repair_boundaries`: only at **forced** cuts with a gap < 0.35 s: remove the trailing `. ? ! …` of the left chunk and
  lowercase the first letter of the right chunk. Never adds/removes words. Measured: no benefit on VIVOS-50 joined.
* Paragraphs: break only where a sentence ends **and** the next word starts ≥ 1.5 s later (or > 6 sentences). Without word
  timestamps: groups of 6 sentences. No speaker attribution is claimed.
* Live: each final carries `raw_text`, `display_text`, `cut_reason`, `new_paragraph`; a repair of the previous final is
  sent as `prev_index`/`prev_display_text`. The UI renders running text (`NaturalTranscript.vue`); the per-chunk view is
  opt-in.
* Not implemented (deferred): filler/stutter removal (would need its own toggle and a verbatim-vs-readable evaluation),
  dedicated punctuation model, LLM formatting.
