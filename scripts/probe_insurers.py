"""Find each insurer's policy-wording / CIS download index.

Insurer sites do not share a layout and none of them publish a machine-readable
product list, so the index page has to be located empirically before a crawler
can be written against it. This script tries a set of conventional paths per
insurer, reports which respond, and counts the PDF links on each so we can see
at a glance which page is the real repository.

Output: data/manifests/insurer_index_probe.json
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin

import httpx

ROOT = Path(__file__).resolve().parents[1]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

# Top 15 health insurers by health premium, per the plan.
INSURERS: dict[str, list[str]] = {
    "star_health": [
        "https://www.starhealth.in/policy-wordings/",
        "https://www.starhealth.in/download/",
        "https://www.starhealth.in/health-insurance/",
    ],
    "hdfc_ergo": [
        "https://www.hdfcergo.com/customer-care/downloads",
        "https://www.hdfcergo.com/downloads",
        "https://www.hdfcergo.com/health-insurance",
    ],
    "icici_lombard": [
        "https://www.icicilombard.com/docs",
        "https://www.icicilombard.com/customer-support/download-policy-wordings",
        "https://www.icicilombard.com/health-insurance",
    ],
    "niva_bupa": [
        "https://www.nivabupa.com/customer-service/download-centre.html",
        "https://www.nivabupa.com/health-insurance-plans.html",
        "https://transaction.nivabupa.com/Pages/customer-policy-wordings.aspx",
    ],
    "care_health": [
        "https://www.careinsurance.com/rhicl/policy-wordings",
        "https://www.careinsurance.com/health-insurance-plans.html",
        "https://www.careinsurance.com/customer-service.html",
    ],
    "aditya_birla": [
        "https://www.adityabirlacapital.com/healthinsurance/downloads",
        "https://www.adityabirlacapital.com/healthinsurance/product-brochures",
        "https://www.adityabirlacapital.com/healthinsurance",
    ],
    "bajaj_allianz": [
        "https://www.bajajallianz.com/health-insurance-plans.html",
        "https://www.bajajallianz.com/documents.html",
        "https://www.bajajallianz.com/customer-service/download-center.html",
    ],
    "tata_aig": [
        "https://www.tataaig.com/downloads",
        "https://www.tataaig.com/health-insurance",
        "https://www.tataaig.com/customer-service",
    ],
    "new_india": [
        "https://www.newindia.co.in/portal/readMore/Health",
        "https://www.newindia.co.in/portal/productList/health",
        "https://www.newindia.co.in/",
    ],
    "oriental": [
        "https://orientalinsurance.org.in/en/web/guest/health",
        "https://orientalinsurance.org.in/en/web/guest/downloads",
        "https://orientalinsurance.org.in/",
    ],
    "united_india": [
        "https://uiic.co.in/en/health-policies",
        "https://uiic.co.in/en/downloads",
        "https://uiic.co.in/",
    ],
    "national_insurance": [
        "https://nationalinsurance.nic.co.in/en/health",
        "https://nationalinsurance.nic.co.in/en/downloads",
        "https://nationalinsurance.nic.co.in/",
    ],
    "manipal_cigna": [
        "https://www.manipalcigna.com/download-centre",
        "https://www.manipalcigna.com/health-insurance-plans",
        "https://www.manipalcigna.com/customer-service",
    ],
    "reliance_general": [
        "https://www.reliancegeneral.co.in/insurance/download-center.aspx",
        "https://www.reliancegeneral.co.in/insurance/health-insurance.aspx",
        "https://www.reliancegeneral.co.in/",
    ],
    "sbi_general": [
        "https://www.sbigeneral.in/portal/downloads",
        "https://www.sbigeneral.in/health-insurance",
        "https://www.sbigeneral.in/",
    ],
}

PDF_RE = re.compile(r'href\s*=\s*["\']([^"\']+\.pdf[^"\']*)["\']', re.I)
CIS_RE = re.compile(r"cis|customer[\s_-]*information", re.I)
WORDING_RE = re.compile(r"policy[\s_-]*wording|wording|terms", re.I)


def probe(name: str, url: str) -> dict:
    out = {"insurer": name, "url": url, "status": None, "bytes": 0,
           "pdf_links": 0, "cis_links": 0, "wording_links": 0, "sample": [], "error": None}
    try:
        with httpx.Client(headers={"User-Agent": UA}, verify=False,
                          follow_redirects=True, timeout=45) as client:
            r = client.get(url)
        out["status"] = r.status_code
        out["bytes"] = len(r.content)
        if r.status_code != 200:
            return out
        hrefs = [urljoin(url, h) for h in PDF_RE.findall(r.text)]
        out["pdf_links"] = len(hrefs)
        out["cis_links"] = sum(1 for h in hrefs if CIS_RE.search(h))
        out["wording_links"] = sum(1 for h in hrefs if WORDING_RE.search(h))
        out["sample"] = hrefs[:8]
    except Exception as err:  # noqa: BLE001 - probing many hosts, report don't raise
        out["error"] = f"{type(err).__name__}: {err}"
    return out


def main() -> None:
    tasks = [(name, url) for name, urls in INSURERS.items() for url in urls]
    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(probe, n, u) for n, u in tasks]
        for fut in as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: (r["insurer"], -(r["pdf_links"] or 0)))
    out_path = ROOT / "data" / "manifests" / "insurer_index_probe.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"{'insurer':<20} {'st':>4} {'pdfs':>5} {'cis':>4} {'word':>5}  url")
    print("-" * 110)
    for r in results:
        status = r["status"] if r["status"] else (r["error"] or "")[:14]
        print(f"{r['insurer']:<20} {str(status):>4} {r['pdf_links']:>5} "
              f"{r['cis_links']:>4} {r['wording_links']:>5}  {r['url'][:60]}")

    reachable = {r["insurer"] for r in results if r["status"] == 200}
    with_pdfs = {r["insurer"] for r in results if r["pdf_links"] > 0}
    print(f"\nreachable: {len(reachable)}/{len(INSURERS)}   "
          f"with PDF links on a probed page: {len(with_pdfs)}/{len(INSURERS)}")
    print(f"-> {out_path}")


if __name__ == "__main__":
    import warnings
    warnings.filterwarnings("ignore")
    main()
