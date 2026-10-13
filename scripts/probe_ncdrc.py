"""Probe NCDRC, the last unverified claims source in the plan.

The plan lists NCDRC as completely unverified on two counts: whether its
judgments are reachable at all (robots.txt timed out during research), and
whether the PDFs carry a text layer. Older Indian court PDFs are frequently
scanned, and the plan is right not to assume.

NCDRC matters because it is the apex consumer forum: appeals from the State
Commissions e-Jagriti covers, so its judgments are the fully-reasoned end of
the same dispute chain. If they are reachable and text-based they are a better
corpus than the State Commission orders, not a supplement to them.

Checks, in order: is the host up, is there an API like e-Jagriti's, does the
search page expose judgment links, and do the documents have text.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "manifests" / "ncdrc_probe.json"
DEST = ROOT / "data" / "raw" / "ncdrc"

BROWSER = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

HOSTS = [
    "https://ncdrc.nic.in/",
    "https://www.ncdrc.nic.in/",
    "https://ncdrc.nic.in/rop.html",
    "https://cms.nic.in/ncdrcusersWeb/login.do?method=loadFrmLogin",
    "https://e-jagriti.gov.in/",
]

#: Pages that historically listed judgments.
LISTING = [
    "https://ncdrc.nic.in/rop.html",
    "https://ncdrc.nic.in/judgements.html",
    "https://ncdrc.nic.in/Judgement.html",
    "https://ncdrc.nic.in/dailyorder.html",
]

#: e-Jagriti exposes the NCDRC as a commission too. If so, the client already
#: written covers it and nothing new is needed.
EJAGRITI_COMMISSIONS = (
    "https://e-jagriti.gov.in/services/report/report/"
    "getStateCommissionAndCircuitBench"
)


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    findings: dict = {"hosts": [], "listing": [], "ejagriti_has_ncdrc": None}

    with httpx.Client(headers=BROWSER, verify=False, follow_redirects=True,
                      timeout=45) as client:
        print("=== reachability ===")
        for url in HOSTS:
            try:
                r = client.get(url)
                note = f"{r.status_code}  {len(r.content):>8}B"
                findings["hosts"].append({"url": url, "status": r.status_code,
                                          "bytes": len(r.content)})
            except httpx.HTTPError as err:
                note = f"FAIL {type(err).__name__}"
                findings["hosts"].append({"url": url, "error": type(err).__name__})
            print(f"  {note}  {url}")

        print("\n=== judgment listing pages ===")
        for url in LISTING:
            try:
                r = client.get(url)
            except httpx.HTTPError as err:
                print(f"  FAIL {type(err).__name__}  {url}")
                continue
            if r.status_code != 200:
                print(f"  {r.status_code}  {url}")
                continue
            pdfs = [urljoin(url, h) for h in
                    re.findall(r'href\s*=\s*["\']([^"\']+?\.pdf[^"\']*)["\']',
                               r.text, re.I)]
            forms = len(re.findall(r"<form", r.text, re.I))
            print(f"  200  {len(pdfs):3d} PDF links, {forms} form(s)  {url}")
            findings["listing"].append({"url": url, "pdfs": len(pdfs),
                                        "forms": forms, "sample": pdfs[:5]})

            for pdf_url in pdfs[:2]:
                try:
                    pr = client.get(pdf_url, timeout=120)
                except httpx.HTTPError:
                    continue
                if pr.content.startswith(b"%PDF"):
                    DEST.mkdir(parents=True, exist_ok=True)
                    name = pdf_url.rsplit("/", 1)[-1][:80]
                    (DEST / name).write_bytes(pr.content)
                    import pymupdf
                    doc = pymupdf.open(DEST / name)
                    chars = sum(len(doc[i].get_text("text"))
                                for i in range(min(5, doc.page_count)))
                    per_page = chars / max(min(5, doc.page_count), 1)
                    print(f"       {doc.page_count:3d} pages, {per_page:.0f} chars/page, "
                          f"text={'YES' if per_page > 200 else 'NO -> OCR NEEDED'}")
                    doc.close()

        print("\n=== is NCDRC exposed through the e-Jagriti API? ===")
        try:
            r = client.get(EJAGRITI_COMMISSIONS)
            rows = r.json().get("data") or []
            hits = [c for c in rows
                    if re.search(r"(?i)national|ncdrc", c.get("commissionNameEn", ""))]
            findings["ejagriti_has_ncdrc"] = hits
            if hits:
                for c in hits:
                    print(f"  YES  {c['commissionId']}  {c['commissionNameEn']}")
                print("  -> the existing e-Jagriti client already reaches it;"
                      "\n     no separate NCDRC crawler is needed.")
            else:
                print(f"  no NCDRC entry among {len(rows)} commissions")
        except (httpx.HTTPError, ValueError) as err:
            print(f"  FAILED {type(err).__name__}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(findings, indent=2), encoding="utf-8")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
