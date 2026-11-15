"""Fixed-seed sample of parsed exclusion quotes, for reading against the reference titles.

Prints n quotes (default 40, seed 20261116) drawn from every standard
exclusion in the parsed health specs, with the code's reference title, so a
reader can mark each one: does the quote belong to this code, and does it
stop before the next exclusion starts? The judgements go in
reports/B_parser_fixes_nov.md.

    python scripts/sample_exclusion_quotes.py [--n 40] [--seed 20261116]
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "data" / "policy_specs" / "wordings"
REF = ROOT / "data" / "reference" / "irdai_standard_exclusions.csv"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261116)
    args = ap.parse_args()
    titles = {r["code"]: r["title"] for r in csv.DictReader(REF.open(encoding="utf-8"))}
    pool = []
    for path in sorted(SPECS.glob("*.json")):
        spec = json.loads(path.read_text(encoding="utf-8"))
        for e, ev in zip(spec["exclusions"]["value"], spec["exclusions"]["evidence"],
                         strict=True):
            pool.append((path.name, e["code"], e["permanent"], ev["page"], e["text"]))
    rng = random.Random(args.seed)
    for i, (name, code, permanent, page, text) in enumerate(rng.sample(pool, args.n), 1):
        print(f"#{i:02d} {code} ({titles.get(code, '?')}) permanent={permanent} p.{page} {name[:60]}")
        print(f"     {text}\n")
    print(f"pool: {len(pool)} exclusions in {len(list(SPECS.glob('*.json')))} specs")


if __name__ == "__main__":
    main()
