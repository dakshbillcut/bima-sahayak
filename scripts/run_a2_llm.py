"""A2 extraction ladder: regex/layout baseline vs LLM, on the same 77 CIS.

Scored on product-rule fields only — the ones a CIS can actually answer. The
baseline fills 18% of them; this measures what an LLM adds, and what it costs.

Budget-aware: prints remaining credit before starting and the spend after.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.download import safe_name  # noqa: E402
from bima.models.cis_extraction_llm import (  # noqa: E402
    EXTRA_SCORED,
    SCORED,
    extract_one,
    save,
)
from bima.models.llm import MODELS, LlmClient, remaining_credit  # noqa: E402
from bima.parsing.cis_parser import read_cis  # noqa: E402

CLASSIFIED = ROOT / "data" / "manifests" / "cis_classified.csv"
CIS_DIR = ROOT / "data" / "raw" / "cis"
OUT = ROOT / "runs" / "a2"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=MODELS["cheap"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--budget", type=float, default=2.0,
                    help="stop once this much has been spent, in USD")
    args = ap.parse_args()

    credit = remaining_credit()
    used, limit = credit.get("usage", 0), credit.get("limit")
    print(f"OpenRouter: ${used:.4f} used of ${limit}")
    print(f"model: {args.model}   run budget: ${args.budget}\n")

    rows = [r for r in csv.DictReader(CLASSIFIED.open(encoding="utf-8"))
            if r["verdict"] == "health"]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} health CIS to extract\n")

    results = []
    with LlmClient(model=args.model) as client:
        for i, row in enumerate(rows, 1):
            path = CIS_DIR / safe_name(row["url"])
            if not path.exists():
                continue
            try:
                cis = read_cis(path)
            except Exception as err:  # noqa: BLE001
                print(f"  [{i:3d}] READ FAIL {type(err).__name__} {path.name[:40]}")
                continue

            res = extract_one(client, cis.full_text, doc_id=cis.doc_id,
                              insurer=row["insurer"], filename=row["filename"])
            results.append(res)

            flag = "" if res.schema_valid else f"  [{res.error}]"
            print(f"  [{i:3d}/{len(rows)}] {res.filled}/{len(SCORED)} fields  "
                  f"${client.usage.cost_usd:.4f}  {row['filename'][:44]}{flag}")

            if client.usage.cost_usd >= args.budget:
                print(f"\n  budget ${args.budget} reached, stopping early")
                break

        usage = client.usage

    if not results:
        print("nothing extracted")
        return

    valid = [r for r in results if r.schema_valid]
    fills = [r.filled / len(SCORED) for r in results]
    mean_fill = sum(fills) / len(fills)

    print(f"\n{'=' * 66}")
    print(f"  documents          {len(results)}")
    print(f"  schema valid       {len(valid)}  ({len(valid)/len(results):.0%})")
    print(f"  mean rule fill     {mean_fill:.1%}")
    print("  regex baseline     18.0%")
    print(f"  delta              {mean_fill - 0.18:+.1%}")
    print(f"\n  usage: {usage.format()}")
    print(f"  cost per document: ${usage.cost_usd/max(len(results),1):.5f}")

    per_field = Counter()
    for r in results:
        for k in SCORED:
            if r.fields.get(k) is not None:
                per_field[k] += 1
    print(f"\n  {'field':<36} {'filled':>7} {'rate':>7}")
    print("  " + "-" * 52)
    for k in SCORED:
        c = per_field[k]
        print(f"  {k:<36} {c:>7} {c/len(results):>6.0%}")

    extra = Counter()
    for r in results:
        for k in EXTRA_SCORED:
            if r.fields.get(k) is not None:
                extra[k] += 1
    print("\n  waiting periods — reported separately, since the regex baseline")
    print("  stores these as a list rather than scalars:")
    for k in EXTRA_SCORED:
        c = extra[k]
        print(f"  {k:<36} {c:>7} {c/len(results):>6.0%}")

    print(f"\n  -> {save(results, OUT / 'cis_llm_extraction.jsonl')}")


if __name__ == "__main__":
    main()
