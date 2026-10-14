"""Score the redactor against 50 independently labelled awards.

Sample: 50 awards drawn with seed 4114 from the deduplicated corpus, first
6,000 characters of each (``data/processed/redaction_eval/``, gitignored
because it holds personal data). Labels: five separate agents, ten awards
each, working from a written guideline without access to the redactor's code
or output. **Labelled by Claude, not by a human.**

Measures, over all 50 awards:

* **character precision**: of the characters redacted, the share inside a
  labelled span;
* **character recall**: of the labelled characters, the share redacted;
* **span recall**: a labelled span counts as caught when at least 80% of its
  characters are redacted, overall and by category;
* **leaked spans**: labelled spans under 80% redacted, counted by category
  (the text itself is never written out).

Two sets: ``dev`` (seed 4114; v1 was scored on it frozen, then v2 was tuned on
it) and ``test`` (seed 7272, a fresh 50 excluding the dev awards, labelled the
same way after v2 was frozen). ``--commit`` scores the redactor as it was at a
given commit, so every reported score can be regenerated.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/eval_redaction.py --set dev --commit cc6f355
    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/eval_redaction.py --set test
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import wilson  # noqa: E402

EVAL = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "redaction_eval"
CAUGHT = 0.8


def _ci(k: int, n: int) -> list[float] | None:
    lo_hi = wilson(k, n)
    return [round(lo_hi[0], 4), round(lo_hi[1], 4)] if lo_hi else None


def gold_spans(text: str, spans: list[dict]) -> list[tuple[int, int, str]]:
    """Every whole-word occurrence of each labelled string.

    Labellers list each distinct string once; its other occurrences are found
    here. Whole words only, so a labelled "Dhanya V" does not match inside a
    longer word (fixed from the labellers' notes, before any score was seen).
    """
    import re
    out = []
    for s in spans:
        needle = s["text"]
        if not needle:
            continue
        pre = r"(?<!\w)" if needle[0].isalnum() else ""
        post = r"(?!\w)" if needle[-1].isalnum() else ""
        for m in re.finditer(pre + re.escape(needle) + post, text):
            out.append((m.start(), m.end(), s["category"]))
    return out


def load_find(commit: str | None):
    """The redactor's ``find``, as checked in at ``commit`` (default: working tree)."""
    if not commit:
        from bima.privacy.redact import find
        return find, "working tree"
    import importlib.util
    import subprocess
    import tempfile
    src = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:src/bima/privacy/redact.py"],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    path = Path(tempfile.mkdtemp()) / "redact_at_commit.py"
    path.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("redact_at_commit", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.find, commit


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["dev", "test"], default="dev")
    ap.add_argument("--commit", default=None, help="score the redactor as at this commit")
    args = ap.parse_args()
    find, version = load_find(args.commit)
    prefix = "" if args.set == "dev" else "test_"
    records, gold = [], {}
    for b in range(5):
        records += json.loads((EVAL / f"{prefix}batch{b}.json").read_text(encoding="utf-8"))
        for g in json.loads((EVAL / f"{prefix}gold{b}.json").read_text(encoding="utf-8")):
            gold[g["award_id"]] = g["spans"]
    assert len(records) == 50 and len(gold) == 50, (len(records), len(gold))

    tp = fp = fn = 0
    by_cat, caught_cat, missing = Counter(), Counter(), 0
    for r in records:
        text = r["text"]
        g = gold_spans(text, gold[r["award_id"]])
        missing += sum(1 for s in gold[r["award_id"]] if s["text"] not in text)
        gold_chars = set()
        for s, e, _ in g:
            gold_chars.update(range(s, e))
        pred_chars = set()
        for sp in find(text, [r.get("complainant")]):
            pred_chars.update(range(sp.start, sp.end))
        tp += len(gold_chars & pred_chars)
        fp += len(pred_chars - gold_chars)
        fn += len(gold_chars - pred_chars)
        for s, e, cat in g:
            by_cat[cat] += 1
            if len(set(range(s, e)) & pred_chars) >= CAUGHT * (e - s):
                caught_cat[cat] += 1

    spans, caught = sum(by_cat.values()), sum(caught_cat.values())
    out = {
        "set": args.set, "redactor": version,
        "sample": {"awards": 50, "seed": 4114 if args.set == "dev" else 7272, "chars_per_award": 6000,
                   "labelled_by": "five Claude agents, blind to the redactor; not a human"},
        "char_precision": round(tp / (tp + fp), 4), "char_precision_ci": _ci(tp, tp + fp),
        "char_recall": round(tp / (tp + fn), 4), "char_recall_ci": _ci(tp, tp + fn),
        "span_recall": round(caught / spans, 4), "span_recall_ci": _ci(caught, spans),
        "labelled_occurrences": spans,
        "by_category": {c: {"occurrences": n, "caught": caught_cat[c],
                            "recall": round(caught_cat[c] / n, 4), "recall_ci": _ci(caught_cat[c], n)}
                        for c, n in sorted(by_cat.items())},
        "leaked_by_category": {c: by_cat[c] - caught_cat[c] for c in sorted(by_cat)},
        "labels_not_found_in_text": missing,
        "note": "character intervals treat characters as independent and are too narrow; "
                "span counts are clustered within awards",
    }
    name = f"redaction_eval_{args.set}_{(args.commit or 'worktree')[:7]}.json"
    write_json(ROOT / "results" / name, out, script=__file__)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
