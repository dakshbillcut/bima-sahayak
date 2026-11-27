"""Fetch a few insurers' own health claim forms (lead prompt L8(c)).

    python scripts/fetch_claim_forms.py

Three insurers, one form each, from the insurer's own site only (no
aggregators). The addresses were found on the insurers' own pages by the
project's earlier polite crawls (``data/manifests/insurer_docs_all.csv``,
column ``found_on``); nothing here searches or follows links.

Rules kept, through ``bima.acquisition.polite.PoliteCrawler``: robots.txt is
read first with an honest User-Agent and a disallowed path is not fetched; one
request every two seconds; every request is a row in the log; a 403, 429 or
503, or a robots.txt answered with a firewall page, stops that insurer.

Writes the PDFs to ``data/raw/claim_forms/`` (gitignored) and the log to
``data/manifests/claim_forms_log.csv``. The field-by-field comparison with
IRDAI's Annexure 30 is in ``docs/REGULATORY_FINDINGS.md``.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.polite import BLOCK, USER_AGENT, PoliteCrawler  # noqa: E402
from bima.runprov import write_json  # noqa: E402

OUT_DIR = ROOT / "data" / "raw" / "claim_forms"
LOG = ROOT / "data" / "manifests" / "claim_forms_log.csv"
SUMMARY = ROOT / "results" / "claim_forms_fetch.json"

#: (insurer, page the link was found on, form URL), all on the insurer's own host.
FORMS = [
    ("national_insurance",
     "https://nationalinsurance.nic.co.in/products/all-products/health/national-mediclaim-policy-individual-plan",
     "https://nationalinsurance.nic.co.in/sites/default/files/2026-04/NMP%20Claim%20Form.pdf"),
    ("bajaj_allianz",
     "https://www.bajajallianz.com/health-insurance-plans.html",
     "https://www.bajajgeneralinsurance.com/download-documents/claim/ReimbursementFormA+B2013-editable.pdf"),
    ("aditya_birla_health",
     "https://www.adityabirlacapital.com/healthinsurance/",
     "https://www.adityabirlacapital.com/healthinsurance/assets/pdf/Claim-Form-Part-A.pdf"),
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    crawler = PoliteCrawler(LOG, delay=2.0)
    rows = []
    try:
        for insurer, found_on, url in FORMS:
            row = {"insurer": insurer, "url": url, "found_on": found_on}
            rp, why = crawler.robots(insurer, url)
            row["robots"] = why
            if rp is None:
                row["status"] = "blocked: " + why
                rows.append(row)
                continue
            if not rp.can_fetch(USER_AGENT, url):
                crawler._row(insurer, url, "pdf", "skipped", 0, "", "disallowed", "")
                row["status"] = "disallowed by robots.txt; not fetched"
                rows.append(row)
                continue
            r = crawler._get(insurer, url, "pdf", "allowed")
            if r is None:
                row["status"] = "network error"
            elif r.status_code in BLOCK:
                row["status"] = f"blocked ({r.status_code}); stopped for this insurer"
            elif r.status_code != 200 or not r.content.startswith(b"%PDF"):
                row["status"] = f"no PDF (HTTP {r.status_code}, {r.headers.get('content-type')})"
            else:
                sha = hashlib.sha256(r.content).hexdigest()
                name = f"{insurer}__{url.rsplit('/', 1)[-1].replace('%20', '_').replace('+', '_')}"
                (OUT_DIR / name).write_bytes(r.content)
                row.update(status="saved", file=f"data/raw/claim_forms/{name}",
                           bytes=len(r.content), sha256=sha)
            rows.append(row)
            print(json.dumps(row))
    finally:
        crawler.close()
    write_json(SUMMARY, {"user_agent": USER_AGENT, "delay_seconds": 2.0, "forms": rows},
               script=__file__, inputs=[])


if __name__ == "__main__":
    main()
