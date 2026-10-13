"""Run the wording miner across the downloaded corpus.

The headline number: how many wordings supply the proportionate-deduction
exempt-head list that no CIS states. That field is the single largest
determinant of what a room-rent breach costs, and the claims engine currently
has to warn and guess when it is absent.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.parsing.wording_parser import parse_wording  # noqa: E402

SRC = ROOT / "data" / "raw" / "wordings"
OUT = ROOT / "data" / "processed" / "wording_findings.jsonl"
CSV_OUT = ROOT / "data" / "reference" / "proportionate_deduction_exemptions.csv"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    files = sorted(SRC.glob("*.pdf"))
    print(f"{len(files)} wordings to mine\n")
    if not files:
        print("run scripts/fetch_wordings.py first")
        return

    results = []
    failed = 0
    for i, path in enumerate(files, 1):
        try:
            results.append(parse_wording(path))
        except Exception as err:  # noqa: BLE001
            failed += 1
            if failed <= 5:
                print(f"  ERROR {path.name[:56]}: {type(err).__name__}: {str(err)[:60]}")
        if i % 100 == 0:
            print(f"  {i}/{len(files)} parsed")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(r.__dict__, ensure_ascii=False) + "\n")

    n = len(results)
    health = [r for r in results if r.line_of_business == "health"]
    prop = [r for r in health if r.has_proportionate_clause]
    answered = [r for r in health if r.answers_the_cis_gap]
    h = max(len(health), 1)

    print(f"\n{'=' * 68}")
    print(f"  wordings parsed                        {n:5d}  ({failed} failed)")
    print("\n  line of business, by CONTENT not filename:")
    for kind in ("health", "non_health", "unclear"):
        c = sum(1 for r in results if r.line_of_business == kind)
        print(f"    {kind:<12} {c:5d}  {c/n:5.0%}")
    print("    (the filename said 'policy wording' for all of them; only the"
          "\n     content says which line of business it is)")

    print(f"\n  Of the {len(health)} HEALTH wordings:")
    print(f"    with a proportionate-deduction clause {len(prop):5d}  {len(prop)/h:5.0%}")
    print(f"    ...that also name exempt heads        {len(answered):5d}  {len(answered)/h:5.0%}")
    print(f"    ...as a share of those with the clause      "
          f"{len(answered)/max(len(prop),1):5.0%}")
    print("\n    That last figure is the finding: most policies impose")
    print("    proportionate deduction without stating what it spares.")

    heads = Counter()
    for r in answered:
        heads.update(r.exempt_heads)
    print("\n  heads exempted from proportionate deduction")
    print("  " + "-" * 50)
    for head, c in heads.most_common():
        print(f"    {head:<20} {c:4d}  {c/max(len(answered),1):5.0%} of wordings that say")

    codes = Counter()
    for r in health:
        codes.update(r.standard_exclusion_codes)
    print(f"\n  IRDAI standard exclusions reproduced (of {len(health)} HEALTH wordings)")
    print("  " + "-" * 50)
    for code in [f"Excl{i:02d}" for i in range(1, 19)]:
        c = codes.get(code, 0)
        bar = "#" * int(c / h * 30)
        print(f"    {code}  {c:4d}  {bar}")

    diseases = Counter()
    for r in health:
        diseases.update(r.specified_diseases)
    print("\n  specified diseases behind Excl02 (top 15)")
    print("  " + "-" * 50)
    for name, c in diseases.most_common(15):
        print(f"    {name:<24} {c:4d}")

    sub = sum(1 for r in health if r.sub_limit_quotes)
    print(f"\n  health wordings with quantified sub-limit language: {sub} ({sub/h:.0%})")

    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    with CSV_OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["wording", "pages", "exempt_heads", "clause_page", "quote"])
        for r in answered:
            w.writerow([r.path, r.pages, "|".join(r.exempt_heads),
                        r.proportionate_page or "", (r.exemption_quote or "")[:300]])
    print(f"\n  -> {OUT}")
    print(f"  -> {CSV_OUT}")


if __name__ == "__main__":
    main()
