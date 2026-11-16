"""B4 step 4: fixed-seed sample of LifeSpec fields for a precision check.

Draws 50 (document, field) pairs at random (seed 20261116) from the fields the
parser filled in ``data/processed/life_specs.jsonl`` (data checkout), and
writes each with its value, page and quote to ``results/life_field_sample.json``.
Judgements go in ``JUDGED`` below, one per id, with the reason, after reading
the quote against the value (and the source page when the quote is not
enough). The script then reports precision with a Wilson interval.

Judged by the Track B agent, not a person; the paper says so.

    BIMA_DATA_ROOT=<data checkout> python scripts/sample_life_fields.py
"""
from __future__ import annotations

import json
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SPECS = DATA / "data" / "processed" / "life_specs.jsonl"
OUT = ROOT / "results" / "life_field_sample.json"
SEED, N = 20261116, 50
FIELDS = ["individual", "linked", "participating", "plan_kind", "free_look_days",
          "grace_period_days", "surrender_after_years", "revival_years", "policy_loan"]
CHARGES = ["fund_management_pct_pa", "premium_allocation", "policy_administration",
           "mortality", "discontinuance"]
#: id -> (correct, reason). Filled after reading each quote.
JUDGED: dict[int, tuple[bool, str]] = {
    1: (False, "Section 45 ('called in question within three years ... date of revival') read as a revival period"),
    2: (True, 'non-participating, as printed'),
    3: (True, 'discontinuance charges stated'),
    4: (False, '15 days is the monthly-mode grace period; other modes have 30 (source read)'),
    5: (True, 'premium allocation charge stated'),
    6: (True, 'mortality charge stated'),
    7: (True, '30 days, as printed'),
    8: (True, 'major revival within three years'),
    9: (True, '15 days, as printed'),
    10: (True, 'individual, as printed'),
    11: (True, "'loan is available under the policy' (source read)"),
    12: (True, '30 days, as printed'),
    13: (True, 'policy administration charges stated'),
    14: (True, 'UIN class letter N: non-linked'),
    15: (True, 'savings, as printed'),
    16: (False, "Section 45 ('called in question within three years ... date of revival') read as a revival period"),
    17: (True, '30 days, as printed'),
    18: (True, 'unit linked non-participating'),
    19: (True, 'revival within five years'),
    20: (True, 'mortality charges stated'),
    21: (True, 'loan available (under one annuity option; source read)'),
    22: (True, 'non-participating, as printed'),
    23: (True, "'other': the phrase names no plan kind"),
    24: (True, 'pure risk: term'),
    25: (False, "Section 45 ('called in question within three years ... date of revival') read as a revival period"),
    26: (False, "recorded 30; the document gives 15 days, 30 only for distance marketing ('fifteen (15) days' was skipped)"),
    27: (True, "'other': the phrase names no plan kind"),
    28: (True, 'policy administration charge stated'),
    29: (True, '30 days, as printed'),
    30: (True, '30 days (source read)'),
    31: (True, "after one full year's premiums (source read)"),
    32: (False, "recorded a loan; the document says 'Policy Loan Not Applicable'"),
    33: (True, "'loan is not available'"),
    34: (False, "Section 45 ('called in question within three years ... date of revival') read as a revival period"),
    35: (True, 'non-participating, as printed'),
    36: (True, 'special surrender value after two full years'),
    37: (True, 'participating, as printed'),
    38: (True, "'other': no plan kind stated"),
    39: (True, '30 days'),
    40: (True, 'savings, as printed'),
    41: (True, '30 days'),
    42: (True, 'non-linked, as printed'),
    43: (True, '15 days, as printed'),
    44: (True, 'discontinuance charges stated'),
    45: (True, "'Linked Insurance product'"),
    46: (True, 'discontinued policy revivable within three years'),
    47: (True, 'premium allocation charge stated'),
    48: (True, '30 days, as printed'),
    49: (True, 'group, as printed'),
    50: (True, 'non-linked, as printed'),
}


def main() -> None:
    pool = []
    with SPECS.open(encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            for f in FIELDS:
                if d[f]["evidence"]:
                    pool.append((d, f, d[f]))
            for f in CHARGES:
                if d["charges"][f]["evidence"]:
                    pool.append((d, f"charges.{f}", d["charges"][f]))
    random.Random(SEED).shuffle(pool)
    items = []
    for i, (d, f, field) in enumerate(pool[:N], 1):
        ev = field["evidence"][0]
        items.append({"id": i, "file": d["file"], "uin": d["uin"], "field": f,
                      "value": field["value"], "page": ev["page"], "quote": ev["quote"],
                      "correct": JUDGED.get(i, (None, ""))[0], "why": JUDGED.get(i, (None, ""))[1]})
    # The verdicts belong to the items they were made on. After a parser change
    # the same seed draws other items; never pin old verdicts on them.
    if OUT.exists():
        before = json.loads(OUT.read_text(encoding="utf-8"))["items"]
        key = [(x["file"], x["field"], x["value"]) for x in items]
        if [(x["file"], x["field"], x["value"]) for x in before] != key:
            print("The specs changed since the judged sample was drawn; the judged record "
                  f"{OUT.name} is kept as it is. Draw a new sample with a new seed.")
            return
    judged = [x for x in items if x["correct"] is not None]
    k = sum(x["correct"] for x in judged)
    iv = wilson(k, len(judged)) if judged else None
    out = {"seed": SEED, "n": len(items), "pool": len(pool), "judged": len(judged),
           "correct": k, "precision": round(k / len(judged), 4) if judged else None,
           "wilson95": [round(iv.lo, 3), round(iv.hi, 3)] if iv else None,
           "judged_by": "Track B agent against the quote and source page (not a person)",
           "items": items}
    write_json(OUT, out, script=__file__)
    print({k: v for k, v in out.items() if k != "items"})


if __name__ == "__main__":
    main()
