"""Run the CIS parser over the real health CIS corpus and report what it gets.

This is the A2 regex/layout baseline measured on real documents rather than on
fixtures. The number that matters is not "does it work" but *how much of
PolicySpec it fills*, because that is the bar the LLM and VLM arms of the
extraction ladder have to beat.

A baseline that fills 80% of fields makes the ladder uninteresting; one that
fills 20% makes it the whole paper. Either way we need the real number before
building the rest of A2.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.download import safe_name  # noqa: E402
from bima.parsing.cis_parser import read_cis, to_policy_spec  # noqa: E402

CLASSIFIED = ROOT / "data" / "manifests" / "cis_classified.csv"
CIS_DIR = ROOT / "data" / "raw" / "cis"
# Deliberately NOT under data/gold/. These are unverified machine output, and
# data/gold/ is reserved for hand-checked ground truth. Mixing them would let
# the baseline's own predictions be scored as if they were the answer key.
OUT_DIR = ROOT / "data" / "processed" / "cis_extracted"

#: Product-rule fields, which a CIS can state. This is what the extractor is
#: actually scored on.
RULE_FIELDS = [
    "co_pay", "room_rent.normal_room", "room_rent.icu",
    "room_rent.proportionate_deduction_applies",
    "pre_hospitalisation_days", "post_hospitalisation_days",
    "day_care_covered", "ayush_covered",
]

#: Per-customer fields. A CIS is a product template and mostly says "refer to
#: your policy schedule" for these, so a low rate here is the document's
#: nature, not the parser's failure.
INSTANCE_FIELDS = ["sum_insured", "deductible"]

TRACKED = RULE_FIELDS + INSTANCE_FIELDS


def field_present(spec, dotted: str) -> bool:
    obj = spec
    for part in dotted.split("."):
        obj = getattr(obj, part)
    return obj is not None and not obj.is_missing


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    rows = [r for r in csv.DictReader(CLASSIFIED.open(encoding="utf-8"))
            if r["verdict"] == "health"]
    print(f"{len(rows)} health CIS to parse\n")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    filled = Counter()
    completeness: list[float] = []
    rule_scores: list[float] = []
    executable = 0
    no_tables = 0
    parsed = 0
    uins: set[str] = set()

    for row in rows:
        path = CIS_DIR / safe_name(row["url"])
        if not path.exists():
            continue
        try:
            cis = read_cis(path)
            spec = to_policy_spec(cis, insurer=row["insurer"])
        except Exception as err:  # noqa: BLE001 - one bad PDF must not stop the run
            print(f"  ERROR {path.name[:52]}: {type(err).__name__}: {err}")
            continue

        parsed += 1
        if any("no tables recovered" in w for w in cis.warnings):
            no_tables += 1
        if spec.uin:
            uins.add(spec.uin)
        for name in TRACKED:
            if field_present(spec, name):
                filled[name] += 1
        completeness.append(spec.completeness)
        rule_scores.append(spec.rule_completeness)
        executable += int(spec.is_executable)

        (OUT_DIR / f"{row['insurer']}__{path.stem[:60]}.json").write_text(
            spec.model_dump_json(indent=2), encoding="utf-8"
        )

    if not parsed:
        print("nothing parsed")
        return

    print(f"parsed {parsed} documents\n")
    print(f"{'PolicySpec field':<44} {'filled':>7} {'rate':>7}")
    print("-" * 62)
    print("  PRODUCT RULES  (the CIS can state these)")
    for name in RULE_FIELDS:
        n = filled[name]
        print(f"    {name:<40} {n:>7} {n / parsed:>6.0%}")
    print("\n  PER-CUSTOMER   (the CIS mostly defers to the policy schedule)")
    for name in INSTANCE_FIELDS:
        n = filled[name]
        print(f"    {name:<40} {n:>7} {n / parsed:>6.0%}")

    print("-" * 62)
    print(f"  {'mean RULE completeness  <- the A2 baseline':<42} "
          f"{'':>7} {sum(rule_scores) / len(rule_scores):>6.0%}")
    print(f"  {'mean overall completeness':<42} "
          f"{'':>7} {sum(completeness) / len(completeness):>6.0%}")
    print(f"  {'specs the engine could actually execute':<42} "
          f"{executable:>7} {executable / parsed:>6.0%}")

    print(f"\n  documents with no extractable tables: {no_tables} "
          f"({no_tables / parsed:.0%})")
    print(f"  distinct UINs recovered from content: {len(uins)}")
    print(f"\n  specs written -> {OUT_DIR}")
    print("\n  The RULE figure is the A2 baseline every LLM/VLM arm must beat.")
    print("  The per-customer rows are near zero by construction: a CIS is a")
    print("  product template, so PolicySpec needs the policy schedule too.")


if __name__ == "__main__":
    main()
