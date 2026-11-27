"""A5: how well the claim number is read from settlement letters (synthetic).

Every letter here is synthetic, from one generator's format. This measures
that the reader works on the product's own test letters and that it stays
silent when a letter has no claim number. It says nothing about real
insurers' layouts beyond the label variants in `tests/test_claim_number.py`.

Units are letters:

* **with a number**: the 200 A4 evaluation letters that are not repudiations
  (`scripts/eval_a4_claims.py`, seed 20261112), the demo letter and the test
  suite's `CORRECT`; the truth is the number the generator printed;
* **without one**: the same A4 letters with their "Claim No" line removed,
  and the test suite's `WRONGFUL`; the truth is "none".

A read value equal to the truth is a TP; a value read where there is none, or
a wrong value, is an FP (a wrong value is also an FN); a number present and
not read (not found or ambiguous) is an FN. Micro P/R/F1 from the pooled
counts, with a 95% percentile bootstrap over letters (1,000 resamples,
seed 20261127). There is one class, so micro is the only average.

    python scripts/eval_claim_number.py
"""
from __future__ import annotations

import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.claims.settlement import read_claim_number  # noqa: E402
from bima.runprov import write_json  # noqa: E402

OUT = ROOT / "results" / "a5_claim_number_eval.json"
SEED = 20261127
RESAMPLES = 1000


def prf(tp: int, fp: int, fn: int) -> dict:
    """Precision, recall and F1 from counts (never from rounded P and R).
    An empty denominator gives None, not 0 or 1."""
    p = tp / (tp + fp) if tp + fp else None
    r = tp / (tp + fn) if tp + fn else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1}


def score(truth: str | None, got) -> tuple[int, int, int]:
    """(tp, fp, fn) for one letter."""
    value = got.value if got.status == "found" else None
    if truth is None:
        return (0, int(value is not None), 0)
    if value is None:
        return (0, 0, 1)
    if value.upper() == truth.upper():
        return (1, 0, 0)
    return (0, 1, 1)


def bootstrap(rows: list[tuple[int, int, int]], seed: int = SEED,
              n: int = RESAMPLES) -> dict:
    """95% percentile intervals for P, R and F1, resampling letters."""
    rng = random.Random(seed)
    stats: dict[str, list[float]] = {"precision": [], "recall": [], "f1": []}
    for _ in range(n):
        sample = [rows[rng.randrange(len(rows))] for _ in rows]
        m = prf(*(sum(c) for c in zip(*sample, strict=True)))
        for k in stats:
            if m[k] is not None:
                stats[k].append(m[k])
    out = {}
    for k, v in stats.items():
        v.sort()
        out[k] = ([v[int(0.025 * len(v))], v[min(int(0.975 * len(v)), len(v) - 1)]]
                  if v else None)
    return out


def _wilson(k: int, n: int) -> list[float]:
    from bima.eval.stats import wilson
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def letters() -> list[dict]:
    import eval_a4_claims as a4

    sys.path.insert(0, str(ROOT))
    from tests.test_claim_audit import CORRECT, WRONGFUL

    out = []
    for case in a4.make_cases(random.Random(a4.SEED)):
        if not case["letter"]:
            continue
        truth = case["t"]["claim_id"]
        out.append({"id": f"{case['id']}+", "text": case["letter"], "truth": truth})
        stripped = re.sub(r"(?m)^Claim No:.*\n", "", case["letter"])
        out.append({"id": f"{case['id']}-", "text": stripped, "truth": None})
    demo = json.loads((ROOT / "prototype" / "claim_demo.json").read_text(encoding="utf-8"))
    out.append({"id": "demo", "text": demo["settlement_text"], "truth": "CL/2026/118822"})
    out.append({"id": "tests.CORRECT", "text": CORRECT, "truth": "CL/2026/118822"})
    out.append({"id": "tests.WRONGFUL", "text": WRONGFUL, "truth": None})
    return out


def main() -> None:
    rows, failures = [], []
    items = letters()
    for item in items:
        got = read_claim_number(item["text"])
        c = score(item["truth"], got)
        rows.append(c)
        if c != (1, 0, 0) and c != (0, 0, 0):
            failures.append({"id": item["id"], "truth": item["truth"],
                             "status": got.status, "value": got.value})
    totals = prf(*(sum(c) for c in zip(*rows, strict=True)))
    result = {
        "what": ("claim number read from synthetic settlement letters; one "
                 "generator's format plus three hand-written letters"),
        "letters": len(items),
        "with_number": sum(1 for i in items if i["truth"]),
        "without_number": sum(1 for i in items if not i["truth"]),
        "micro": totals,
        "ci95_bootstrap": bootstrap(rows),
        "bootstrap": {"unit": "letter", "resamples": RESAMPLES, "seed": SEED},
        # A perfect score makes every bootstrap resample perfect too, so the
        # percentile interval has no width. Wilson intervals on precision and
        # recall say how far below 1 the truth could still be.
        "wilson95": {
            "precision": _wilson(totals["tp"], totals["tp"] + totals["fp"]),
            "recall": _wilson(totals["tp"], totals["tp"] + totals["fn"]),
            "false_positive_rate_on_letters_without_a_number": _wilson(
                sum(c[1] for c, i in zip(rows, items, strict=True) if not i["truth"]),
                sum(1 for i in items if not i["truth"]))},
        "failures": failures,
        "synthetic": True,
    }
    write_json(OUT, result, script=__file__, seed=SEED)
    print(json.dumps({k: result[k] for k in ("letters", "micro", "ci95_bootstrap",
                                              "wilson95")},
                     indent=1))


if __name__ == "__main__":
    main()
