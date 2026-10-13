"""Locate and fetch the PMJAY HBP and CGHS rate tables.

Two reference tables the plan needs and that exist only as PDFs:

  PMJAY HBP 2022   ~1,949 procedures with National Reference Price and
                   Tier X/Y/Z rates
  CGHS rates       ~2,584 procedures on a stable code system (LB###, RI###)

They matter because a hospital bill can only be checked against *something*.
Without a reference price, "is this charge reasonable?" has no answer, and
package-rate disputes are a large share of cashless denials.

Neither site publishes a stable direct link, so this probes the listing pages
for PDF links, ranks them by how much they look like the rate schedule, and
downloads the best candidates. It reports what it found rather than assuming a
URL that will rot.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "raw" / "reference"
OUT = ROOT / "data" / "manifests" / "rate_tables.json"

BROWSER = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

LISTING_PAGES = {
    "pmjay": [
        "https://nha.gov.in/PM-JAY",
        "https://pmjay.gov.in/resources/hbp",
        "https://nha.gov.in/HBP",
        "https://pmjay.gov.in/",
        "https://nha.gov.in/",
    ],
    "cghs": [
        "https://cghs.gov.in/index.php?lang=1&level=1&sublinkid=5762&lid=3657",
        "https://cghs.gov.in/",
        "https://cghs.nic.in/",
        "https://dghs.gov.in/",
    ],
}

#: Direct candidates worth trying before crawling.
DIRECT = {
    "pmjay": [
        "https://nha.gov.in/img/resources/HBP-2.2-manual.pdf",
        "https://pmjay.gov.in/sites/default/files/2022-09/HBP-2.2_0.pdf",
    ],
    "cghs": [
        "https://cghs.gov.in/ShowContentL2.aspx?id=1208",
    ],
}

SCORE_TERMS = [
    (r"hbp", 5), (r"health\s*benefit\s*package", 5), (r"2\.?2", 2),
    (r"rate\s*list", 5), (r"rate\s*card", 4), (r"tariff", 4),
    (r"package", 3), (r"procedure", 3), (r"revised", 2), (r"master", 2),
    (r"cghs", 3), (r"2022|2023|2024|2025", 1),
]


def score_link(url: str) -> int:
    lowered = url.lower()
    return sum(w for pattern, w in SCORE_TERMS if re.search(pattern, lowered))


def find_pdfs(client: httpx.Client, page: str) -> list[str]:
    try:
        resp = client.get(page)
    except httpx.HTTPError:
        return []
    if resp.status_code != 200:
        return []
    hrefs = re.findall(r'href\s*=\s*["\']([^"\']+?\.pdf[^"\']*)["\']', resp.text, re.I)
    return [urljoin(page, h.strip()) for h in hrefs]


def download(client: httpx.Client, url: str, name: str) -> dict | None:
    try:
        resp = client.get(url, timeout=300)
    except httpx.HTTPError as err:
        return {"url": url, "error": f"{type(err).__name__}: {str(err)[:80]}"}
    if resp.status_code != 200 or not resp.content.startswith(b"%PDF"):
        return {"url": url, "error": f"HTTP {resp.status_code}, "
                                     f"{len(resp.content)}B, not a PDF"}
    DEST.mkdir(parents=True, exist_ok=True)
    fname = urlparse(url).path.rsplit("/", 1)[-1] or f"{name}.pdf"
    dest = DEST / f"{name}__{fname}"
    dest.write_bytes(resp.content)
    return {"url": url, "path": str(dest.relative_to(ROOT)),
            "bytes": len(resp.content)}


def probe_pdf(path: Path) -> dict:
    """Page count, whether it has a text layer, and how table-like it is."""
    import pymupdf

    doc = pymupdf.open(path)
    pages = min(doc.page_count, 8)
    chars = 0
    numbers = 0
    for i in range(pages):
        text = doc[i].get_text("text")
        chars += len(text)
        numbers += len(re.findall(r"\b\d{3,6}\b", text))
    doc.close()
    return {
        "pages": doc.page_count,
        "chars_per_page": round(chars / max(pages, 1)),
        "numbers_per_page": round(numbers / max(pages, 1)),
        "text_based": chars / max(pages, 1) > 200,
    }


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    results: dict[str, dict] = {}
    with httpx.Client(headers=BROWSER, verify=False, follow_redirects=True,
                      timeout=90) as client:
        for name in LISTING_PAGES:
            print(f"\n=== {name} ===")
            candidates: list[str] = list(DIRECT.get(name, []))

            for page in LISTING_PAGES[name]:
                found = find_pdfs(client, page)
                if found:
                    print(f"  {page[:64]} -> {len(found)} PDF links")
                    candidates.extend(found)
                else:
                    print(f"  {page[:64]} -> none")

            ranked = sorted(set(candidates), key=score_link, reverse=True)[:6]
            print("\n  top candidates by name score:")
            for url in ranked:
                print(f"    [{score_link(url):2d}] {url[:96]}")

            downloaded = []
            for url in ranked[:3]:
                res = download(client, url, name)
                if res and not res.get("error"):
                    try:
                        res.update(probe_pdf(ROOT / res["path"]))
                    except Exception as err:  # noqa: BLE001
                        res["probe_error"] = str(err)[:80]
                    print(f"    OK  {res['bytes'] / 1e6:5.1f} MB  "
                          f"{res.get('pages', '?')} pages  "
                          f"text={res.get('text_based')}  {url[:60]}")
                    downloaded.append(res)
                elif res:
                    print(f"    no  {res['error'][:50]}  {url[:60]}")
            results[name] = {"candidates": ranked, "downloaded": downloaded}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"\n{'=' * 60}")
    for name, res in results.items():
        got = res["downloaded"]
        print(f"  {name:<8} {len(got)} PDF(s) downloaded")
        for d in got:
            print(f"     {d['path']}  {d.get('pages')} pages, "
                  f"{d.get('numbers_per_page')} numbers/page")
    print(f"  -> {OUT}")
    print("\n  Next: table extraction. numbers/page indicates how table-dense")
    print("  each PDF is, which decides whether camelot or pdfplumber is the")
    print("  right tool before anyone writes an extractor.")


if __name__ == "__main__":
    main()
