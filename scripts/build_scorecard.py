"""W1: assemble the insurer scorecard from published data and our own corpus.

One card per insurer. Every figure carries its source and period; a figure no
one publishes is shown as "not published" with the source that says so.
Metrics are never combined into one rank.

Inputs (each optional; a missing one leaves its section marked unavailable):

    data/processed/awards*.jsonl        Ombudsman awards (our corpus)
    results/w1_disclosures.json         insurers' own public disclosures
                                        (scripts/extract_disclosures.py)
    results/v1_clarity.json             V1 clarity scores (Track A), if present

    python scripts/build_scorecard.py   -> results/w1_scorecard.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import load_awards, metrics  # noqa: E402
from bima.scorecard.names import match  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
AWARD_FILES = [DATA / "awards.jsonl", DATA / "awards_recent.jsonl"]
DISCLOSURES = ROOT / "results" / "w1_disclosures.json"
CLARITY = ROOT / "results" / "v1_clarity.json"

NOT_PUBLISHED = ("cashless_approval_time", "claim_rejection_reasons")


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def main() -> None:
    awards, dropped = load_awards(AWARD_FILES)
    award_part = metrics(awards)
    cards = {name: {"entity": name, "sector": c["sector"],
                    "successor_note": c["successor_note"],
                    "successor_verified": c["successor_verified"],
                    "ombudsman_awards": c["lines"],
                    "published": [], "clarity": None}
             for name, c in award_part["insurers"].items()}

    disclosures = _load(DISCLOSURES)
    not_published_source = None
    if disclosures:
        not_published_source = disclosures.get("not_published_source")
        for row in disclosures.get("values", []):
            ent = match(row.get("insurer_name") or row.get("insurer", "").replace("_", " "))
            if ent is None:
                continue
            card = cards.setdefault(ent.name, {
                "entity": ent.name, "sector": ent.sector,
                "successor_note": ent.successor_note,
                "successor_verified": ent.successor_verified,
                "ombudsman_awards": {}, "published": [], "clarity": None})
            card["published"].append(row)

    clarity = _load(CLARITY)
    if clarity:
        for name, value in (clarity.get("by_insurer") or {}).items():
            ent = match(name)
            if ent and ent.name in cards:
                cards[ent.name]["clarity"] = value

    for card in cards.values():
        card["not_published"] = {
            k: {"status": "not published by IRDAI or insurers",
                "source": not_published_source or "source not yet recorded"}
            for k in NOT_PUBLISHED}

    out = {
        "warning": award_part["warning"],
        "rules": ["Every figure shows its source and period.",
                  "Rates are shown with their volume and a 95% interval.",
                  "Metrics are not combined into a ranking."],
        "corpus": {"awards_after_text_dedup": len(awards), "duplicates_dropped": dropped,
                   "unmatched_by_line": award_part["unmatched_by_line"]},
        "sources_available": {"ombudsman_awards": True,
                              "insurer_disclosures": disclosures is not None,
                              "v1_clarity": clarity is not None},
        "insurers": dict(sorted(cards.items())),
    }
    write_json(ROOT / "results" / "w1_scorecard.json", out, script=__file__,
               inputs=[p for p in AWARD_FILES + [DISCLOSURES, CLARITY] if p.exists()])
    print(f"{len(cards)} insurers; awards {len(awards)} (dropped {dropped} duplicate texts); "
          f"unmatched {award_part['unmatched_by_line']}; disclosures "
          f"{'yes' if disclosures else 'no'}; clarity {'yes' if clarity else 'no'}")


if __name__ == "__main__":
    main()
