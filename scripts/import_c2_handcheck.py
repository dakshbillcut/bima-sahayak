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
PROVENANCE = ("Checked by hand by Daksh on the record page \"Bima Sahayak Hand Checks\" (artifact "
              "4pT9833wD9sJ1ZycruZdGJ), export `tools/handcheck_a2/results_daksh.csv`; owner's "
              "statement of 26 Nov 2026 (lead prompt L2): \"All annotation, mine and Amey's, was "
              "done manually and then uploaded through a script.\" One reader for C2.")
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
    diffs = [r for r in rows if r["product"] is not None and r["hand"] != r["product"]]
    minutes = [v["minutes"] for v in form.values() if v["minutes"]]
    summary = {"answers": len(rows), "agree_with_product": k,
               "interval": [lo, hi],
               "agree_with_calculator": sum(r["agree_calculator"] for r in rows),
               "nonzero_differences": len(diffs),
               "largest_difference_rupees": round(max(
                   (abs(r["hand"] - r["product"]) for r in diffs), default=0.0), 2),
               "minutes": f"{len(minutes)} recorded" if minutes else "not recorded",
               "provenance": PROVENANCE}
    write_json(ROOT / "results" / "a2_handcheck.json",
               {"summary": summary, "rows": rows},
               script=__file__, seed=a2.SEED, inputs=[path])
    lines = ["# A2 hand check (C2)", "",
             f"{k} of {len(rows)} hand answers agree with the product within Rs 1 "
             f"(Wilson 95% [{lo:.2f}, {hi:.2f}]); "
             f"{summary['agree_with_calculator']} agree with the independent calculator. "
             "Synthetic users; real policy wordings.", "", PROVENANCE, "",
             f"Minutes: {summary['minutes']}.", "",
             "## Differences under Rs 1 (counted as agreement)", ""]
    lines += [f"- {r['user']} at Rs {r['rate']:,.0f} a day: hand {r['hand']:,.2f}, product "
              f"{r['product']:,.2f} (hand minus product Rs {r['hand'] - r['product']:+.2f})"
              for r in diffs if r["agree_product"]] or ["None."]
    lines += ["", "## Disagreements", ""]
    if all(r["agree_product"] for r in rows):
        lines.append("None.")
    for r in rows:
        if r["agree_product"]:
            continue
        lines += [f"### {r['user']} at Rs {r['rate']:,.0f} a day",
                  f"hand {r['hand']:,.2f}; product {r['product']}; "
                  f"calculator {r['calculator']:,.2f}. Notes: {r['notes'] or 'none'}",
                  "", "Calculator working: " + "; ".join(r["calculator_working"]),
                  "", "Product steps: " + "; ".join(r["product_steps"] or ["none"]), ""]
    (ROOT / "reports" / "A2_handcheck.md").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else
         str(ROOT / "tools" / "handcheck_a2" / "results_form.csv"))
