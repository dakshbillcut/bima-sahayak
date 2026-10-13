"""Download the harvested CIS documents and classify them by their content.

Filename-based health detection is unreliable and systematically biased. Public
insurers name products by acronym — IHIP, FMP, YHIP, ASP-N, NMPP — so a
filename regex finds the retail products with marketing names and misses the
government-insurer catalogue almost entirely. That is exactly the wrong half to
lose: New India, United India, National and Oriental write a large share of
India's health cover.

Opening the file settles it. A CIS states its product name and line of
business on page one, so content classification is both cheaper and more
honest than an ever-growing list of guessed acronyms.
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pymupdf  # noqa: E402

from bima.acquisition.download import run as download_run  # noqa: E402

MANIFEST = ROOT / "data" / "manifests" / "insurer_docs_manifest.csv"
CIS_MANIFEST = ROOT / "data" / "manifests" / "cis_manifest.csv"
DEST = ROOT / "data" / "raw" / "cis"
OUT = ROOT / "data" / "manifests" / "cis_classified.csv"

# Content signals. Health cover is identified by the machinery only health
# policies have: room rent, pre/post hospitalisation, sum insured with waiting
# periods, the IRDAI standard exclusion codes.
HEALTH_SIGNALS = [
    re.compile(r"(?i)room\s*rent"),
    re.compile(r"(?i)pre[\s-]*hospitali[sz]ation"),
    re.compile(r"(?i)post[\s-]*hospitali[sz]ation"),
    re.compile(r"(?i)day\s*care\s*(?:procedure|treatment)"),
    re.compile(r"(?i)pre[\s-]*existing\s+disease"),
    re.compile(r"(?i)\bExcl\d{2}\b"),
    re.compile(r"(?i)cashless|third\s+party\s+administrator|\bTPA\b"),
    re.compile(r"(?i)\bAYUSH\b"),
    re.compile(r"(?i)health\s+insurance|mediclaim"),
    re.compile(r"(?i)sum\s+insured"),
]

# Signals that this is a different line of business entirely.
NON_HEALTH_SIGNALS = [
    re.compile(r"(?i)own\s+damage|third\s+party\s+liability\s+.{0,30}vehicle"),
    re.compile(r"(?i)insured\s+declared\s+value|\bIDV\b"),
    re.compile(r"(?i)registration\s+number\s+of\s+the\s+vehicle|\bRTO\b"),
    re.compile(r"(?i)two\s+wheeler|private\s+car|commercial\s+vehicle|goods\s+carrying"),
    re.compile(r"(?i)trip|baggage|passport|visa"),
    re.compile(r"(?i)fire\s+and\s+allied\s+peril|burglary"),
]

# A UIN's line-of-business segment is authoritative when present:
# HLI/HLP = health indemnity, PA = personal accident, TI = travel.
UIN_RE = re.compile(r"\b([A-Z]{3,5})(HL|HI|PA|TI|MO|FI)([A-Z]{0,3})(\d{5})V(\d{6})\b")


def read_text(path: Path, max_pages: int = 4) -> str:
    doc = pymupdf.open(path)
    text = "\n".join(doc[i].get_text("text") for i in range(min(max_pages, doc.page_count)))
    doc.close()
    return text


def classify_content(text: str) -> tuple[str, int, int, str | None]:
    """Return (verdict, health_hits, non_health_hits, uin)."""
    health = sum(1 for p in HEALTH_SIGNALS if p.search(text))
    non_health = sum(1 for p in NON_HEALTH_SIGNALS if p.search(text))
    uin_match = UIN_RE.search(text.upper())
    uin = uin_match.group(0) if uin_match else None

    if uin_match:
        segment = uin_match.group(2)
        if segment in ("HL", "HI"):
            return "health", health, non_health, uin
        if segment in ("MO", "FI", "TI"):
            return "not_health", health, non_health, uin

    if health >= 4 and health > non_health:
        return "health", health, non_health, uin
    if non_health >= 2 and non_health >= health:
        return "not_health", health, non_health, uin
    return "uncertain", health, non_health, uin


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    rows = [r for r in csv.DictReader(MANIFEST.open(encoding="utf-8"))
            if r["doc_type"] == "cis"]
    print(f"{len(rows)} CIS documents in the manifest")

    CIS_MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with CIS_MANIFEST.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[*rows[0].keys(), "is_pdf"])
        w.writeheader()
        for r in rows:
            w.writerow({**r, "is_pdf": "1"})

    download_run(CIS_MANIFEST, DEST, url_col="url", wayback_col=None, workers=6)

    from bima.acquisition.download import safe_name

    results: list[dict] = []
    for r in rows:
        path = DEST / safe_name(r["url"])
        if not path.exists() or path.stat().st_size == 0:
            continue
        try:
            text = read_text(path)
        except Exception as err:  # noqa: BLE001
            results.append({**r, "verdict": "unreadable", "note": str(err)[:80]})
            continue
        verdict, health, non_health, uin = classify_content(text)
        results.append({
            "insurer": r["insurer"], "filename": r["filename"], "url": r["url"],
            "filename_says_health": r["is_health"],
            "verdict": verdict, "health_hits": health, "non_health_hits": non_health,
            "uin": uin or "", "chars": len(text),
            "text_based": int(len(text) > 500),
        })

    if not results:
        print("nothing downloaded")
        return

    with OUT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(results[0].keys()))
        w.writeheader()
        w.writerows(results)

    verdicts = Counter(r.get("verdict") for r in results)
    print(f"\n{'verdict':<14} {'count':>6}")
    print("-" * 24)
    for k, n in verdicts.most_common():
        print(f"  {str(k):<12} {n:>6}")

    health_rows = [r for r in results if r.get("verdict") == "health"]
    print(f"\nhealth CIS by insurer ({len(health_rows)} total)")
    print("-" * 40)
    for insurer, n in Counter(r["insurer"] for r in health_rows).most_common():
        print(f"  {insurer:<24} {n:>4}")

    # The point of the exercise: how much did the filename heuristic miss?
    missed = [r for r in health_rows if r.get("filename_says_health") == "0"]
    scanned = [r for r in results if r.get("text_based") == 0]
    print(f"\n  filename heuristic MISSED {len(missed)} genuine health CIS "
          f"({len(missed) / max(len(health_rows), 1):.0%} of them)")
    for r in missed[:12]:
        print(f"     {r['insurer']:<20} {r['filename'][:56]}")
    if scanned:
        print(f"\n  WARNING: {len(scanned)} CIS have no text layer -> OCR needed for those")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
