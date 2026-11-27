"""Write reports/B4_coverage.md from results/b4_census.json (no hand-typed numbers).

    python scripts/report_b4_coverage.py
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CENSUS = ROOT / "results" / "b4_census.json"
HELD = ROOT / "results" / "b4_held.json"
OUT = ROOT / "reports" / "B4_coverage.md"


def pct(k: int, n: int) -> str:
    return f"{100 * k / n:.1f}%" if n else "—"


def ci(w) -> str:
    return f"[{100 * w[0]:.1f}, {100 * w[1]:.1f}]" if w else "—"


def row(label: str, c: dict) -> str:
    return (f"| {label} | {c['products']:,} | {c['products_held']:,} "
            f"({pct(c['products_held'], c['products'])}) | {c['products_held_uin_or_name']:,} "
            f"({pct(c['products_held_uin_or_name'], c['products'])}) "
            f"{ci(c['products_held_uin_or_name_wilson95'])} | {c['uins']:,} | {c['uins_held']:,} |")


def main() -> None:
    d = json.loads(CENSUS.read_text(encoding="utf-8"))
    held = json.loads(HELD.read_text(encoding="utf-8"))
    pdfs_read = json.loads((ROOT / "results" / "b4_held_uins.json").read_text(encoding="utf-8"))["pdfs"]
    c, h, cov = d["census"], d["held"], d["coverage"]
    L = [
        "# B4: market coverage against IRDAI's product lists",
        "",
        "Track B, 16 Nov 2026. Built by `scripts/build_census.py` → `results/b4_census.json`,",
        "`data/census/products.csv`; this page by `scripts/report_b4_coverage.py`.",
        "The census comes from the owner's hand downloads from irdai.gov.in (15 Nov 2026,",
        "`data/manual/irdai/SOURCES.txt`, all 44 files hashed in `MANIFEST.sha256`).",
        "",
        "## Read this first",
        "",
        "* **The health census stops at FY2022-23.** IRDAI's health product list covers",
        "  FY2013-14 to FY2022-23 (the use-and-file era began after) and its \"Include",
        "  Archives\" filter returns nothing, so withdrawn health products are not marked.",
        "  Most health documents we hold are 2023–2026 filings whose UINs are not in the",
        "  list, so **health coverage measured against this census is a floor**.",
        "* **The life census is current** (27 workbooks, approvals up to 2025) and marks",
        "  withdrawn products with a closing date.",
        "* Coverage is a count over the whole list, not a sample. The intervals are",
        "  Wilson intervals, given as asked; they treat products as exchangeable and are",
        "  indicative only.",
        "* \"Held, by UIN\" means a document we hold prints one of the product's UINs.",
        "  \"Held, by UIN or name\" adds health products whose normalised name equals a",
        "  parsed spec's name at the same insurer (exact only; looser candidates are",
        "  listed in the JSON, not counted).",
        "",
        "## The census",
        "",
        "| | Health | Life |",
        "|---|---|---|",
        f"| UIN rows | {c['health_uin_rows']:,} | {c['life_uin_rows']:,} |",
        f"| Distinct UINs | {c['health_distinct_uins']:,} | {c['life_distinct_uins']:,} |",
        f"| Products (health: insurer + normalised name; life: UIN without version) | "
        f"{c['health_products']:,} | {c['life_products']:,} |",
        f"| Insurers (health: merged UIN codes; life: registration numbers) | "
        f"{len({k for k in d['by_insurer'] if k.startswith('health|')})} | {c['life_insurers']} |",
        f"| Active products | not given by IRDAI | {c['life_products_active']:,} |",
        "",
        "Health rows by class (from the UIN's four letters where it has them, "
        f"{c['health_class_from'].get('uin', 0):,} rows; from the list's type and the name "
        f"for old-format UINs, {c['health_class_from'].get('name', 0):,} rows): "
        + ", ".join(f"{k.replace('_', ' ')} {v:,}" for k, v in
                    sorted(c["health_by_class"].items(), key=lambda x: -x[1])) + ".",
        "",
        "Life rows by class: " + ", ".join(f"{k.replace('_', ' ')} {v:,}" for k, v in
                                           sorted(c["life_by_class"].items(), key=lambda x: -x[1]))
        + " (letter Y is not explained in the workbooks; kept apart).",
        "",
        "## What we hold, joined to the census",
        "",
        f"* {pdfs_read:,} held PDFs read ({held['documents']:,} documents in the 16 Nov held "
        f"inventory, plus the 27 Nov crawl); {h['distinct_uins_read']:,} distinct UINs read "
        "from their first three and last two pages, file names and URLs, and the parsed specs "
        "(held folders plus the 16 and 27 Nov polite crawls in `b4_crawl`).",
        f"* {h['in_census']:,} of those UINs are in the census; {h['not_in_census']:,} are not "
        "(mostly health filings after FY2022-23, below).",
        f"* Life: {h['life_uins_read']:,} UINs read, {h['life_uins_in_census']:,} in the census, "
        f"covering {h['life_bases_in_census']:,} products.",
        "",
        "## Coverage",
        "",
        "| Segment | Products | Held, by UIN | Held, by UIN or name [95%] | UINs | UINs held |",
        "|---|---|---|---|---|---|",
        row("**Health, retail individual** (headline)", cov["health_retail_individual"]),
        row("Health, retail individual, classed from the UIN only (HLIP)",
            cov["health_retail_individual_uin_classed"]),
        row("Health, group", cov["health_group"]),
        row("Health, everything in the list (incl. PA, travel, micro, add-ons)", cov["health_all"]),
        row("**Life, individual, active** (headline)", cov["life_individual_active"]),
        row("Life, individual, all (incl. withdrawn)", cov["life_individual_all"]),
        row("Life, riders", cov["life_riders"]),
        row("Life, everything", cov["life_all"]),
        "",
        "The denominator changes the headline: retail individual health is "
        f"{pct(cov['health_retail_individual']['products_held_uin_or_name'], cov['health_retail_individual']['products'])} "
        "of products, and active individual life "
        f"{pct(cov['life_individual_active']['products_held'], cov['life_individual_active']['products'])}.",
        "",
        "## By insurer",
        "",
        "| Line | Insurer | Products | Held (UIN or name) | Segment | Segment held |",
        "|---|---|---|---|---|---|",
    ]
    for key, v in sorted(d["by_insurer"].items(), key=lambda x: (x[0].split("|")[0], -x[1]["products"])):
        line = key.split("|")[0]
        seg = v.get("retail_individual") or v.get("individual_active")
        seg_name = "retail individual" if line == "health" else "individual, active"
        L.append(f"| {line} | {v['insurer'][:48]} | {v['products']:,} | "
                 f"{v['products_held_uin_or_name']:,} ({pct(v['products_held_uin_or_name'], v['products'])}) | "
                 f"{seg_name} {seg['products']:,} | {seg['products_held_uin_or_name']:,} |")
    post = defaultdict(list)
    for x in d["held_health_uins_not_in_census"]:
        post[x["insurer_key"]].append(x)
    L += ["", "## Health documents we hold that the census cannot count", "",
          f"{len(d['held_health_uins_not_in_census'])} held health UINs are not in IRDAI's list. By "
          "the filing year in the UIN (last four digits):", "",
          "| Insurer | UINs | Filed in | Products named (parsed specs) |", "|---|---|---|---|"]
    for k, xs in sorted(post.items(), key=lambda x: -len(x[1])):
        years = sorted({x["filed_fy"] for x in xs})
        names = sorted({n for x in xs for n in x["spec_names"]})
        L.append(f"| {k} | {len(xs)} | {', '.join(f'FY{y[:2]}-{y[2:]}' for y in years)} | "
                 f"{'; '.join(names) if names else '—'} |")
    L += [
        "",
        "These are the post-FY2022-23 products already collected from insurers' own sites.",
        "",
        "## Gaps and their reasons",
        "",
        "* **Crawl of insurers' own sites (16 Nov 2026, `results/b4_crawl.json`, every URL in",
        "  `data/census/crawl_log.csv`):** HDFC ERGO collected; LIC answered HTTP 503 after 24",
        "  documents (all withdrawn plans, so LIC's active individual segment is still 0 held);",
        "  HDFC Life and ICICI Lombard answer robots.txt with a firewall page, so nothing was",
        "  fetched from them. Blocked sites are reported, not retried.",
        "* **Second crawl (27 Nov 2026, lead stream B4; `results/b4_crawl_{a,b,c}.json`, every",
        "  URL in `data/census/crawl_log_{a,b,c}.csv`):** 22 insurers' own sites, health documents",
        "  only at general insurers; 889 documents saved. LIC answered this time (150",
        "  documents); HDFC Life and ICICI Lombard again answered robots.txt with HTTP 403;",
        "  IndusInd General (Reliance General) answered three 503s and was stopped; Acko's,",
        "  Zuno's and Go Digit's document hosts refuse robots.txt. Details: `reports/B4_collection_nov.md`.",
        "* Reasons per request (robots-disallowed, firewall, HTTP status) are in the crawl logs.",
        "",
        "## Not done yet",
        "",
        "* Insurers that block the crawler (HDFC Life, ICICI Lombard, Care, Star, Royal Sundaram,",
        "  Liberty, Zurich Kotak, IndusInd General): hand downloads only.",
        "* Checking `bima` against the 2024 Health master circular and the Standardisation",
        "  circular (standard exclusion codes, standard products).",
        "* `LifeSpec` and its parser.",
    ]
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
