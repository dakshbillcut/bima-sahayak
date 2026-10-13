"""Re-apply the outcome rules to the parsed corpus without re-parsing the PDFs.

``build_award_db.py`` extracts text from several hundred bundles, which takes
the better part of an hour. But the outcome rules only ever read ``full_text``,
which is already stored, so a ruleset change does not need the PDFs again.

**Dry run by default.** This rewrites labels on nearly ten thousand awards, and
every downstream experiment — B2's dataset, the A1 ground-truth subset, the B1
relevance proxy — reads them. A ruleset change is not obviously an improvement:
the useful question is not how many *new* labels it produces but how many
*existing* ones it silently overturns, so both are printed, every relabelling
is shown with the evidence the classifier used, and nothing is written until
``--write`` says so.

A relabelling is not automatically wrong. Of the eleven the measured pattern
additions produced, nine were corrections of labels that had been wrong. But
they have to be read, not counted.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.parsing.award_parser import classify_grounds, classify_outcome  # noqa: E402

JSONL = ROOT / "data" / "processed" / "awards.jsonl"
DB = ROOT / "data" / "processed" / "awards.duckdb"

ORDER = ("allowed", "partially_allowed", "dismissed", "settled",
         "withdrawn", "unknown")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true",
                    help="actually rewrite awards.jsonl and rebuild the database")
    ap.add_argument("--show", type=int, default=40,
                    help="how many relabellings to print with their evidence")
    args = ap.parse_args()

    rows = [json.loads(line) for line in JSONL.open(encoding="utf-8")]
    print(f"re-classifying {len(rows):,} awards from stored text\n")

    before = Counter(r["outcome"] for r in rows)
    transitions: Counter = Counter()
    relabelled: list[tuple[str, str, str, str]] = []

    for row in rows:
        outcome, evidence = classify_outcome(row["full_text"])
        old = row["outcome"]
        new = outcome.value
        if new != old:
            transitions[f"{old} -> {new}"] += 1
            if old != "unknown":
                relabelled.append((row.get("source_doc", "?"),
                                   row.get("case_no", "?"),
                                   f"{old} -> {new}", (evidence or "")[:170]))
        row["outcome"] = new
        row["outcome_evidence"] = evidence
        row["denial_grounds"] = [g.value for g in classify_grounds(row["full_text"])]

    after = Counter(r["outcome"] for r in rows)

    print(f"{'outcome':<20} {'before':>8} {'after':>8} {'delta':>8}")
    print("-" * 48)
    for key in ORDER:
        print(f"{key:<20} {before[key]:>8,} {after[key]:>8,} "
              f"{after[key] - before[key]:>+8,}")

    cov_before = 1 - before["unknown"] / len(rows)
    cov_after = 1 - after["unknown"] / len(rows)
    print(f"\ncoverage {cov_before:.1%} -> {cov_after:.1%} "
          f"({before['unknown'] - after['unknown']:+,} determined)")

    print("\ntransitions")
    print("-" * 48)
    for key, n in transitions.most_common():
        print(f"  {key:<34} {n:>6,}")

    regressions = sum(n for k, n in transitions.items() if k.endswith("-> unknown"))
    print(f"\n  lost a label entirely : {regressions}")
    print(f"  changed label         : {len(relabelled) - regressions}")

    if relabelled:
        print(f"\nrelabellings, with the evidence used (showing {args.show})")
        print("=" * 100)
        for doc, case, move, evidence in relabelled[: args.show]:
            print(f"\n  {move}   {doc} / {case}")
            print(f"    {' '.join(evidence.split())}")

    if not args.write:
        print("\nDRY RUN. Nothing written. Re-run with --write once the "
              "relabellings above have been read.")
        return

    backup = JSONL.with_suffix(".jsonl.bak")
    shutil.copy2(JSONL, backup)
    print(f"\nbacked up to {backup.name}")

    with JSONL.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows):,} awards to {JSONL.name}")

    import duckdb

    DB.unlink(missing_ok=True)
    con = duckdb.connect(str(DB))
    con.execute("CREATE TABLE awards AS SELECT * FROM "
                f"read_json_auto('{JSONL.as_posix()}')")
    n = con.execute("SELECT count(*) FROM awards").fetchone()[0]
    con.close()
    print(f"rebuilt {DB.name} with {n:,} rows")


if __name__ == "__main__":
    main()
