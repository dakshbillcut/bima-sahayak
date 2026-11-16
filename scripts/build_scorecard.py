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



def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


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

    clarity = _load(CLARITY)
    if clarity:
        for name, value in (clarity.get("by_insurer") or {}).items():
            ent = match(name)
            if ent and ent.name in cards:
                cards[ent.name]["clarity"] = value

    np_src = not_published_source or {}
    primary = np_src.get("primary") or {}
    gaps = {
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
