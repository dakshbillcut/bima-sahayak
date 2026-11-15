"""B4 collection: insurers' own sites, one at a time, politely (bima.acquisition.polite).

Targets are the census gaps: insurers with many census products and few held
documents, plus newer health products. Downloads go to the data checkout
(``data/raw/b4_crawl/<insurer>/``); the request log and the per-insurer summary
are committed (``data/census/crawl_log.csv``, ``results/b4_crawl.json``).

    BIMA_DATA_ROOT=<data> python scripts/b4_collect.py lic hdfc_ergo
"""
from __future__ import annotations

import csv
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.acquisition.polite import PoliteCrawler  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
OUT = DATA / "data" / "raw" / "b4_crawl"
LOG = ROOT / "data" / "census" / "crawl_log.csv"
RESULT = ROOT / "results" / "b4_crawl.json"

#: Seeds: the insurer's own product and download pages (no aggregators).
SEEDS = {
    "lic": ["https://licindia.in/web/guest/insurance-plan", "https://licindia.in/"],
    "hdfc_life": ["https://www.hdfclife.com/"],
    "icici_lombard": ["https://www.icicilombard.com/"],
    "hdfc_ergo": ["https://www.hdfcergo.com/health-insurance", "https://www.hdfcergo.com/download-policy-wordings",
                  "https://www.hdfcergo.com/"],
}


def held_shas() -> set[str]:
    with (ROOT / "data" / "census" / "held_uins.csv").open(encoding="utf-8") as fh:
        return {r["sha256"] for r in csv.DictReader(fh)}


def main() -> None:
    names = sys.argv[1:] or list(SEEDS)
    prior = json.loads(RESULT.read_text(encoding="utf-8"))["insurers"] if RESULT.exists() else {}
    crawler = PoliteCrawler(LOG)
    held = held_shas()
    try:
        for name in names:
            res = crawler.crawl(name, SEEDS[name], OUT / name, held_sha=held)
            prior[name] = {k: v for k, v in asdict(res).items() if k != "files"} | {
                "files": len(res.files)}
            print(json.dumps(prior[name]), flush=True)
            write_json(RESULT, {"insurers": prior, "log": str(LOG.relative_to(ROOT))}, script=__file__)
    finally:
        crawler.close()


if __name__ == "__main__":
    main()
