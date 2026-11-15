"""B4 step 6: check bima's IRDAI reference tables against the circular itself.

Source: IRDAI, Master Circular on Standardization of Health Insurance Products
(owner's download of 15 Nov 2026, ``data/manual/irdai/regulations/``):

* Chapter III (from p. 96): the standard exclusions, "Exclusion Name: <title> -
  Code- ExclNN", compared with ``data/reference/irdai_standard_exclusions.csv``
  (codes, titles, waiting period or permanent);
* Annexure-A (pp. 136–139): Lists I–IV of items not payable or subsumed,
  compared with ``data/reference/irdai_non_payable_items.csv`` and with the
  engine's own table (``bima.reference.non_payable``).

Lists are read by their numbering: a list starts where the number resets to 1,
because the PDF's layout prints some items after the next list's heading.

Writes ``results/irdai_reference_check.json``; the report section is
``reports/B4_regulations_check.md``.

    BIMA_DATA_ROOT=<data checkout> python scripts/check_irdai_reference.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDF = (DATA / "data" / "manual" / "irdai" / "regulations" /
       "Master_Circular_on_Standardization_of_Health_Insurance_Products.pdf")
REF = ROOT / "data" / "reference"
LIST_IDS = ["list_i_not_payable", "list_ii_part_of_room_charge", "list_iii_part_of_procedure",
            "list_iv_part_of_treatment"]
WAITING = {"Excl01", "Excl02", "Excl03"}


def norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s.lower()).split())


def similar(a: str, b: str) -> float:
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def exclusions(doc) -> dict[str, str]:
    # Chapter III only (pp. 96-100): "D. Investigation & Evaluation- Code- Excl04";
    # the first three read "A. Exclusion Name: Pre-Existing Diseases - Code- Excl01".
    text = " ".join(doc[i].get_text() for i in range(95, 100))
    text = re.sub(r"\s+", " ", text)
    out = {}
    for m in re.finditer(r"\b[A-R]\.\s+(?:Exclusion Name\s*:\s*)?(.{3,400}?)\s*[-–:]?\s*"
                         r"\(?Code\s*[-–]?\s*(Excl\s?\d{2})", text):
        code = m.group(2).replace(" ", "")
        out.setdefault(code, m.group(1).strip(" -–:"))
    return out


def annexure_lists(doc) -> list[list[str]]:
    toks: list[str] = []
    for i in range(135, 140):
        page = doc[i].get_text()
        page = page.split("Annexure-B")[0].split("Office of the Insurance Ombudsman")[0]
        toks += [t.strip() for t in page.splitlines() if t.strip()]
    start = next(k for k, t in enumerate(toks) if t.startswith("Annexure-A"))
    lists: list[list[str]] = []
    current: list[str] | None = None
    item: list[str] = []
    last = 0

    def close():
        if current is not None and item:
            current.append(" ".join(item))

    for t in toks[start + 1:]:
        if re.fullmatch(r"\d{1,3}", t):
            n = int(t)
            if n == 1:
                close()
                current = []
                lists.append(current)
                item, last = [], 1
                continue
            if current is not None and n == last + 1:
                close()
                item, last = [], n
                continue
        if re.match(r"(?i)^(list\s+i|sl$|no\.?$|item$|page \d+ of)", t):
            continue
        if current is not None:
            item.append(t)
    close()
    return lists


def main() -> None:
    import pymupdf
    data = PDF.read_bytes()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        excl = exclusions(doc)
        lists = annexure_lists(doc)

    with (REF / "irdai_standard_exclusions.csv").open(encoding="utf-8") as fh:
        ref_excl = {r["code"]: r for r in csv.DictReader(fh)}
    excl_rows = []
    for code in sorted(set(excl) | set(ref_excl)):
        title_c, ref = excl.get(code), ref_excl.get(code)
        excl_rows.append({
            "code": code, "circular_title": title_c, "bima_title": ref["title"] if ref else None,
            # on a prefix as long as bima's title: some codes follow the clause body
            "title_similarity": round(similar(title_c[:len(ref["title"]) + 5], ref["title"]), 2)
            if title_c and ref else None,
            "bima_kind": ref["kind"] if ref else None,
            "kind_matches": (ref is not None and (ref["kind"] == "waiting_period") == (code in WAITING))})

    with (REF / "irdai_non_payable_items.csv").open(encoding="utf-8") as fh:
        ref_items = list(csv.DictReader(fh))
    list_rows = []
    for idx, items in enumerate(lists[:4]):
        lid = LIST_IDS[idx]
        ours = [r for r in ref_items if r["list_id"] == lid]
        missing, matched = [], 0
        for it in items:
            best = max(ours, key=lambda r, it=it: similar(it, r["name"]), default=None)
            if best is not None and similar(it, best["name"]) >= 0.75:
                matched += 1
            else:
                missing.append(it)
        extra = [r["name"] for r in ours
                 if max((similar(r["name"], it) for it in items), default=0) < 0.75]
        list_rows.append({"list": lid, "circular_items": len(items), "bima_items": len(ours),
                          "matched": matched, "in_circular_not_in_bima": missing,
                          "in_bima_not_in_circular": extra})
    out = {"source": "IRDAI Master Circular on Standardization of Health Insurance Products",
           "file": PDF.name, "sha256": hashlib.sha256(data).hexdigest(),
           "exclusions_found": len(excl), "exclusions": excl_rows,
           "lists_found": len(lists), "lists": list_rows}
    write_json(ROOT / "results" / "irdai_reference_check.json", out, script=__file__, inputs=[PDF])
    print(json.dumps({"exclusions_found": len(excl),
                      "titles_below_0.8": [r["code"] for r in excl_rows
                                           if (r["title_similarity"] or 0) < 0.8],
                      "kind_mismatch": [r["code"] for r in excl_rows if not r["kind_matches"]],
                      "lists": [{k: (v if not isinstance(v, list) else len(v)) for k, v in r.items()}
                                for r in list_rows]}, indent=1))


if __name__ == "__main__":
    main()
