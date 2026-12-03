"""Text normalisation, word error rate and near-duplicate measures for the voice-adaptation study.

Pre-registered in ``docs/VOICE_ADAPT.md``. Three uses:

* ``wer_text``: the text both reference and hypothesis go through before word
  error rate is counted (numbers as digits, case, punctuation, Hindi nukta and
  chandrabindu, whitespace).
* ``word_errors``: substitutions + deletions + insertions (Levenshtein over
  words), so WER = sum(errors) / sum(reference words).
* ``char_jaccard``, ``token_jaccard``, ``shares_word_ngram``: how close a
  candidate training sentence is to a test script; ``too_close`` applies the
  pre-registered thresholds.
"""
from __future__ import annotations

import unicodedata

from .numwords import normalise_numbers

#: Pre-registered exclusion thresholds (docs/VOICE_ADAPT.md, section 4).
CHAR_N = 4
CHAR_JACCARD_MAX = 0.45
TOKEN_JACCARD_MAX = 0.50
SHARED_WORD_NGRAM = 5


def wer_text(text: str) -> str:
    """Normalise for scoring: digits, casefold, no punctuation, no nukta."""
    t = normalise_numbers(text or "")
    t = unicodedata.normalize("NFC", t).casefold()
    t = t.replace("़", "").replace("ँ", "ं")   # nukta; chandrabindu -> anusvara
    out = []
    for ch in t:
        cat = unicodedata.category(ch)
        if cat[0] in ("P", "S") or ch in "।॥":
            out.append(" ")
        else:
            out.append(ch)
    return " ".join("".join(out).split())


def words(text: str) -> list[str]:
    return wer_text(text).split()


def word_errors(ref: list[str], hyp: list[str]) -> int:
    """Minimum substitutions + deletions + insertions turning `ref` into `hyp`."""
    prev = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        cur = [i] + [0] * len(hyp)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return prev[-1]


def char_errors(ref: str, hyp: str) -> int:
    """Character-level edit distance on the normalised texts (spaces count)."""
    return word_errors(list(ref), list(hyp))


def char_ngrams(text: str, n: int = CHAR_N) -> set[str]:
    t = f" {wer_text(text)} "
    return {t[i:i + n] for i in range(max(1, len(t) - n + 1))}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def char_jaccard(a: str, b: str, n: int = CHAR_N) -> float:
    return jaccard(char_ngrams(a, n), char_ngrams(b, n))


def token_jaccard(a: str, b: str) -> float:
    return jaccard(set(words(a)), set(words(b)))


def shares_word_ngram(a: str, b: str, n: int = SHARED_WORD_NGRAM) -> bool:
    wa, wb = words(a), words(b)
    grams = {tuple(wa[i:i + n]) for i in range(len(wa) - n + 1)}
    return any(tuple(wb[i:i + n]) in grams for i in range(len(wb) - n + 1))


def closeness(candidate: str, script: str) -> dict:
    return {"char_jaccard": char_jaccard(candidate, script),
            "token_jaccard": token_jaccard(candidate, script),
            "shared_5gram": shares_word_ngram(candidate, script)}


def too_close(candidate: str, scripts: list[str]) -> tuple[bool, dict]:
    """True when the candidate is above any threshold against any test script.

    Returns the worst (max) values over the scripts as well, for the record.
    """
    worst = {"char_jaccard": 0.0, "token_jaccard": 0.0, "shared_5gram": False,
             "closest_script": ""}
    hit = False
    for s in scripts:
        c = closeness(candidate, s)
        if c["char_jaccard"] > worst["char_jaccard"]:
            worst["char_jaccard"] = c["char_jaccard"]
            worst["closest_script"] = s
        worst["token_jaccard"] = max(worst["token_jaccard"], c["token_jaccard"])
        worst["shared_5gram"] = worst["shared_5gram"] or c["shared_5gram"]
        if (c["char_jaccard"] >= CHAR_JACCARD_MAX or c["token_jaccard"] >= TOKEN_JACCARD_MAX
                or c["shared_5gram"]):
            hit = True
    return hit, worst
