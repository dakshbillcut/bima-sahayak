"""C2: compare the owner's hand check of 10 "My policy" users with the product.

    python scripts/import_c2_handcheck.py tools/handcheck_a2/results_<name>.csv

Rebuilds the same 30 users from A2's seed, runs the product path for the ten
in ``tools/handcheck_a2/kit.json``, and compares each hand answer with the
product's "policy pays" (agreement within Rs 1) and with the independent
calculator of ``scripts/eval_a2_personal.py``. Every disagreement is listed
with both workings for discussion: a disagreement is not automatically the
product's error, nor the checker's.

Writes ``reports/A2_handcheck.md`` and ``results/a2_handcheck.json``. A form
with no answers filled in is reported as such and nothing is written.
"""
from __future__ import annotations

import csv
import json
import random
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import eval_a2_personal as a2  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

TOL = Decimal("1.00")
KIT = ROOT / "tools" / "handcheck_a2" / "kit.json"


def read_form(path: Path) -> dict[tuple[str, int], dict]:
    out = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            raw = (row.get("policy_pays_rupees") or "").replace(",", "").strip()
            if not raw:
                continue
            try:
                value = Decimal(raw)
            except InvalidOperation:
                print(f"skipped {row}: not a number")
                continue
            out[(row["user_id"].strip(), int(float(row["room_rate_per_day"])))] = {
                "hand": value, "minutes": row.get("minutes") or "",
                "notes": row.get("notes") or ""}
    return out


def main(path: str) -> None:
    form = read_form(Path(path))
    if not form:
        print("No answers in the form yet; nothing compared.")
        return
    wanted = {u["id"] for u in json.loads(KIT.read_text("utf-8"))["users"]}
    rows = []
    for u, sj in a2.make_users(random.Random(a2.SEED)):
        if u["id"] not in wanted:
            continue
        result = a2.run_user(u, sj)
        for room in result["rooms"]:
            key = (u["id"], int(room["rate"]))
            if key not in form:
                continue
            hand = form[key]["hand"]
            product = Decimal(str(room["got"])) if room["got"] is not None else None
            rows.append({
                "user": u["id"], "rate": room["rate"], "hand": float(hand),
                "product": float(product) if product is not None else None,
                "calculator": room["expected"],
                "agree_product": product is not None and abs(hand - product) <= TOL,
                "agree_calculator": abs(hand - Decimal(str(room["expected"]))) <= TOL,
                "calculator_working": room["working"],
                "product_steps": room["engine_steps"],
                "notes": form[key]["notes"]})
    k = sum(r["agree_product"] for r in rows)
    ci = wilson(k, len(rows))
    lo, hi = ci.lo, ci.hi
    summary = {"answers": len(rows), "agree_with_product": k,
               "interval": [lo, hi],
               "agree_with_calculator": sum(r["agree_calculator"] for r in rows)}
    write_json(ROOT / "results" / "a2_handcheck.json",
               {"summary": summary, "rows": rows},
               script=__file__, seed=a2.SEED, inputs=[path])
    lines = ["# A2 hand check (C2)", "",
             f"{k} of {len(rows)} hand answers agree with the product within Rs 1 "
             f"(Wilson 95% [{lo:.2f}, {hi:.2f}]); "
             f"{summary['agree_with_calculator']} agree with the independent calculator.",
             "", "## Disagreements", ""]
    for r in rows:
        if r["agree_product"]:
            continue
        lines += [f"### {r['user']} at Rs {r['rate']:,.0f} a day",
                  f"hand {r['hand']:,.2f}; product {r['product']}; "
                  f"calculator {r['calculator']:,.2f}. Notes: {r['notes'] or 'none'}",
                  "", "Calculator working: " + "; ".join(r["calculator_working"]),
                  "", "Product steps: " + "; ".join(r["product_steps"] or ["none"]), ""]
    (ROOT / "reports" / "A2_handcheck.md").write_text("\n".join(lines) + "\n", "utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         str(ROOT / "tools" / "handcheck_a2" / "results_form.csv"))
