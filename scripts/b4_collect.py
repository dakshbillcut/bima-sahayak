"""B4 collection: insurers' own sites, one at a time, politely (bima.acquisition.polite).

Targets are the census gaps: insurers with many census products and few held
documents, plus newer health products. Downloads go to the data checkout
(``data/raw/b4_crawl/<insurer>/``); the request log and the per-insurer summary
are committed (``data/census/crawl_log.csv``, ``results/b4_crawl.json``).

    BIMA_DATA_ROOT=<data> python scripts/b4_collect.py lic hdfc_ergo
    python scripts/b4_collect.py --batch a lic bajaj_general ...   # 27 Nov: one log per batch

27 Nov 2026 (lead stream B4/L7): general and health insurers whose census
products we hold few or none of. At a general insurer only health documents
are wanted (``HEALTH``: the link must name a health product or carry a health
UIN code), and pages that look like health pages are visited first. LIC, HDFC
Life and ICICI Lombard blocked the 16 Nov crawl; they are tried once more,
politely, and the answer is recorded. Batches run as separate processes on
different hosts, each with its own log (``crawl_log_<batch>.csv``) and result
(``results/b4_crawl_<batch>.json``); the 2-second gap holds per process, so
per host.
"""
from __future__ import annotations

import csv
import json
import os
import re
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
    # 27 Nov: census gaps, general and health insurers (home or health page on their own site).
    "bajaj_general": ["https://www.bajajgeneralinsurance.com/health-insurance-plans.html",
                      "https://www.bajajgeneralinsurance.com/"],
    "chola_ms": ["https://www.cholainsurance.com/health-insurance", "https://www.cholainsurance.com/"],
    "iffco_tokio": ["https://www.iffcotokio.co.in/health-insurance", "https://www.iffcotokio.co.in/"],
    "magma": ["https://www.magmainsurance.com/health-insurance", "https://www.magmainsurance.com/"],
    "go_digit": ["https://www.godigit.com/health-insurance", "https://www.godigit.com/"],
    "acko_general": ["https://www.acko.com/health-insurance/", "https://www.acko.com/gi/"],
    "tata_aig": ["https://www.tataaig.com/health-insurance", "https://www.tataaig.com/"],
    "universal_sompo": ["https://www.universalsompo.com/health-insurance", "https://www.universalsompo.com/"],
    "reliance_general": ["https://www.indusindinsurance.com/health-insurance", "https://www.indusindinsurance.com/"],
    "shriram_general": ["https://www.shriramgi.com/health-insurance", "https://www.shriramgi.com/"],
    "navi_general": ["https://navi.com/insurance/health", "https://navi.com/insurance"],
    "zuno": ["https://www.hizuno.com/health-insurance", "https://www.hizuno.com/"],
    "sbi_general": ["https://www.sbigeneral.in/health-insurance", "https://www.sbigeneral.in/"],
    "new_india": ["https://www.newindia.co.in/health-insurance", "https://www.newindia.co.in/"],
    "united_india": ["https://uiic.co.in/", "https://uiic.co.in/en/downloads"],
    "national": ["https://nationalinsurance.nic.co.in/", "https://nationalinsurance.nic.co.in/health-insurance"],
    "oriental": ["https://orientalinsurance.org.in/health", "https://orientalinsurance.org.in/"],
    "generali_central_gi": ["https://www.generalicentralinsurance.com/health-insurance",
                            "https://www.generalicentralinsurance.com/"],
    "manipal_cigna": ["https://www.manipalcigna.com/health-insurance", "https://www.manipalcigna.com/"],
    "niva_bupa": ["https://www.nivabupa.com/health-insurance-plans.html", "https://www.nivabupa.com/"],
    "aditya_birla_health": ["https://www.adityabirlacapital.com/healthinsurance/downloads",
                            "https://www.adityabirlacapital.com/healthinsurance"],
}

#: Insurers whose every line is health (or life): no health-only document filter.
WHOLE_SITE = {"lic", "hdfc_life", "icici_lombard", "hdfc_ergo", "niva_bupa", "aditya_birla_health",
              "manipal_cigna"}
#: At a general insurer, a document link must name a health product (or carry a health UIN code).
HEALTH = re.compile(r"(?i)health|medi|arogya|hospital|critical|illness|cancer|cardi|heart|diabet|senior|"
                    r"top[\s_%-]*up|floater|famil|sanjeevani|opd|out[\s_%-]*patient|maternity|surgery|"
                    r"wellness|corona|kavach|rakshak|HLIP|HLGP|HLIA|HLGA")
HEALTH_PAGES = re.compile(r"(?i)health|medi|arogya|download|wording|prospectus|brochure|polic(?:y|ies)|"
                          r"product|critical|senior|top[\s_-]*up|sanjeevani")


def held_shas() -> set[str]:
    with (ROOT / "data" / "census" / "held_uins.csv").open(encoding="utf-8") as fh:
        return {r["sha256"] for r in csv.DictReader(fh)}


def main() -> None:
    args = sys.argv[1:]
    log, result = LOG, RESULT
    if args[:1] == ["--batch"]:
        batch, args = args[1], args[2:]
        log = LOG.with_name(f"crawl_log_{batch}.csv")
        result = RESULT.with_name(f"b4_crawl_{batch}.json")
    names = args or list(SEEDS)
    prior = json.loads(result.read_text(encoding="utf-8"))["insurers"] if result.exists() else {}
    # Resume: documents an interrupted run of this batch already fetched (its log) are not requested again.
    fetched: dict[str, set[str]] = {}
    if log.exists():
        with log.open(encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r["kind"] == "pdf" and r["status"] not in ("skipped", "error"):
                    fetched.setdefault(r["insurer"], set()).add(r["url"])
    crawler = PoliteCrawler(log)
    held = held_shas()
    try:
        for name in names:
            general = name not in WHOLE_SITE
            res = crawler.crawl(name, SEEDS[name], OUT / name, held_sha=held, max_pdfs=150,
                                want=HEALTH if general else None, prefer=HEALTH_PAGES if general else None,
                                skip_docs=fetched.get(name))
            prior[name] = {k: v for k, v in asdict(res).items() if k != "files"} | {
                "files": len(res.files)}
            if fetched.get(name):
                prior[name]["resumed"] = (f"run interrupted on 27 Nov at 06:43 UTC; {len(fetched[name])} document "
                                          "requests from the first run were not repeated (their files are on disk "
                                          "and are not counted in 'files')")
            print(json.dumps(prior[name]), flush=True)
            write_json(result, {"insurers": prior, "log": str(log.relative_to(ROOT))}, script=__file__)
    finally:
        crawler.close()


if __name__ == "__main__":
    main()
