"""WER / CER evaluation for Vietnamese.

Normalization (documented in docs/BENCHMARK_PLAN.md):
  * Unicode NFC for both reference and hypothesis (Vietnamese diacritics can be precomposed or
    decomposed; NFC makes them comparable). Diacritics are NEVER removed.
  * ``strict``: NFC + whitespace collapse only. Case and punctuation count as errors
    (punctuation marks are split off as separate tokens).
  * ``normalized``: NFC + lowercase + punctuation removed + whitespace collapse.
Tokenization: whitespace split. Vietnamese is written with spaces between syllables, so a "word"
token here is one syllable (the standard convention for Vietnamese WER, e.g. VIVOS/VLSP).
CER: computed over characters of the normalized string with spaces kept as characters.
"""
from __future__ import annotations

import re
import unicodedata

import jiwer

def _jiwer_version() -> str:
    from importlib.metadata import version
    try:
        return version("jiwer")
    except Exception:  # noqa: BLE001
        return "?"


PUNCT_CHARS = ".,!?;:…\"'“”‘’()[]{}«»-–—/\\"
_PUNCT_RE = re.compile(r"[\.,!\?;:…\"'“”‘’\(\)\[\]\{\}«»/\\]|(?<!\w)[-–—]|[-–—](?!\w)")
_WS_RE = re.compile(r"\s+")
METHOD = ("Unicode NFC; whitespace tokenization (1 token = 1 Vietnamese syllable); "
          "strict = case+punctuation significant (punctuation split as tokens); "
          "normalized = lowercase, punctuation removed; diacritics always preserved; jiwer " + _jiwer_version())


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def normalize_text(s: str, mode: str = "normalized") -> str:
    s = nfc(s)
    if mode == "strict":
        s = re.sub(r"([\.,!\?;:…\"“”\(\)])", r" \1 ", s)
    else:
        s = s.lower()
        s = _PUNCT_RE.sub(" ", s)
    return _WS_RE.sub(" ", s).strip()


def punctuation_tokens(s: str) -> list[str]:
    return [c for c in nfc(s) if c in ".,!?;:…"]


def evaluate(reference: str, hypothesis: str, mode: str = "normalized") -> dict:
    ref = normalize_text(reference, mode)
    hyp = normalize_text(hypothesis, mode)
    if not ref:
        return {"available": False, "reason": "empty reference transcript"}
    w = jiwer.process_words(ref, hyp if hyp else "")
    c = jiwer.process_characters(ref, hyp if hyp else "")
    n_ref = w.hits + w.substitutions + w.deletions
    out = {
        "available": True, "mode": mode,
        "wer": round(w.wer, 4), "cer": round(c.cer, 4),
        "substitutions": w.substitutions, "deletions": w.deletions, "insertions": w.insertions, "hits": w.hits,
        "ref_words": n_ref, "hyp_words": len(hyp.split()) if hyp else 0,
        "char_substitutions": c.substitutions, "char_deletions": c.deletions, "char_insertions": c.insertions,
        # completeness: share of reference words that were recognised (not deleted)
        "completeness": round((n_ref - w.deletions) / n_ref, 4) if n_ref else None,
    }
    return out


def punctuation_metrics(reference: str, hypothesis: str) -> dict:
    """Punctuation accuracy only makes sense if the reference itself is punctuated."""
    ref_p = punctuation_tokens(reference)
    if not ref_p:
        return {"available": False, "reason": "reference has no punctuation (e.g. VIVOS-style references)"}
    hyp_p = punctuation_tokens(hypothesis)
    m = jiwer.process_words(" ".join(ref_p), " ".join(hyp_p) if hyp_p else "")
    precision = m.hits / len(hyp_p) if hyp_p else 0.0
    recall = m.hits / len(ref_p)
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"available": True, "ref_marks": len(ref_p), "hyp_marks": len(hyp_p), "precision": round(precision, 4),
            "recall": round(recall, 4), "f1": round(f1, 4),
            "method": "sequence alignment of punctuation marks only (position-agnostic proxy)"}


def full_evaluation(reference: str | None, hypothesis: str) -> dict:
    if not reference or not reference.strip():
        return {"available": False, "reason": "No reference transcript provided - WER/CER cannot be computed. "
                                              "Model outputs are never used as ground truth.", "method": METHOD}
    return {"available": True, "method": METHOD, "evaluation_version": EVAL_VERSION,
            "normalized": evaluate(reference, hypothesis, "normalized"),
            "strict": evaluate(reference, hypothesis, "strict"),
            "punctuation": punctuation_metrics(reference, hypothesis),
            "punctuation_aligned": punctuation_aligned(reference, hypothesis),
            "repeated_ngrams": len(repeated_ngrams(hypothesis, reference))}


EVAL_VERSION = "v3.0"
_SENT_END = set(".?!…")
_MARKS = ".,?!…;:"


def _tokens_with_marks(s: str) -> list[tuple[str, str]]:
    """Split into (normalized word, punctuation attached after it). Words are normalized like 'normalized'."""
    out: list[tuple[str, str]] = []
    for raw in nfc(s).split():
        trail = ""
        while raw and raw[-1] in _MARKS + "\"'”’)]":
            if raw[-1] in _MARKS:
                trail = raw[-1] + trail
            raw = raw[:-1]
        w = normalize_text(raw)
        if w:
            for part in w.split()[:-1]:
                out.append((part, ""))
            out.append((w.split()[-1], trail))
        elif trail and out:  # stand-alone punctuation token
            out[-1] = (out[-1][0], out[-1][1] + trail)
    return out


def punctuation_aligned(reference: str, hypothesis: str) -> dict:
    """Punctuation and sentence-boundary P/R/F1 on ALIGNED words.

    Reference and hypothesis words are aligned (jiwer, normalized words). For every aligned pair (hit or
    substitution) the mark after the reference word is compared with the mark after the hypothesis word.
    Classes: sentence boundary (. ? ! …), comma. Marks after inserted/deleted words are not scored (counted
    separately). Requires a punctuated reference; otherwise 'available: false'.
    """
    rt = _tokens_with_marks(reference)
    ht = _tokens_with_marks(hypothesis)
    if not any(m for _, m in rt):
        return {"available": False, "reason": "reference has no punctuation"}
    if not rt:
        return {"available": False, "reason": "empty reference"}
    out = jiwer.process_words(" ".join(w for w, _ in rt), " ".join(w for w, _ in ht) or "")
    stats = {k: {"tp": 0, "fp": 0, "fn": 0} for k in ("sentence", "comma")}
    unscored = 0

    def cls(m: str) -> str | None:
        if any(c in _SENT_END for c in m):
            return "sentence"
        if "," in m:
            return "comma"
        return None

    for ch in out.alignments[0]:
        if ch.type in ("equal", "substitute"):
            for k in range(ch.ref_end_idx - ch.ref_start_idx):
                rc, hc = cls(rt[ch.ref_start_idx + k][1]), cls(ht[ch.hyp_start_idx + k][1])
                for name in stats:
                    if rc == name and hc == name:
                        stats[name]["tp"] += 1
                    elif rc == name:
                        stats[name]["fn"] += 1
                    elif hc == name:
                        stats[name]["fp"] += 1
        else:
            unscored += 1
    res: dict = {"available": True, "method": "marks after aligned words (hit/substitution); classes sentence "
                 "(. ? ! …) and comma", "unscored_alignment_chunks": unscored}
    for name, s in stats.items():
        p = s["tp"] / (s["tp"] + s["fp"]) if s["tp"] + s["fp"] else None
        r = s["tp"] / (s["tp"] + s["fn"]) if s["tp"] + s["fn"] else None
        f = 2 * p * r / (p + r) if p and r else (0.0 if p is not None and r is not None else None)
        res[name] = {**s, "precision": round(p, 4) if p is not None else None,
                     "recall": round(r, 4) if r is not None else None, "f1": round(f, 4) if f is not None else None}
    return res


def repeated_ngrams(hypothesis: str, reference: str | None = None, max_n: int = 4) -> list[dict]:
    """Immediately repeated n-grams in the hypothesis ("a b a b"). If the same repetition occurs in the
    reference it is genuine speech (not flagged). Candidates for overlap/retry duplication, need review."""
    hw = normalize_text(hypothesis).split()
    ref_norm = " " + normalize_text(reference or "") + " "
    found: list[dict] = []
    i = 0
    while i < len(hw):
        hit = None
        for n in range(max_n, 0, -1):
            if i + 2 * n <= len(hw) and hw[i:i + n] == hw[i + n:i + 2 * n]:
                phrase = " ".join(hw[i:i + n])
                if n == 1 and len(phrase) <= 1:
                    continue
                if reference and f" {phrase} {phrase} " in ref_norm:
                    continue
                hit = {"position": i, "n": n, "text": phrase}
                break
        if hit:
            found.append(hit)
            i += 2 * hit["n"]
        else:
            i += 1
    return found


def error_analysis(reference: str, hypothesis: str, max_items: int = 40) -> dict:
    """Aligned error listing for the UI: substitutions (ref -> hyp), deletions (missing), insertions (extra),
    long insertion runs (>= 3 words; hallucination CANDIDATES for manual review, not a verdict) and repeats."""
    ref = normalize_text(reference)
    hyp = normalize_text(hypothesis)
    if not ref:
        return {"available": False, "reason": "empty reference"}
    out = jiwer.process_words(ref, hyp or "")
    r, h = out.references[0], out.hypotheses[0]
    ops, subs, dels, ins, runs = [], [], [], [], []
    for ch in out.alignments[0]:
        rs, hs = " ".join(r[ch.ref_start_idx:ch.ref_end_idx]), " ".join(h[ch.hyp_start_idx:ch.hyp_end_idx])
        ops.append({"type": ch.type, "ref": rs, "hyp": hs, "ref_pos": ch.ref_start_idx})
        if ch.type == "substitute":
            subs.append({"ref": rs, "hyp": hs, "ref_pos": ch.ref_start_idx})
        elif ch.type == "delete":
            dels.append({"ref": rs, "ref_pos": ch.ref_start_idx, "words": ch.ref_end_idx - ch.ref_start_idx})
        elif ch.type == "insert":
            n = ch.hyp_end_idx - ch.hyp_start_idx
            ins.append({"hyp": hs, "after_ref_pos": ch.ref_start_idx, "words": n})
            if n >= 3:
                runs.append({"hyp": hs, "after_ref_pos": ch.ref_start_idx, "words": n})
    nref = len(r)
    # position of deletions: beginning / end of the recording are common loss points
    edge = max(1, nref // 10)
    del_words = sum(d["words"] for d in dels)
    return {
        "available": True, "evaluation_version": EVAL_VERSION, "ops": ops,
        "substitutions": subs[:max_items], "deletions": dels[:max_items], "insertions": ins[:max_items],
        "counts": {"substituted_words": sum(len(s["ref"].split()) for s in subs), "deleted_words": del_words,
                   "inserted_words": sum(i["words"] for i in ins), "ref_words": nref},
        "deletions_at_edges": {"first_10pct": sum(d["words"] for d in dels if d["ref_pos"] < edge),
                               "last_10pct": sum(d["words"] for d in dels if d["ref_pos"] >= nref - edge)},
        "long_deletion_runs": [d for d in dels if d["words"] >= 3][:max_items],
        "insertion_runs_for_review": runs[:max_items],
        "repeated_ngrams": repeated_ngrams(hypothesis, reference),
        "note": "Long insertion runs are hallucination CANDIDATES; confirm by listening. Repeats that also occur "
                "in the reference are treated as genuine speech.",
    }


def alignment_html_safe(reference: str, hypothesis: str) -> list[dict]:
    """Word-level alignment ops for the side-by-side diff view."""
    ref = normalize_text(reference)
    hyp = normalize_text(hypothesis)
    if not ref:
        return []
    out = jiwer.process_words(ref, hyp or "")
    r, h = out.references[0], out.hypotheses[0]
    ops = []
    for chunk in out.alignments[0]:
        ops.append({"type": chunk.type, "ref": " ".join(r[chunk.ref_start_idx:chunk.ref_end_idx]),
                    "hyp": " ".join(h[chunk.hyp_start_idx:chunk.hyp_end_idx])})
    return ops
