"""B4 (held side): every health and life document we hold, by insurer, line, type and UIN.

The census denominator (every product sold, with UINs, including withdrawn
ones) comes from IRDAI's lists, which robots.txt stops us fetching; the owner
downloads them by hand into data/manual/irdai/ (REPORT_FOR_REVIEW, Track B,
Report 3, question 1). Until then this builds the other side of the join:

* ``data/census/held_documents.csv``: one row per document in the health,
  life, CIS and wording manifests, with the UIN from the manifest, else read
  from the URL or file name (IRDAI UIN patterns), else from a parsed spec;
* ``data/census/products.csv``: the census schema, empty until the IRDAI
  lists arrive (header only, so Track A can code against it);
* ``results/b4_held.json``: counts by insurer, line and type; distinct UINs;
  and the standard-product check (Arogya Sanjeevani for health insurers,
  Saral Jeevan Bima for life insurers).

    python scripts/build_b4_held.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

MAN = ROOT / "data" / "manifests"
OUT = ROOT / "data" / "census"
#: Non-life (health and general) UINs, e.g. CHIHLIP26055V092526; life, e.g. 111N133V03.
UIN_NONLIFE = re.compile(r"\b([A-Z]{3}(?:HL|PA|TI|HG|MC)[IG][PA]\d{5}V\d{6})\b", re.I)
UIN_LIFE = re.compile(r"\b(1\d{2}[NLGP]\d{3}V\d{2})\b", re.I)
PRODUCT_FIELDS = ["insurer", "line", "product_name", "uin", "product_type", "status",
                  "source", "source_date"]


def uin_of(*texts: str) -> str:
    for t in texts:
        t = unquote(t or "")
        m = UIN_NONLIFE.search(t) or UIN_LIFE.search(t)
        if m:
            return m.group(1).upper()
    return ""


def main() -> None:
    rows = []
    sources = [("health_policy_docs.csv", "health"), ("life_policy_docs.csv", "life"),
               ("cis_manifest.csv", None), ("wordings_manifest.csv", None)]
    for name, line in sources:
        with (MAN / name).open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("is_pdf") not in ("1", "True", "true"):
                    continue
                ln = line or ("health" if r.get("is_health") in ("1", "True", "true") else "general")
                rows.append({"insurer": r["insurer"], "line": ln, "doc_type": r.get("doc_type", ""),
                             "uin": (r.get("uin") or "").upper() or uin_of(r.get("url"), r.get("filename")),
                             "url": r.get("url", ""), "file": r.get("filename", ""), "manifest": name})
    specs = {}
    for f in (ROOT / "data" / "policy_specs" / "wordings").glob("*.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        if s.get("uin"):
            specs.setdefault(s["insurer"], set()).add(s["uin"])
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "held_documents.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with (OUT / "products.csv").open("w", encoding="utf-8", newline="") as fh:
        csv.DictWriter(fh, fieldnames=PRODUCT_FIELDS).writeheader()
    by = defaultdict(lambda: Counter())
    uins = defaultdict(set)
    for r in rows:
        by[(r["insurer"], r["line"])][r["doc_type"] or "unknown"] += 1
        if r["uin"]:
            uins[(r["insurer"], r["line"])].add(r["uin"])
    standard = {}
    for (ins, ln) in by:
        texts = " ".join(unquote(r["url"] + " " + r["file"]).lower()
                         for r in rows if r["insurer"] == ins and r["line"] == ln)
        if ln in ("health", "general"):
            standard[f"{ins}|{ln}"] = {"arogya_sanjeevani": "arogya" in texts and "sanjeevani" in texts}
        if ln == "life":
            standard[f"{ins}|{ln}"] = {"saral_jeevan_bima": "saral" in texts and "jeevan" in texts}
    out = {"documents": len(rows), "by_line": dict(Counter(r["line"] for r in rows)),
           "insurers": {ln: sorted({i for i, line_ in by if line_ == ln}) for ln in ("health", "life", "general")},
           "by_insurer": {f"{i}|{ln}": {"documents": sum(c.values()), "by_type": dict(c),
                                        "distinct_uins": len(uins[(i, ln)])}
                          for (i, ln), c in sorted(by.items())},
           "parsed_spec_uins": {i: len(v) for i, v in specs.items()},
           "standard_product_check": standard,
           "census_denominator": "pending: IRDAI product lists (owner to download; see Report 3 Q1)"}
    write_json(ROOT / "results" / "b4_held.json", out, script=__file__)
    print(json.dumps({k: out[k] for k in ("documents", "by_line", "insurers")}, indent=1))
    print({k: v for k, v in standard.items()})


if __name__ == "__main__":
    main()
