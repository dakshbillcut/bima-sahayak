"""B6 step 6: which denial grounds are disputed, and how often the policyholder wins.

From the deduplicated health awards (both files), excluding the 208 blocks
over 50,000 characters (book-split failures, see the datasheet). Per denial
ground: complaints mentioning it, complaints with a decided outcome, the
share decided for the policyholder (allowed or partly allowed; Wilson 95%),
settled and withdrawn shown separately, and three example award ids
(deterministic: smallest ids).

Caveats carried into every table: grounds are regex matches over the whole
award, so a ground is *mentioned*, not necessarily the one relied on; outcome
labels are rules, not people; an award can mention several grounds.

The ground -> term-flag mapping (for Track A's A3 screen) is a proposal by
Track B, written here, not measured.

    BIMA_DATA_ROOT=<data checkout> python scripts/b6_dispute_evidence.py
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
MAX_CHARS = 50_000
FOR_HOLDER = {"allowed", "partially_allowed"}
AGAINST = {"dismissed"}

#: Proposed mapping from denial grounds to the term flags of docs/TERM_LABELS.md.
GROUND_TO_FLAGS = {
    "pre_existing_disease": ["undefined_term"],     # what counts as "pre-existing"
    "non_disclosure": ["discretionary", "undefined_term"],   # "material fact"
    "waiting_period": ["hidden_limitation"],
    "policy_exclusion": ["ambiguous"],              # "directly or indirectly", scope
    "late_intimation": ["discretionary"],           # waiver at the insurer's discretion
    "late_submission": ["discretionary"],
    "not_medically_necessary": ["undefined_term", "discretionary"],
    "room_rent_proportionate": ["hidden_limitation", "ambiguous"],
    "sub_limit": ["hidden_limitation"],
    "non_payable_items": ["hidden_limitation"],
    "fraud_fabricated_documents": [],
    "policy_lapsed": [],
    "outside_scope": ["ambiguous"],
    "other": [],
}


def main() -> None:
    awards = []
    for name in ("awards.jsonl", "awards_recent.jsonl"):
        for line in (DATA / name).open(encoding="utf-8"):
            a = json.loads(line)
            if a.get("line") == "health" and int(a.get("n_chars") or 0) <= MAX_CHARS:
                awards.append(a)
    by = defaultdict(list)
    for a in awards:
        grounds = a.get("denial_grounds") or []
        if isinstance(grounds, str):
            grounds = json.loads(grounds)
        for g in set(grounds):
            by[g].append(a)
    rows = []
    for g, items in sorted(by.items(), key=lambda kv: -len(kv[1])):
        decided = [a for a in items if a["outcome"] in FOR_HOLDER | AGAINST]
        k = sum(a["outcome"] in FOR_HOLDER for a in decided)
        iv = wilson(k, len(decided)) if decided else None
        rows.append({
            "ground": g, "complaints": len(items), "decided": len(decided),
            "for_policyholder": k,
            "share_for_policyholder": round(k / len(decided), 4) if decided else None,
            "ci": [round(iv.lo, 4), round(iv.hi, 4)] if iv else None,
            "settled": sum(a["outcome"] == "settled" for a in items),
            "withdrawn": sum(a["outcome"] == "withdrawn" for a in items),
            "unknown": sum(a["outcome"] == "unknown" for a in items),
            "examples": sorted(a["award_id"] for a in decided)[:3],
            "term_flags_proposed": GROUND_TO_FLAGS.get(g, []),
        })
    all_decided = [a for a in awards if a["outcome"] in FOR_HOLDER | AGAINST]
    base = sum(a["outcome"] in FOR_HOLDER for a in all_decided)
    out = {"health_awards": len(awards), "excluded_over_chars": MAX_CHARS,
           "baseline_share_for_policyholder": round(base / len(all_decided), 4),
           "baseline_decided": len(all_decided), "grounds": rows,
           "caveats": ["grounds are regex mentions over the whole award, not the ground relied on",
                       "outcomes are rule-derived, no human labels",
                       "an award can mention several grounds; rows overlap",
                       "ground -> term-flag mapping is a proposal, not a measurement"]}
    write_json(ROOT / "results" / "b6_dispute_evidence.json", out, script=__file__,
               inputs=[DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    print(f"{len(awards)} health awards; baseline for policyholder "
          f"{out['baseline_share_for_policyholder']} of {len(all_decided)} decided")
    for r in rows:
        print(f"  {r['ground']:28} n={r['complaints']:5} decided={r['decided']:5} "
              f"for={r['share_for_policyholder']} {r['ci']}")


if __name__ == "__main__":
    main()
