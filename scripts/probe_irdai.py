"""Probe IRDAI for the product registry and the document repository.

The best remaining access path, and a completely different one. Insurer sites
are the problem: three of the largest refuse httpx *and* headless Chromium
with an enterprise WAF. IRDAI is the regulator, publishes the authoritative
list of every approved product with its UIN, and has no reason to fingerprint
automation.

The plan notes `irdai.gov.in` is robots-disallowed while `old.irdai.gov.in`
works, so both are probed and the robots position is reported rather than
guessed at.

What we want, in order:
  1. the UIN register — every approved life and health product
  2. per-product document links, if the register carries them
  3. the circulars that back the reference tables already hand-keyed
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin

import httpx

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "manifests" / "irdai_probe.json"

BROWSER = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

HOSTS = ["https://old.irdai.gov.in/", "https://irdai.gov.in/",
         "https://www.irdai.gov.in/", "https://policyholder.gov.in/"]

#: Pages that historically carried the product / UIN listings.
CANDIDATES = [
    # old portal, ADMINCMS layout
    "https://old.irdai.gov.in/ADMINCMS/cms/frmGeneral_List.aspx?DF=LP&mid=14.2",
    "https://old.irdai.gov.in/ADMINCMS/cms/frmGeneral_List.aspx?DF=HP&mid=14.2",
    "https://old.irdai.gov.in/ADMINCMS/cms/NormalData_Layout.aspx?page=PageNo129&mid=14.2",
    "https://old.irdai.gov.in/ADMINCMS/cms/Home.aspx",
    # new portal
    "https://irdai.gov.in/life-products",
    "https://irdai.gov.in/health-products",
    "https://irdai.gov.in/document-detail?documentId=",
    "https://policyholder.gov.in/life-insurance-products",
    "https://policyholder.gov.in/health-insurance-products",
    "https://policyholder.gov.in/web/guest/list-of-products",
]

UIN_PAT = re.compile(r"\b([A-Z]{3,5}[A-Z0-9]{0,4}\d{5}V\d{6})\b")


def robots(client: httpx.Client, host: str) -> str:
    try:
        r = client.get(urljoin(host, "/robots.txt"), timeout=30)
        if r.status_code != 200:
            return f"HTTP {r.status_code}"
        body = r.text[:400].replace("\n", " | ")
        return body
    except httpx.HTTPError as err:
        return f"{type(err).__name__}"


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    findings: dict = {"hosts": [], "pages": [], "robots": {}}

    with httpx.Client(headers=BROWSER, verify=False, follow_redirects=True,
                      timeout=60) as client:
        print("=== reachability ===")
        for host in HOSTS:
            try:
                r = client.get(host)
                print(f"  {r.status_code}  {len(r.content):>9,}B  {host}")
                findings["hosts"].append(
                    {"host": host, "status": r.status_code, "bytes": len(r.content)})
            except httpx.HTTPError as err:
                print(f"  FAIL {type(err).__name__:<18}  {host}")
                findings["hosts"].append({"host": host, "error": type(err).__name__})

        print("\n=== robots.txt ===")
        for host in HOSTS:
            pos = robots(client, host)
            findings["robots"][host] = pos
            print(f"  {host}\n      {pos[:180]}")

        print("\n=== candidate product / UIN pages ===")
        for url in CANDIDATES:
            try:
                r = client.get(url)
            except httpx.HTTPError as err:
                print(f"  FAIL {type(err).__name__:<16}  {url[:72]}")
                continue
            if r.status_code != 200:
                print(f"  {r.status_code}  {url[:72]}")
                continue

            text = r.text
            pdfs = re.findall(r'href\s*=\s*["\']([^"\']+?\.(?:pdf|xls|xlsx)[^"\']*)["\']',
                              text, re.I)
            uins = set(UIN_PAT.findall(text.upper()))
            tables = len(re.findall(r"<table", text, re.I))
            print(f"  200  {len(pdfs):4d} docs, {len(uins):4d} UINs, "
                  f"{tables:2d} tables, {len(text):>8,} chars  {url[:60]}")
            findings["pages"].append({
                "url": url, "docs": len(pdfs), "uins": len(uins),
                "tables": tables, "chars": len(text),
                "sample_docs": [urljoin(url, p) for p in pdfs[:6]],
                "sample_uins": sorted(uins)[:6],
            })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(findings, indent=2), encoding="utf-8")

    best = sorted(findings["pages"], key=lambda p: -(p["uins"] + p["docs"]))
    print("\n" + "=" * 70)
    if best and (best[0]["uins"] or best[0]["docs"]):
        print("  most promising:")
        for p in best[:3]:
            print(f"    {p['uins']:4d} UINs, {p['docs']:4d} docs  {p['url'][:64]}")
            for u in p["sample_uins"][:3]:
                print(f"        UIN {u}")
            for d in p["sample_docs"][:3]:
                print(f"        doc {d[:80]}")
    else:
        print("  no page yielded UINs or document links")
    print(f"\n  -> {OUT}")


if __name__ == "__main__":
    main()
