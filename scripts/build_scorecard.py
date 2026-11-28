"""W1: assemble the insurer scorecard from published data and our own corpus.

One card per insurer. Every figure carries its source and period; a figure no
one publishes is shown as "not published" with the source that says so.
Metrics are never combined into one rank.

Inputs (each optional; a missing one leaves its section marked unavailable):

    data/processed/awards*.jsonl        Ombudsman awards (our corpus)
    results/w1_disclosures.json         insurers' own public disclosures
                                        (scripts/extract_disclosures.py)
    results/v1_clarity.json             V1 clarity scores (Track A), if present
    data/census/products.csv            B4 census: every insurer in IRDAI's lists
                                        gets a card, even with no awards

    python scripts/build_scorecard.py   -> results/w1_scorecard.json
"""
from __future__ import annotations

import csv
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.scorecard.awards import load_awards, metrics  # noqa: E402
from bima.scorecard.disclosures import derive  # noqa: E402
from bima.scorecard.names import match  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
AWARD_FILES = [DATA / "awards.jsonl", DATA / "awards_recent.jsonl"]
DISCLOSURES = ROOT / "results" / "w1_disclosures.json"
CLARITY = ROOT / "results" / "v1_clarity.json"
MANIFEST = ROOT / "data" / "manifests" / "insurer_disclosures.csv"
CENSUS = ROOT / "data" / "census" / "products.csv"
NOT_COLLECTED = ("not collected: public disclosures (NL-37/39/45) were read for the insurers "
                 "collected in Oct 2026; the 16 Nov collection covers wordings, CIS and "
                 "brochures only")


#: L7 (owner's decision, 26 Nov 2026; collection 27 Nov, results/l7_disclosures_fetch.json and
#: data/census/crawl_log_l7.csv): what happened at each insurer whose NL forms are not on its card.
L7_BLOCKED = "{host} answered robots.txt with HTTP 403 on 27 Nov 2026, so nothing was fetched (crawl rule: stop on a block)"
L7_STATUS = {
    "ICICI Lombard": L7_BLOCKED.format(host="www.icicilombard.com") + "; it did the same on 16 Nov",
    "Kotak General": L7_BLOCKED.format(host="www.zurichkotak.com"),
    "Liberty General": L7_BLOCKED.format(host="www.libertyinsurance.in"),
    "Royal Sundaram": L7_BLOCKED.format(host="www.royalsundaram.in"),
    "Care Health": L7_BLOCKED.format(host="www.careinsurance.com") + "; the October NL figures stay held back",
    "Star Health": L7_BLOCKED.format(host="www.starhealth.in") + "; the October NL figures stay held back",
    "Acko General": ("listing page www.acko.com/gi/public-disclosure/ read; the forms are on acko-cms.ackoassets.com, "
                     "whose robots.txt answered HTTP 403, so nothing was fetched"),
    "Edelweiss General": ("Zuno's listing page www.hizuno.com/public-disclosure read (it lists only the latest "
                          "quarter); the forms are on cms.hizuno.com, whose robots.txt answered HTTP 403, so nothing "
                          "was fetched"),
    "Go Digit": ("NL-39 and NL-45 are on the insurer's CloudFront host, whose robots.txt answered HTTP 403, so they "
                 "were not fetched"),
    "SBI General": "www.sbigeneral.in/robots.txt disallows its public-disclosure page, so nothing was fetched",
    "Oriental Insurance": ("not obtained: the disclosure list is rendered from an API that needs a token, and the "
                           "file host's robots.txt disallows all agents (October 2026; the 27 Nov listing page "
                           "lists no form links)"),
    "Future Generali General": ("general.futuregenerali.in answers robots.txt with an HTML page (treated as blocked); "
                                "the new site www.generalicentralinsurance.com links no public-disclosure page from "
                                "its home page; not found"),
    "Navi General": "no public-disclosure page found from navi.com/insurance on 27 Nov 2026; not found",
    "Shriram General": ("www.shriramgi.com/download/disclosure read, but its HTML lists no NL-form links (they are "
                        "rendered by script); not found"),
    "Bajaj Allianz General": ("NL-37 read, but the health 'Claims Repudiated' row was read as blank, so only the "
                              "NL-39 figure is shown"),
    "Tata AIG": ("NL-37 read but held back (its 'Claims Settled' includes repudiations); the NL-39 file was read "
                 "but its table layout gave no values, so no figure is shown"),
    "Raheja QBE": ("NL-37 read but held back (its 'Claims reported' is printed as 0); the NL-39 page has two "
                   "blocks with the same period label, so neither is used"),
    "IFFCO Tokio": ("NL-37 read, but no health 'Claims Repudiated' row was found, so only the NL-39 figure is "
                    "shown; its NL-39 block is the quarter, not the year to date"),
}
LIFE_STATUS = ("life insurer: life insurers publish L-forms, not NL forms, so the health-line figures do not "
               "apply; life claims forms were not collected")
DEFUNCT_STATUS = "no current disclosures: {note} (name map; not verified)"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def not_published_gaps(not_published_source: dict | None) -> dict:
    """What each card says about figures no insurer publishes, with its source.

    Silent bug 25: the cards said cashless approval time is "not published by
    IRDAI or insurers", but the extractor's own scope note says no source
    states that; each gap now says only what its source supports.
    """
    np_src = not_published_source or {}
    primary = np_src.get("primary") or {}
    return {
        "claim_rejection_reasons": {
            "status": "not collected insurer-wise by IRDAI",
            "source": ({k: primary.get(k) for k in ("house", "question", "date_as_printed",
                                                     "url", "quote")}
                       if primary else "source not yet recorded")},
        "cashless_approval_time": {
            "status": "not found in the NL forms or other disclosures read; no official "
                      "statement found that it is unpublished",
            "source": np_src.get("scope_note") or "not recorded"},
    }


def main() -> None:
    awards, dropped = load_awards(AWARD_FILES)
    award_part = metrics(awards)
    cards = {name: {"entity": name, "sector": c["sector"],
                    "successor_note": c["successor_note"],
                    "successor_verified": c["successor_verified"],
                    "ombudsman_awards": c["lines"],
                    "published": [], "clarity": None}
             for name, c in award_part["insurers"].items()}

    disclosures = _load(DISCLOSURES)
    not_published_source = None
    if disclosures:
        not_published_source = disclosures.get("not_published_source")
        urls = {}
        if MANIFEST.exists():
            with MANIFEST.open(encoding="utf-8") as fh:
                urls = {r["local_path"]: r["url"] for r in csv.DictReader(fh)}
        for insurer, part in derive(disclosures).items():
            ent = match(insurer) or match(f"{insurer} Insurance")
            if ent is None:
                print(f"  disclosures: no entity for {insurer!r}; skipped")
                continue
            card = cards.setdefault(ent.name, {
                "entity": ent.name, "sector": ent.sector,
                "successor_note": ent.successor_note,
                "successor_verified": ent.successor_verified,
                "ombudsman_awards": {}, "published": [], "clarity": None})
            for fig in part["figures"]:
                fig["source_url"] = urls.get(fig["file"])
            card["published"] = part["figures"]
            card["held_back"] = part["held_back"]

    if CENSUS.exists():
        with CENSUS.open(encoding="utf-8") as fh:
            census_rows = list(csv.DictReader(fh))
        products: dict[tuple[str, str], dict[str, bool]] = {}
        listed_as: dict[str, set[str]] = {}
        for r in census_rows:
            ent = match(r["insurer"])
            if ent is None:
                print(f"  census: no entity for {r['insurer']!r}; skipped")
                continue
            card = cards.setdefault(ent.name, {
                "entity": ent.name, "sector": ent.sector,
                "successor_note": ent.successor_note,
                "successor_verified": ent.successor_verified,
                "ombudsman_awards": {}, "published": [], "clarity": None})
            held = any(r[k] == "True" for k in ("held_exact", "held_same_product", "held_by_name"))
            per_line = products.setdefault((ent.name, r["line"]), {})
            per_line[r["product_id"]] = per_line.get(r["product_id"], False) or held
            listed_as.setdefault(ent.name, set()).add(r["insurer"])
        for (name, line), prods in products.items():
            census = cards[name].setdefault("census", {"listed_as": sorted(listed_as[name])})
            census[line] = {"products": len(prods), "with_a_held_document": sum(prods.values())}
        for card in cards.values():
            if "census" in card and not card["published"]:
                card["published_status"] = NOT_COLLECTED
            note = card.get("successor_note") or ""
            if card["entity"] in L7_STATUS:
                card["collection_note"] = L7_STATUS[card["entity"]]
            elif card["sector"] == "life":
                card["collection_note"] = LIFE_STATUS
            elif re.match(r"(merged into|portfolio transferred|renamed Navi)", note):
                card["collection_note"] = DEFUNCT_STATUS.format(note=note)
            if "collection_note" in card and not card["published"]:
                card["published_status"] = card["collection_note"]

    clarity = _load(CLARITY)
    if clarity:
        for name, value in (clarity.get("by_insurer") or {}).items():
            ent = match(name)
            if ent and ent.name in cards:
                cards[ent.name]["clarity"] = value

    gaps = not_published_gaps(not_published_source)
    for card in cards.values():
        card["not_published"] = gaps

    out = {
        "warning": award_part["warning"],
        "rules": ["Every figure shows its source and period.",
                  "Rates are shown with their volume and a 95% interval.",
                  "Metrics are not combined into a ranking."],
        "corpus": {"awards_after_text_dedup": len(awards), "duplicates_dropped": dropped,
                   "unmatched_by_line": award_part["unmatched_by_line"]},
        "sources_available": {"ombudsman_awards": True,
                              "insurer_disclosures": disclosures is not None,
                              "v1_clarity": clarity is not None},
        "insurers": dict(sorted(cards.items())),
        "census_insurers": sum("census" in c for c in cards.values()),
    }
    write_json(ROOT / "results" / "w1_scorecard.json", out, script=__file__,
               inputs=[p for p in AWARD_FILES + [DISCLOSURES, CLARITY, CENSUS] if p.exists()])
    print(f"{len(cards)} insurers; awards {len(awards)} (dropped {dropped} duplicate texts); "
          f"unmatched {award_part['unmatched_by_line']}; disclosures "
          f"{'yes' if disclosures else 'no'}; clarity {'yes' if clarity else 'no'}")


if __name__ == "__main__":
    main()
