"""A7: the LifeSpec fields the ULIP screen shows, extracted for the laptop.

Track B's LifeSpec (``117f2fd``; field precision 43/50 = 0.86 [0.74, 0.93] as
measured, agent-judged) lives in the data checkout's
``data/processed/life_specs.jsonl`` (5.7 MB, 2,127 documents), which the
laptop does not carry. This keeps only what A7 uses, for savings, pension and
linked plans that have a UIN and are not riders: classification, free look,
grace, surrender-after, policy loan and the five ULIP charge fields, each
with page and quote, or the reason it is absent.

    python scripts/build_ulip_lifespec.py      # writes data/ulip/lifespec.json
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import stamp  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SRC = DATA / "data" / "processed" / "life_specs.jsonl"
OUT = ROOT / "data" / "ulip" / "lifespec.json"
FIELDS = ("linked", "participating", "plan_kind", "free_look_days", "grace_period_days",
          "surrender_after_years", "policy_loan")
CHARGES = ("fund_management_pct_pa", "premium_allocation", "policy_administration",
           "mortality", "discontinuance")


def slim(sourced: dict) -> dict:
    v = sourced.get("value")
    if v is None:
        return {"value": None, "reason": sourced.get("extractor")}
    ev = (sourced.get("evidence") or [{}])[0]
    return {"value": float(v) if isinstance(v, str) and v.replace(".", "").isdigit() else v,
            "page": ev.get("page"), "quote": (ev.get("quote") or "")[:300]}


def main() -> None:
    docs = []
    for line in SRC.open(encoding="utf-8"):
        s = json.loads(line)
        if not s.get("uin") or s.get("is_rider") or s["individual"]["value"] is False:
            continue
        if not (s["linked"]["value"] or s["plan_kind"]["value"] in ("savings", "pension")):
            continue
        row = {"uin": s["uin"].upper(), "product_name": s["product_name"], "file": s["file"],
               "doc_id": s["doc_id"]}
        row.update({k: slim(s[k]) for k in FIELDS})
        row["charges"] = {k: slim(s["charges"][k]) for k in CHARGES}
        docs.append(row)
    docs.sort(key=lambda d: (d["uin"], d["file"]))
    body = {"n": len(docs),
            "precision_note": ("LifeSpec field precision 43/50 = 0.86 [0.74, 0.93] as measured "
                               "on 50 fields, judged by the Track B agent against each quote, "
                               "not by a person (reports/B4_lifespec.md)"),
            "_provenance": stamp(script=__file__, inputs=[SRC])}
    # One document per line, LF endings: diffs stay readable and Windows adds no CR.
    lines = ['{"meta": ' + json.dumps(body, default=str) + ',', ' "documents": [']
    lines += ["  " + json.dumps(d, ensure_ascii=False) + ("," if i < len(docs) - 1 else "")
              for i, d in enumerate(docs)]
    lines += [" ]}"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(docs)} documents -> {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
