"""Recover the PMJAY and CGHS rate tables through the Wayback CDX index.

Direct fetching fails from this network: ``pmjay.gov.in`` and ``cghs.gov.in``
reset the connection outright, and ``nha.gov.in`` serves a 3.8 KB JavaScript
shell with no links in the HTML. The same CDX route that recovered the
Ombudsman archive works here, and has the same advantage: it enumerates what
was ever published rather than what a listing page currently chooses to show.

Ranks candidates by filename, downloads the best, and reports page count and
table density so the extractor can be written against what actually arrived.
"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "raw" / "reference"
OUT = ROOT / "data" / "manifests" / "rate_tables_wayback.json"

CDX = "http://web.archive.org/cdx/search/cdx"
UA = "bima-sahayak-research/0.1 (academic research)"

DOMAINS = {
    "pmjay": ["pmjay.gov.in", "nha.gov.in", "www.pmjay.gov.in"],
    "cghs": ["cghs.gov.in", "cghs.nic.in", "www.cghs.nic.in"],
}

SCORE_TERMS = [
    (r"hbp", 6), (r"health\s*benefit", 6), (r"rate[\s_-]*(list|card)", 6),
    (r"tariff", 5), (r"package[\s_-]*rate", 5), (r"2\.2", 3),
    (r"revised", 2), (r"master", 2), (r"procedure", 3), (r"schedule", 2),
    (r"202[0-5]", 1), (r"annexure", 1),
]

#: Filenames that score well on words but are not the rate schedule.
NEGATIVE_TERMS = [
    (r"guideline", -3), (r"tender", -4), (r"circular", -2), (r"notice", -3),
    (r"advertis", -4), (r"vacanc", -5), (r"recruit", -5), (r"minutes", -3),
    (r"empanel", -2), (r"hospital[\s_-]*list", -3),
]


def score(url: str) -> int:
    lowered = unquote(url).lower()
    total = sum(w for p, w in SCORE_TERMS if re.search(p, lowered))
    total += sum(w for p, w in NEGATIVE_TERMS if re.search(p, lowered))
    return total


def cdx_pdfs(domain: str, retries: int = 4) -> list[dict]:
    params = {
        "url": f"{domain}/*",
        "fl": "original,timestamp,statuscode,length",
        "collapse": "urlkey",
        "filter": "original:.*\\.(pdf|PDF)$",
        "output": "text",
        "limit": "60000",
    }
    url = f"{CDX}?{urllib.parse.urlencode(params)}"
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as resp:
                text = resp.read().decode("utf-8", errors="replace")
            break
        except Exception as err:  # noqa: BLE001
            print(f"    retry {attempt + 1}/{retries}: {type(err).__name__}")
            time.sleep(8 * (attempt + 1))
    else:
        return []

    rows = []
    for line in text.splitlines():
        parts = line.split(" ")
        if len(parts) != 4:
            continue
        rows.append({"original": parts[0], "timestamp": parts[1],
                     "statuscode": parts[2], "length": parts[3]})
    return rows


def fetch(rec: dict, name: str) -> dict | None:
    wayback = f"https://web.archive.org/web/{rec['timestamp']}id_/{rec['original']}"
    try:
        req = urllib.request.Request(wayback, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = resp.read()
    except Exception as err:  # noqa: BLE001
        return {"url": rec["original"], "error": f"{type(err).__name__}: {str(err)[:70]}"}
    if not data.startswith(b"%PDF"):
        return {"url": rec["original"], "error": f"{len(data)}B, not a PDF"}

    DEST.mkdir(parents=True, exist_ok=True)
    fname = unquote(urlparse(rec["original"]).path).rsplit("/", 1)[-1] or "file.pdf"
    for bad in '<>:"|?*':
        fname = fname.replace(bad, "_")
    dest = DEST / f"{name}__{fname}"
    dest.write_bytes(data)
    return {"url": rec["original"], "path": str(dest.relative_to(ROOT)),
            "bytes": len(data)}


def probe(path: Path) -> dict:
    import pymupdf

    doc = pymupdf.open(path)
    pages = min(doc.page_count, 10)
    chars = numbers = 0
    for i in range(pages):
        text = doc[i].get_text("text")
        chars += len(text)
        numbers += len(re.findall(r"\b\d{3,6}\b", text))
    total_pages = doc.page_count
    doc.close()
    return {"pages": total_pages,
            "chars_per_page": round(chars / max(pages, 1)),
            "numbers_per_page": round(numbers / max(pages, 1)),
            "text_based": chars / max(pages, 1) > 200}


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    results: dict[str, dict] = {}
    for name, domains in DOMAINS.items():
        print(f"\n=== {name} ===")
        seen: dict[str, dict] = {}
        for domain in domains:
            rows = cdx_pdfs(domain)
            print(f"  {domain:<24} {len(rows)} PDFs in the archive")
            for r in rows:
                seen.setdefault(r["original"], r)
            time.sleep(3)

        ranked = sorted(seen.values(), key=lambda r: score(r["original"]), reverse=True)
        print(f"\n  top candidates ({len(seen)} distinct PDFs):")
        for r in ranked[:8]:
            size = int(r["length"]) / 1e6 if r["length"].isdigit() else 0
            print(f"    [{score(r['original']):2d}] {size:5.1f}MB  "
                  f"{unquote(r['original'])[:88]}")

        downloaded = []
        for r in ranked[:4]:
            res = fetch(r, name)
            if res and not res.get("error"):
                try:
                    res.update(probe(ROOT / res["path"]))
                except Exception as err:  # noqa: BLE001
                    res["probe_error"] = str(err)[:70]
                print(f"    OK  {res['bytes'] / 1e6:5.1f}MB  {res.get('pages')} pages  "
                      f"{res.get('numbers_per_page')} nums/page  "
                      f"text={res.get('text_based')}")
                downloaded.append(res)
            elif res:
                print(f"    no  {res['error'][:60]}")
            time.sleep(2)

        results[name] = {"n_archived_pdfs": len(seen),
                         "top": [r["original"] for r in ranked[:8]],
                         "downloaded": downloaded}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print(f"\n{'=' * 62}")
    for name, res in results.items():
        print(f"  {name:<8} {len(res['downloaded'])} downloaded "
              f"of {res['n_archived_pdfs']} archived PDFs")
    print(f"  -> {OUT}")


if __name__ == "__main__":
    main()
