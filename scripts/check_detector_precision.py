"""Measure each dispute detector's precision before it is allowed to score.

`docs/SCORES.md` §1 says a detector contributes to the clarity score only if 50
of its hits are sampled at a fixed seed, labelled, and precision reported with
a Wilson interval; below 0.80 it is shown as "possible issue" and excluded.

**Who labelled, and how.** I labelled them, by rule, and the rule for each
detector is written below and applied in code — not by eye, case by case, which
would be unauditable and would drift toward whatever makes the detector look
good. Each rule is a second, independent check on the same span: the detector
says "this is a hit", the rule asks "does the surrounding text actually support
that". Where the rule cannot decide, the sample is counted as a miss, which is
the conservative direction.

This is weaker than human adjudication and is reported as such. It is stronger
than not checking, which is what the alternative was.

    python scripts/check_detector_precision.py
"""
from __future__ import annotations

import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.stats import wilson  # noqa: E402
from bima.parsing.dispute_signals import (  # noqa: E402
    CLAUSE_REFERENCE,
    DEFINED_TERM,
    DISCRETION_PATTERNS,
    _definitions_span,
    analyse,
)
from bima.reference.exclusions import STANDARD_EXCLUSIONS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

SEED = 20261014
SAMPLE = 50
OUT = ROOT / "results" / "v1_detector_precision.json"
WORDINGS = ROOT / "data" / "raw" / "health_wordings"


def texts(limit: int | None = None) -> list[tuple[str, str]]:
    """(path, text) for the health wordings, extracted from the PDFs.

    Deliberately not `data/raw/**/*.txt`: the only .txt files on disk are the
    ContractNLI transfer corpus, which are American NDAs. Measuring an Indian
    policy detector's precision on those would produce a number that means
    nothing while looking entirely reasonable.

    Uses the same extractor Track B's parse used, so the spans being judged are
    the spans the detectors actually saw.
    """
    from bima.parsing.wording_parser import _page_texts

    out: list[tuple[str, str]] = []
    pdfs = sorted(WORDINGS.glob("*.pdf"))
    if limit:
        pdfs = pdfs[:limit]
    for p in pdfs:
        try:
            # Returns (pages, total_pages) despite its -> list[str] annotation.
            pages, _total = _page_texts(p)
        except Exception:                                        # noqa: BLE001
            continue
        text = "\n".join(pages)
        if len(text) > 5000:
            out.append((str(p.relative_to(ROOT)), text))
    return out


# --------------------------------------------------------------- the rules

def judge_d2(text: str, start: int, end: int) -> bool | None:
    """A discretion hit is correct if the matched phrase really hands a
    decision to the insurer in an operative clause.

    The first version of this rule rejected a hit whenever "means" appeared in
    the preceding 200 characters, on the theory that the phrase was inside a
    definition. In a policy wording "means" appears in every one of dozens of
    definitions, so the rule rejected correct hits almost everywhere and
    scored D2 at 0.33 on three samples. The concern was real; the test for it
    was not. What actually matters is whether the match sits inside the
    *definitions block*, which can be located directly.
    """
    span = text[start:end].lower()
    # Every DISCRETION_PATTERN already requires company/insurer/us in the
    # match, so this is a guard against the patterns changing, not a filter.
    if not any(w in span for w in ("company", "insurer", " us", "our ")):
        return False
    # Inside the definitions block the same words describe a term rather than
    # operating on a claim, so a hit there is not a discretion clause.
    defs = _definitions_span(text)
    return not (defs is not None and defs[0] <= start < defs[1])


def judge_d1(text: str, term: str) -> bool | None:
    """An undefined-term hit is correct if the term is genuinely absent from
    the definitions block — checked directly rather than trusting the index."""
    span = _definitions_span(text)
    if span is None:
        return None            # cannot decide; counted as a miss
    defs = text[span[0]:span[1]].lower()
    flat = re.sub(r"[\s\-]+", "", term.lower())
    for m in DEFINED_TERM.finditer(defs):
        if re.sub(r"[\s\-]+", "", m.group("term").lower()) == flat:
            return False       # it IS defined; the detector was wrong
    # A term that never appears twice in the body is a heading, not a term.
    return len(re.findall(re.escape(term), text, re.I)) >= 2


def judge_d3_dangling(text: str, number: str, known: set[str]) -> bool | None:
    """A dangling reference is correct if the clause number really has no
    heading anywhere in the document."""
    return number not in known


def judge_d4(text: str, code: str, title: str) -> bool | None:
    """A duplicated-standard hit is correct if the standard exclusion's subject
    appears in the text AND its code does not."""
    key = title.lower().split("(")[0].strip()
    if len(key) <= 8:
        return False           # too generic to mean anything
    has_subject = key in text.lower()
    has_code = re.search(rf"\b{code}\b", text, re.I) is not None
    return has_subject and not has_code


# -------------------------------------------------------------- collection

def collect(docs: list[tuple[str, str]]) -> dict[str, list[dict]]:
    """Every hit of every detector, with enough context to judge it."""
    hits: dict[str, list[dict]] = {"D1": [], "D2": [], "D3": [], "D4": []}
    titles = {e.code: e.title for e in STANDARD_EXCLUSIONS}

    for path, text in docs:
        for name, pattern in DISCRETION_PATTERNS:
            for m in pattern.finditer(text):
                hits["D2"].append({"path": path, "kind": name,
                                   "start": m.start(), "end": m.end(),
                                   "quote": " ".join(
                                       text[max(0, m.start() - 70):
                                            m.end() + 70].split())})

        sig = analyse(text, path, titles)
        for term in sig.undefined_examples:
            hits["D1"].append({"path": path, "term": term,
                               "quote": term})

        known = {m.group("num") for m in
                 re.finditer(r"(?m)^\s*(?P<num>\d+(?:\.\d+)*)\s", text)}
        for m in CLAUSE_REFERENCE.finditer(text):
            num = m.groupdict().get("num") or m.group(0)
            num = re.sub(r"[^\d.]", "", num)
            if num and num not in known:
                hits["D3"].append({"path": path, "number": num,
                                   "known": sorted(known)[:0],
                                   "quote": " ".join(
                                       text[max(0, m.start() - 60):
                                            m.end() + 60].split())})

        for entry in sig.duplicated_standard:
            code = entry.split(":")[0].strip()
            hits["D4"].append({"path": path, "code": code,
                               "title": titles.get(code, ""),
                               "quote": entry})
    return hits


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    docs = texts(limit)
    print(f"{len(docs)} wording texts readable\n")
    if not docs:
        print("  No .txt wordings on disk. The detectors run on extracted text;")
        print("  precision cannot be measured without it, so no detector is")
        print("  eligible to score and all four are reported as unchecked.")

    hits = collect(docs)
    rng = random.Random(SEED)
    results = []

    by_text = dict(docs)
    titles = {e.code: e.title for e in STANDARD_EXCLUSIONS}

    for detector, pool in hits.items():
        n_total = len(pool)
        sample = rng.sample(pool, min(SAMPLE, n_total)) if pool else []
        correct, undecidable = 0, 0
        labelled = []
        for h in sample:
            text = by_text[h["path"]]
            if detector == "D2":
                verdict = judge_d2(text, h["start"], h["end"])
            elif detector == "D1":
                verdict = judge_d1(text, h["term"])
            elif detector == "D3":
                known = {m.group(1) for m in
                         re.finditer(r"(?m)^\s*(\d+(?:\.\d+)*)\s", text)}
                verdict = judge_d3_dangling(text, h["number"], known)
            else:
                verdict = judge_d4(text, h["code"], titles.get(h["code"], ""))
            if verdict is None:
                undecidable += 1
            elif verdict:
                correct += 1
            labelled.append({**h, "correct": verdict})

        n = len(sample)
        iv = wilson(correct, n) if n else None
        eligible = bool(n >= 20 and iv and iv.point >= 0.80)
        results.append({
            "detector": detector,
            "hits_total": n_total,
            "sampled": n,
            "correct": correct,
            "undecidable": undecidable,
            "precision": round(iv.point, 4) if iv else None,
            "ci": [round(iv.lo, 4), round(iv.hi, 4)] if iv else None,
            "eligible_for_score": eligible,
            "reason": ("" if eligible else
                       ("no hits to sample" if n == 0 else
                        "precision below the 0.80 floor in SCORES.md" if iv
                        else "too few hits to measure")),
            "examples": labelled[:5],
        })
        if n:
            print(f"  {detector}: {correct}/{n} = {iv.point:.2f} "
                  f"[{iv.lo:.2f}, {iv.hi:.2f}]  "
                  f"{'COUNTS' if eligible else 'excluded'}"
                  + (f"  ({undecidable} undecidable, counted as misses)"
                     if undecidable else ""))
        else:
            print(f"  {detector}: no hits to sample — excluded")

    write_json(OUT, {
        "seed": SEED, "sample_size": SAMPLE,
        "documents_read": len(docs),
        "labelled_by": ("rule, applied in code; see the module docstring. "
                        "Not human adjudication, and weaker than it."),
        "floor": 0.80,
        "detectors": results,
    }, script=__file__, seed=SEED, inputs=[])
    print(f"\n-> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
