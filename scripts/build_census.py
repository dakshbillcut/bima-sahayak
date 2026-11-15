"""B4: the census of health and life products, and coverage of what we hold.

Inputs (owner's hand downloads from irdai.gov.in, 15 Nov 2026; agents do not
fetch from IRDAI):
  data/manual/irdai/lists/irdai_health_products.csv  1,820 rows, FY2013-14..FY2022-23
  data/manual/irdai/lists/irdai_{life,general,health}_insurers.csv
  <data checkout>/data/manual/irdai/life_products/*.xlsx   27 workbooks (to 2025)
Held side:
  data/census/held_uins.csv (UINs printed on held PDFs), data/census/held_documents.csv
  (UINs in file names and URLs), results/v1_step1_parse.json (UINs of parsed specs).

Outputs:
  data/census/products.csv   one row per UIN version (census), with held flags
  results/b4_census.json     counts and coverage, by line, class and insurer
  reports/B4_coverage.md     is written by hand from the JSON

Definitions (fixed here, before any coverage was computed):
* Health insurer = the 3-letter code in the UIN (new format) or the insurer
  segment of an old IRDA/NL-HLT UIN; the name shown is the commonest spelling.
* Health product = (insurer, normalised product name); its UIN rows are its
  filings and revisions. Health class comes from the UIN's four letters:
  HLIP retail individual health, HLGP group health, HM*P micro, HCS* CSC,
  HL?A / HLAP add-on, PA** personal accident, T*** travel; old-format UINs
  are classed from the list's product type and the name.
* Life insurer = the IRDAI registration number (first three digits of the
  UIN). Life product = the UIN without its version (512N001); rider or
  product from the workbook section; linked / non-linked / group from the
  UIN letter; withdrawn when a closing date is given.
* Held, exact = a held document prints that exact UIN. Held, product = a held
  document prints any UIN of the product (life: same UIN base; health: same
  product).

    BIMA_DATA_ROOT=<data checkout> python scripts/build_census.py
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
LISTS = ROOT / "data" / "manual" / "irdai" / "lists"
LIFE_DIR = DATA / "data" / "manual" / "irdai" / "life_products"
CENSUS = ROOT / "data" / "census"
OUT_JSON = ROOT / "results" / "b4_census.json"
RETRIEVED = "2026-11-15"

HEALTH_CLASS = {
    "HLIP": "retail_individual_health", "HLLP": "retail_individual_health",
    "HLGP": "group_health", "HMIP": "micro_individual", "HMGP": "micro_group",
    "HCSP": "csc", "HCSA": "add_on", "HLIA": "add_on", "HLGA": "add_on", "HLAP": "add_on",
    "PAIP": "personal_accident", "PAGP": "personal_accident", "PMIP": "personal_accident",
    "PMGP": "personal_accident", "PCSP": "personal_accident",
}
OLD_UIN = re.compile(r"IRDAI?/(?:NL-)?HLT/([A-Z0-9&\-]+)/", re.I)

#: UIN insurer codes -> one key per insurer as it trades today. Mergers and
#: renames: Apollo Munich into HDFC ERGO (2020), Religare -> Care (2020), Max
#: Bupa -> Niva Bupa (2021), Cigna TTK -> ManipalCigna (2019), Bharti AXA
#: General into ICICI Lombard (2021), DHFL General -> Navi (2021), Reliance
#: Health into Reliance General (2020). Codes the list spells two ways
#: (BAJ/BAG, TAT/TAG, ...) are one insurer.
HEALTH_ALIAS = {
    "SHA": "star_health", "HDF": "hdfc_ergo", "HDH": "hdfc_ergo", "AMH": "hdfc_ergo",
    "APO": "hdfc_ergo", "ICI": "icici_lombard", "LCL": "icici_lombard", "": "icici_lombard",
    "BHA": "icici_lombard", "BAX": "icici_lombard", "RSA": "royal_sundaram",
    "RSG": "royal_sundaram", "UII": "united_india", "NIA": "new_india",
    "FGI": "generali_central", "L&T": "generali_central", "TAT": "tata_aig",
    "TAG": "tata_aig", "CHO": "cholamandalam", "CHS": "cholamandalam",
    "CNH": "cholamandalam", "OIC": "oriental", "BAJ": "bajaj_general",
    "BAG": "bajaj_general", "IRD": "bajaj_general", "SBI": "sbi_general",
    "RHI": "care_health", "CHI": "care_health", "NAV": "navi", "DHF": "navi",
    "IFF": "iffco_tokio", "ITG": "iffco_tokio", "LFF": "iffco_tokio",
    "NI": "national", "NIC": "national", "NLC": "national", "UNI": "universal_sompo",
    "USG": "universal_sompo", "KOT": "zurich_kotak", "KMG": "zurich_kotak",
    "ADI": "aditya_birla_health", "ABH": "aditya_birla_health", "MAX": "niva_bupa",
    "MBH": "niva_bupa", "NBH": "niva_bupa", "EDL": "zuno", "REL": "reliance_general",
    "RGI": "reliance_general", "RHL": "reliance_general", "SGL": "shriram_general",
    "SHG": "shriram_general", "SGI": "shriram_general", "GOD": "go_digit",
    "LIB": "liberty", "LVG": "liberty", "MCI": "manipal_cigna", "CTT": "manipal_cigna",
    "RQB": "raheja_qbe", "MAG": "magma", "MHD": "magma", "ACK": "acko_general",
    "107": "kotak_life",
}
#: The held side's insurer keys (manifests) -> the same keys.
HELD_ALIAS = {"care_health": "care_health", "star_health": "star_health",
              "niva_bupa": "niva_bupa", "aditya_birla_health": "aditya_birla_health",
              "aditya_birla": "aditya_birla_health", "oriental": "oriental",
              "manipal_cigna": "manipal_cigna", "tata_aig": "tata_aig",
              "bajaj_allianz": "bajaj_general", "reliance_general": "reliance_general",
              "new_india": "new_india", "united_india": "united_india",
              "national_insurance": "national", "icici_lombard": "icici_lombard"}


def latin(text: str) -> str:
    """The English part of a bilingual 'हिंदी English' cell."""
    runs = re.findall(r"[A-Za-z][A-Za-z0-9&.,'()\- ]*", text or "")
    return max(runs, key=len).strip(" ,") if runs else (text or "").strip()


def norm_name(text: str) -> str:
    t = (text or "").lower()
    t = re.sub(r"[’'`\"]", "", t)
    t = re.sub(r"\b(policy|plan|insurance|product|health)\b", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


def health_class(uin: str, product_type: str, name: str) -> tuple[str, str]:
    u = uin.upper().replace(" ", "")
    if not OLD_UIN.search(u) and len(u) >= 7:
        code = u[3:7]
        if code in HEALTH_CLASS:
            return HEALTH_CLASS[code], "uin"
        if code.startswith("T"):
            return "travel", "uin"
    n, p = name.lower(), product_type.lower()
    if "travel" in n or "overseas" in n:
        return "travel", "name"
    if "accident" in n:
        return "personal_accident", "name"
    if "group" in n or "group" in p:
        return "group_health", "name"
    if "rider" in p or "add on" in p or "add-on" in p:
        return "add_on", "name"
    return "retail_individual_health", "name" if "/" in u else "uin-unknown-code"


def health_insurer_code(uin: str) -> str:
    u = uin.upper().replace(" ", "")
    m = OLD_UIN.search(u)
    if m:
        return m.group(1)[:3]
    return u[:3]


def read_health() -> list[dict]:
    rows = list(csv.DictReader((LISTS / "irdai_health_products.csv").open(encoding="utf-8-sig")))
    names_by_code: dict[str, Counter] = defaultdict(Counter)
    for r in rows:
        names_by_code[health_insurer_code(r["uin"])][r["insurer"].strip()] += 1
    out = []
    for r in rows:
        uin = r["uin"].strip().upper().replace(" ", "")
        code = health_insurer_code(uin)
        key = HEALTH_ALIAS.get(code, f"code_{code}")
        cls, how = health_class(uin, r.get("product_type") or "", r["product_name"])
        out.append({
            "line": "health", "insurer_key": key, "uin_insurer_code": code,
            "insurer": names_by_code[code].most_common(1)[0][0],
            "product_name": r["product_name"].strip(),
            "product_id": f"{key}|{norm_name(r['product_name'])}",
            "uin": uin, "product_class": cls, "class_from": how,
            "list_product_type": (r.get("product_type") or "").strip(),
            "financial_year": r["financial_year"].strip(),
            "approved": r["date_of_approval"].strip(), "closed": "",
            "status": "listed (IRDAI gives no status for health)",
            "source": r["source_page"], "source_date": r["retrieved_on"] or RETRIEVED,
        })
    return out


def _date(v) -> str:
    if isinstance(v, datetime):
        return v.date().isoformat()
    return str(v or "").strip()


def read_life() -> tuple[list[dict], dict]:
    import openpyxl
    insurers = {r["Regn. No"].strip(): latin(r["Name"])
                for r in csv.DictReader((LISTS / "irdai_life_insurers.csv").open(encoding="utf-8-sig"))
                if r.get("Regn. No", "").strip()}
    out, notes = [], {"workbooks": 0, "rows_skipped_no_uin": 0}
    for path in sorted(LIFE_DIR.glob("*.xlsx")):
        notes["workbooks"] += 1
        wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
        for ws in wb.worksheets:
            section = "product"
            for r in ws.iter_rows(values_only=True):
                if not r:
                    continue
                head = r[0] if isinstance(r[0], str) else ""
                if head and not any(r[1:6]):
                    if "Riders" in head and "List" not in head:
                        section = "rider"
                    elif "Products" in head and "List" not in head:
                        section = "product"
                    continue
                uin = (r[4] if len(r) > 4 else None)
                if not isinstance(uin, str) or not re.match(r"\s*\d{3}[A-Z]\d{3}V\d{2}", uin):
                    if any(isinstance(c, str) and re.search(r"\d{3}[A-Z]\d{3}V", c) for c in r):
                        notes["rows_skipped_no_uin"] += 1
                    continue
                uin = uin.strip().upper()[:10]
                reg, letter = uin[:3], uin[3]
                closed = _date(r[6] if len(r) > 6 else None)
                kind = {"N": "non_linked", "L": "linked", "G": "group"}.get(letter, f"letter_{letter}")
                out.append({
                    "line": "life", "insurer_key": reg,
                    "insurer": insurers.get(reg, latin(str(r[1] or path.stem))),
                    "product_name": str(r[3] or r[2] or "").strip(),
                    "product_id": f"{reg}|{uin[:7]}", "uin": uin,
                    "product_class": "rider" if section == "rider" else kind,
                    "class_from": "workbook section" if section == "rider" else "uin letter",
                    "list_product_type": section,
                    "financial_year": str(r[0] or "").strip(),
                    "approved": _date(r[5] if len(r) > 5 else None), "closed": closed,
                    "status": "withdrawn" if closed else "active",
                    "source": f"irdai.gov.in/list-of-life-products ({path.name})",
                    "source_date": RETRIEVED,
                })
    return out, notes


def held_uins() -> dict[str, set[str]]:
    """UIN -> set of held files that print or name it."""
    held: dict[str, set[str]] = defaultdict(set)
    with (CENSUS / "held_uins.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            held[r["uin"].upper()].add(r["file"])
    with (CENSUS / "held_documents.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r["uin"]:
                held[r["uin"].upper()].add(r["file"] or r["url"])
    ledger = json.loads((ROOT / "results" / "v1_step1_parse.json").read_text(encoding="utf-8"))
    for d in ledger["documents"]:
        if d.get("uin"):
            held[d["uin"].upper()].add("health_wordings/" + d["file"])
    return held


def wilson(k: int, n: int) -> list[float] | None:
    if not n:
        return None
    z = 1.959964
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return [round(c - h, 4), round(c + h, 4)]


def coverage(rows: list[dict]) -> dict:
    products: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        products[r["product_id"]].append(r)
    exact = sum(r["held_exact"] for r in rows)
    held_products = sum(any(r["held_exact"] for r in rs) for rs in products.values())
    or_name = sum(any(r["held_exact"] or r.get("held_by_name") for r in rs)
                  for rs in products.values())
    return {"uins": len(rows), "uins_held": exact, "uins_held_wilson95": wilson(exact, len(rows)),
            "products": len(products), "products_held": held_products,
            "products_held_wilson95": wilson(held_products, len(products)),
            "products_held_uin_or_name": or_name,
            "products_held_uin_or_name_wilson95": wilson(or_name, len(products))}


def main() -> None:
    health = read_health()
    life, life_notes = read_life()
    held = held_uins()
    life_bases_held = {u[:7] for u in held if re.match(r"\d{3}[A-Z]\d{3}V\d{2}$", u)}
    for r in health + life:
        r["held_exact"] = r["uin"] in held
        r["held_files"] = len(held.get(r["uin"], ()))
    for r in life:
        r["held_same_product"] = r["uin"][:7] in life_bases_held
    held_products = {r["product_id"] for r in health if r["held_exact"]}
    for r in health:
        r["held_same_product"] = r["product_id"] in held_products

    # Name match, health only: a parsed spec whose insurer and normalised
    # product name equal a census product's (or one name contains the other,
    # both at least two words). Reported apart from the UIN matches.
    ledger = json.loads((ROOT / "results" / "v1_step1_parse.json").read_text(encoding="utf-8"))
    census_names: dict[str, set[str]] = defaultdict(set)
    for r in health:
        census_names[r["insurer_key"]].add(r["product_id"].split("|", 1)[1])
    name_matches = []
    for d in ledger["documents"]:
        if not d.get("product_name"):
            continue
        key = HELD_ALIAS.get(d["insurer"], d["insurer"])
        spec_name = norm_name(d["product_name"])
        for cname in census_names.get(key, ()):
            same = cname == spec_name
            contained = (min(len(cname.split()), len(spec_name.split())) >= 2
                         and (cname in spec_name or spec_name in cname))
            if same or contained:
                name_matches.append({"file": d["file"], "spec_name": d["product_name"],
                                     "spec_uin": d.get("uin"), "census_product": f"{key}|{cname}",
                                     "how": "equal" if same else "contained"})
    # Only exact normalised names count; "contained" ones are listed as candidates.
    by_name = {m["census_product"] for m in name_matches if m["how"] == "equal"}
    for r in health:
        r["held_by_name"] = r["product_id"] in by_name and not r["held_same_product"]
    for r in life:
        r["held_by_name"] = False

    fields = ["line", "insurer_key", "insurer", "product_name", "product_id", "uin",
              "product_class", "class_from", "list_product_type", "financial_year",
              "approved", "closed", "status", "held_exact", "held_same_product",
              "held_by_name", "held_files", "uin_insurer_code", "source", "source_date"]
    with (CENSUS / "products.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, restval="")
        w.writeheader()
        w.writerows(health + life)

    census_uins = {r["uin"] for r in health + life}
    held_in_census = {u for u in held if u in census_uins}
    held_life_base = {u for u in held if re.match(r"\d{3}[A-Z]\d{3}V\d{2}$", u)}
    life_bases = {r["uin"][:7] for r in life}
    out = {
        "sources": {"health_list": "irdai_health_products.csv (FY2013-14 to FY2022-23)",
                    "life_lists": f"{life_notes['workbooks']} workbooks", "retrieved": RETRIEVED},
        "census": {
            "health_uin_rows": len(health),
            "health_distinct_uins": len({r['uin'] for r in health}),
            "health_products": len({r['product_id'] for r in health}),
            "health_insurer_codes": len({r['insurer_key'] for r in health}),
            "health_by_class": dict(Counter(r["product_class"] for r in health)),
            "health_class_from": dict(Counter(r["class_from"] for r in health)),
            "life_uin_rows": len(life),
            "life_distinct_uins": len({r['uin'] for r in life}),
            "life_products": len({r['product_id'] for r in life}),
            "life_insurers": len({r['insurer_key'] for r in life}),
            "life_by_class": dict(Counter(r["product_class"] for r in life)),
            "life_products_active": len({r['product_id'] for r in life if r['status'] == 'active'}),
            "life_rows_skipped_no_uin": life_notes["rows_skipped_no_uin"],
        },
        "held": {
            "distinct_uins_read": len(held),
            "in_census": len(held_in_census),
            "not_in_census": len(held) - len(held_in_census),
            "life_uins_read": len(held_life_base),
            "life_uins_in_census": len(held_life_base & census_uins),
            "life_bases_in_census": len({u[:7] for u in held_life_base} & life_bases),
        },
        "coverage": {
            "health_all": coverage(health),
            "health_retail_individual": coverage([r for r in health if r["product_class"] == "retail_individual_health"]),
            "health_retail_individual_uin_classed": coverage(
                [r for r in health if r["product_class"] == "retail_individual_health" and r["class_from"] == "uin"]),
            "health_group": coverage([r for r in health if r["product_class"] == "group_health"]),
            "life_all": coverage(life),
            "life_individual_active": coverage([r for r in life if r["product_class"] in ("non_linked", "linked")
                                                and r["status"] == "active"]),
            "life_individual_all": coverage([r for r in life if r["product_class"] in ("non_linked", "linked")]),
            "life_riders": coverage([r for r in life if r["product_class"] == "rider"]),
        },
        "name_matches": name_matches,
        "held_health_uins_not_in_census": sorted(
            ({"uin": u, "filed_fy": u[-4:] if len(u) == 19 else "",
              "insurer_key": HEALTH_ALIAS.get(u[:3], f"code_{u[:3]}"),
              "spec_names": sorted({d["product_name"] for d in ledger["documents"]
                                    if (d.get("uin") or "").upper() == u and d.get("product_name")})}
             for u in held if re.match(r"[A-Z]{7}\d{5}V\d{6}$", u) and u not in census_uins),
            key=lambda x: (x["insurer_key"], x["uin"])),
        "by_insurer": {},
        "note": "Coverage is a count over the whole census, not a sample: the "
                "Wilson intervals are given as asked and treat products as "
                "exchangeable; they are indicative only.",
    }
    for line, rows in (("health", health), ("life", life)):
        by = defaultdict(list)
        for r in rows:
            by[r["insurer_key"]].append(r)
        for key, rs in sorted(by.items()):
            cov = coverage(rs)
            cov["insurer"] = rs[0]["insurer"]
            if line == "health":
                cov["retail_individual"] = coverage([r for r in rs if r["product_class"] == "retail_individual_health"])
            else:
                cov["individual_active"] = coverage([r for r in rs if r["product_class"] in ("non_linked", "linked")
                                                     and r["status"] == "active"])
            out["by_insurer"][f"{line}|{key}"] = cov
    write_json(OUT_JSON, out, script=__file__,
               inputs=[LISTS / "irdai_health_products.csv", CENSUS / "held_uins.csv"])
    print(json.dumps({k: out[k] for k in ("census", "held", "coverage")}, indent=1))


if __name__ == "__main__":
    main()
