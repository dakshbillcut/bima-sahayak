"""B4 (27 Nov 2026): the 18 Nov standalone-hospitalisation check, applied to the new specs.

Same method as ``scripts/check_spec_product_lines.py`` (agent-judged): every
spec in ``data/policy_specs/wordings_b4/`` is flagged when its UIN's product
code is not HLIP / HLGP, when its title or file name names a benefit, accident,
cash, OPD, add-on, rider or narrow cover, or when keyword counts over the PDF
text point away from in-patient indemnity (accidental death + permanent total
disablement + lump sum + daily cash + critical illness > in-patient + room
rent; out-patient > in-patient; "base policy" three times or more; "trip" more
than five times). Each flagged spec was then judged from its title, UIN code,
the CIS "Type of insurance product" row or the wording's first pages; the
verdicts, with that evidence, are in ``data/policy_specs/b4_product_line_verdicts.json``
(doc_id -> category, kind, evidence). Unflagged specs are hospitalisation.
A category the 18 Nov list did not need is ``not_judged``: the base cover was
not settled from the first pages, so these are counted apart, not guessed.

    python scripts/check_b4_spec_product_lines.py     # no PDFs needed
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

SPECS = ROOT / "data" / "policy_specs" / "wordings_b4"
VERDICTS = ROOT / "data" / "policy_specs" / "b4_product_line_verdicts.json"
PARSE = ROOT / "results" / "b4_parse.json"
OUT = ROOT / "results" / "b4_spec_product_lines.json"


def main() -> None:
    verdicts = json.loads(VERDICTS.read_text(encoding="utf-8"))
    rows = []
    for f in sorted(SPECS.glob("*.json")):
        s = json.loads(f.read_text(encoding="utf-8"))
        cat, kind, ev = verdicts.get(s["doc_id"], ("hospitalisation", "", ""))
        rows.append({"doc_id": s["doc_id"], "spec": f.name, "insurer": s["insurer"], "product": s["product_name"],
                     "uin": s.get("uin"), "source_kind": s["source_kind"], "category": cat, "kind": kind,
                     "evidence": ev})
    missing = set(verdicts) - {r["doc_id"] for r in rows}
    if missing:
        sys.exit(f"verdicts name specs not in {SPECS}: {sorted(missing)}")
    cats = Counter(r["category"] for r in rows)
    hosp = [r for r in rows if r["category"] == "hospitalisation"]
    uins = {r["uin"] for r in hosp if r["uin"]}
    res = {"specs": len(rows), "by_category": dict(cats),
           "standalone_hospitalisation_specs": len(hosp),
           "standalone_hospitalisation_distinct_uins": len(uins),
           "standalone_hospitalisation_without_uin": sum(1 for r in hosp if not r["uin"]),
           "distinct_uins_by_category": {c: len({r["uin"] for r in rows if r["category"] == c and r["uin"]})
                                         for c in cats},
           "flagged_and_judged": len(verdicts),
           "judged_by": "agent (lead stream B4), 27 Nov 2026; not checked by a person",
           "rows": rows}
    write_json(OUT, res, script=__file__, inputs=[VERDICTS, PARSE])
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
