"""Summarise the CDX harvest: year coverage, insurance line, category, liveness."""
import csv
import re
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "manifests" / "cio_manifest.csv"

MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")

# Award subject categories, matched against the (chaotically named) filenames.
CATEGORIES = {
    "health":        r"health|mediclaim|medi-claim|hospital",
    "life_death":    r"death",
    "life_maturity": r"maturity|survival",
    "misselling":    r"mis[\s_-]*sell|misell|miss?elling",
    "motor":         r"motor|vehicle",
    "fire":          r"fire",
    "marine":        r"marine",
    "pa":            r"personal\s*accident|\bpa\b",
    "misc":          r"misc|miscell|miscllan|misclla|miscelleanous|miscellanious",
}


def classify(url: str) -> str:
    name = unquote(url).rsplit("/", 1)[-1].lower()
    for label, pattern in CATEGORIES.items():
        if re.search(pattern, name):
            return label
    return "unclassified"


def line_of_business(url: str) -> str:
    u = unquote(url).lower()
    if "/lic/" in u:
        return "life (book)"
    if "/gic/" in u:
        return "general (book)"
    if re.search(r"life|death|maturity|survival|sell", u):
        return "life"
    if re.search(r"health|mediclaim|motor|fire|marine|accident", u):
        return "general"
    return "unknown"


def year_of(url: str) -> str:
    u = unquote(url)
    m = re.search(r"(20\d{2})", u)
    return m.group(1) if m else "?"


def main() -> None:
    rows = list(csv.DictReader(MANIFEST.open(encoding="utf-8")))
    pdfs = [r for r in rows if r["is_pdf"] == "1"]
    monthwise = [r for r in pdfs if "AwardsMonthwise" in r["original"]]
    books = [r for r in pdfs if "/GIC/" in r["original"] or "/LIC/" in r["original"]]
    reports = [r for r in pdfs if re.search(r"annualreport", r["original"], re.I)]

    def show(title: str, counter: Counter, width: int = 22) -> None:
        print(f"\n{title}")
        print("-" * 52)
        for key, n in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0])):
            bar = "#" * min(n, 40)
            print(f"  {key:<{width}} {n:4d}  {bar}")

    print(f"PDFs: {len(pdfs)}   monthwise: {len(monthwise)}   books: {len(books)}   annual reports: {len(reports)}")

    show("Monthly award bundles by year", Counter(year_of(r["original"]) for r in monthwise))
    show("Monthly award bundles by category", Counter(classify(r["original"]) for r in monthwise))
    show("All award PDFs by line of business", Counter(line_of_business(r["original"]) for r in pdfs))
    show("Snapshot HTTP status", Counter(r["statuscode"] for r in pdfs), width=10)

    sizes = [int(r["length"]) for r in monthwise if r["length"].isdigit()]
    if sizes:
        total_mb = sum(sizes) / 1e6
        print(f"\nMonthly bundle payload: {total_mb:.1f} MB across {len(sizes)} files "
              f"(median {sorted(sizes)[len(sizes)//2]/1000:.0f} KB)")

    print("\nUnclassified filenames (naming is inconsistent, check these by hand):")
    for r in monthwise:
        if classify(r["original"]) == "unclassified":
            print("   ", unquote(r["original"]).rsplit("/", 1)[-1])


if __name__ == "__main__":
    main()
