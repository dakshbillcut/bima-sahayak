"""Check whether the e-Jagriti harvest delivers what the ombudsman corpus lacks.

The premise for harvesting it is specific and testable: proportionate
deduction, sub-limits and non-payable items are the mechanisms this project
models, and they appear in only 7 of 3,525 ombudsman health awards because
those digests end in 2014, before the mechanisms spread.

If e-Jagriti's 2025 judgments do not carry them either, the harvest is not
worth continuing and the claim should be dropped. This measures it rather than
assuming it.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pymupdf  # noqa: E402

from bima.parsing.award_parser import classify_grounds, classify_outcome  # noqa: E402

INDEX = ROOT / "data" / "processed" / "ejagriti_cases.jsonl"
PDF_DIR = ROOT / "data" / "raw" / "ejagriti"

HEALTH_HINT = re.compile(
    r"(?i)mediclaim|health\s+insurance|hospitali[sz]ation|room\s+rent|"
    r"pre[\s-]*existing|cashless|TPA|sum\s+insured|discharge\s+summary")

MECHANISMS = {
    "proportionate_deduction": re.compile(
        r"(?i)proportionate\s+deduct|proportionately\s+reduc|room\s+rent\s+(?:limit|cap)"),
    "sub_limit": re.compile(r"(?i)sub[\s-]*limit|capping\s+on"),
    "non_payable_items": re.compile(
        r"(?i)non[\s-]*payable|non[\s-]*medical\s+(?:item|expense)|consumable"),
    "co_payment": re.compile(r"(?i)co[\s-]*pay(?:ment)?"),
    "pre_existing": re.compile(r"(?i)pre[\s-]*existing|\bPED\b"),
    "waiting_period": re.compile(r"(?i)waiting\s+period"),
    "cashless_denied": re.compile(r"(?i)cashless\s+.{0,30}(?:denied|rejected|refus)"),
}


def read_pdf(path: Path, max_pages: int = 20) -> str:
    doc = pymupdf.open(path)
    text = "\n".join(doc[i].get_text("text")
                     for i in range(min(max_pages, doc.page_count)))
    doc.close()
    return text


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    if not INDEX.exists():
        print(f"no index at {INDEX}; run scripts/harvest_ejagriti.py")
        return

    rows = [json.loads(line) for line in INDEX.open(encoding="utf-8")]
    print(f"{len(rows)} cases indexed")
    print(f"{len({r['_commission'] for r in rows})} commissions represented")

    by_insurer = Counter(r["_searched_insurer"] for r in rows)
    print("\ncases by insurer searched (top 12):")
    for name, n in by_insurer.most_common(12):
        print(f"   {name:<22} {n:4d}")

    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    print(f"\n{len(pdfs)} judgment PDFs on disk")
    if not pdfs:
        return

    health = 0
    scanned = 0
    mechanisms = Counter()
    outcomes = Counter()
    grounds = Counter()
    chars: list[int] = []

    for path in pdfs:
        try:
            text = read_pdf(path)
        except Exception:  # noqa: BLE001
            continue
        chars.append(len(text))
        if len(text) < 500:
            scanned += 1
            continue
        if HEALTH_HINT.search(text):
            health += 1
        for name, pattern in MECHANISMS.items():
            if pattern.search(text):
                mechanisms[name] += 1
        outcome, _ = classify_outcome(text)
        outcomes[outcome.value] += 1
        grounds.update(g.value for g in classify_grounds(text))

    usable = len(chars) - scanned
    print(f"  text-based: {usable}/{len(chars)}  "
          f"(median {sorted(chars)[len(chars) // 2]} chars)")
    print(f"  health-related: {health} ({health / max(usable, 1):.0%} of usable)")

    print("\nMECHANISM COVERAGE — the reason for harvesting this source")
    print("-" * 62)
    print(f"  {'mechanism':<28} {'cases':>6} {'share':>8}   ombudsman")
    ombudsman_counts = {
        "proportionate_deduction": "7 / 3,525",
        "sub_limit": "18 / 3,525",
        "non_payable_items": "28 / 3,525",
    }
    for name in MECHANISMS:
        n = mechanisms[name]
        note = ombudsman_counts.get(name, "")
        print(f"  {name:<28} {n:>6} {n / max(usable, 1):>7.0%}   {note}")

    print("\noutcome (rules tuned on ombudsman prose, so treat as indicative)")
    print("-" * 62)
    for name, n in outcomes.most_common():
        print(f"  {name:<28} {n:>6} {n / max(usable, 1):>7.0%}")

    print("\ndenial grounds detected")
    print("-" * 62)
    for name, n in grounds.most_common(10):
        print(f"  {name:<28} {n:>6}")


if __name__ == "__main__":
    main()
