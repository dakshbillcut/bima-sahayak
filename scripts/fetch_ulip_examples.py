"""A7: fetch insurers' own published worked examples of a benefit illustration.

Why: BUILD_PLAN V4 step 2 asks for real illustrations from insurer websites.
A scan of the 2,525 held life PDFs (``data/raw/life_wordings``: policy
documents and CIS) found no filled-in illustration: they cite "refer Benefit
Illustration" but do not carry one. Customer illustrations uploaded to
document-sharing sites carry personal details and are not used. What insurers
publish themselves are explainer pages that walk through a sample
illustration, and those are fetched here.

Rules kept (lead brief, BUILD_PLAN section 3): insurers' own sites only, no
aggregators, nothing from irdai.gov.in; robots.txt first with an honest agent
(``bima.acquisition.polite``); 2 seconds between requests; every request a
row in ``data/ulip/fetch_log.csv``; a host that blocks is not retried. No form
is filled and no personal data is sent.

    python scripts/fetch_ulip_examples.py        # writes data/raw/ulip_examples/
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.polite import PoliteCrawler  # noqa: E402

#: Found by one web search on 27 Nov 2026 ("benefit illustration" ULIP ...),
#: keeping only insurers' own domains.
URLS = {
    "bajaj_life": "https://www.bajajlifeinsurance.com/life-insurance-guide/ulip/how-to-read-ulip-benefit-illustration.html",
    "canara_hsbc_life": "https://www.canarahsbclife.com/blog/ulip/how-to-read-the-benefit-illustration-of-your-ulip-plan",
    "tata_aia_life": "https://www.tataaia.com/blogs/ulip/how-to-read-benefit-illustration-of-ulip-plan.html",
    "aviva_life": "https://www.avivaindia.com/insurance-guide/ulip/how-to-read-and-understand-the-benefit-illustration-of-a-ulip",
    "indiafirst_life": "https://www.indiafirstlife.com/knowledge-center/ulip-plans/how-to-read-ulip-benefit-illustration",
}
OUT = ROOT / "data" / "raw" / "ulip_examples"
LOG = ROOT / "data" / "ulip" / "fetch_log.csv"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    crawler = PoliteCrawler(LOG)
    saved = {}
    try:
        for insurer, url in URLS.items():
            base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
            rp, verdict = crawler.robots(insurer, base)
            if rp is None:
                print(f"{insurer}: blocked ({verdict})")
                saved[insurer] = {"url": url, "status": "blocked", "robots": verdict}
                continue
            if not rp.can_fetch(crawler.client.headers["User-Agent"], url):
                crawler._row(insurer, url, "html", "skipped", 0, "", "disallowed", "")
                print(f"{insurer}: disallowed by robots.txt")
                saved[insurer] = {"url": url, "status": "disallowed", "robots": verdict}
                continue
            r = crawler._get(insurer, url, "html", "allowed")
            if r is None or r.status_code != 200:
                saved[insurer] = {"url": url, "status": getattr(r, "status_code", "error"),
                                  "robots": verdict}
                print(f"{insurer}: HTTP {getattr(r, 'status_code', 'error')}")
                continue
            path = OUT / f"{insurer}.html"
            path.write_bytes(r.content)
            saved[insurer] = {"url": url, "status": 200, "robots": verdict,
                              "file": path.name, "bytes": len(r.content),
                              "sha256": hashlib.sha256(r.content).hexdigest()}
            print(f"{insurer}: saved {len(r.content):,} bytes")
    finally:
        crawler.close()
    (OUT / "_index.json").write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8",
                                     newline="\n")


if __name__ == "__main__":
    main()
