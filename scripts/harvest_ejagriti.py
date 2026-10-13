"""Bulk-harvest health-insurance cases from e-Jagriti.

The ombudsman mediclaim digests stop in 2014. e-Jagriti runs from January 2025
and is the only current national source, which matters because the mechanisms
this project models — proportionate deduction, sub-limits, non-payable items —
became widespread *after* the digests end. Proportionate deduction appears as
an explicit denial ground in only 7 of 3,525 ombudsman health awards.

Search by respondent (``serchType=3``) across every commission, for each major
health insurer. The judgment PDF comes back base64-encoded inside the search
response itself, so there is no second request per case.

Resumable: already-downloaded cases are skipped by case number.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.acquisition.ejagriti import EJagritiClient  # noqa: E402

PDF_DIR = ROOT / "data" / "raw" / "ejagriti"
INDEX = ROOT / "data" / "processed" / "ejagriti_cases.jsonl"

#: Insurers to search for as respondent. Health-heavy, plus the four public
#: general insurers who write a large share of India's health cover.
INSURERS = [
    "STAR HEALTH", "NIVA BUPA", "MAX BUPA", "CARE HEALTH", "RELIGARE",
    "HDFC ERGO", "ICICI LOMBARD", "BAJAJ ALLIANZ", "TATA AIG",
    "NEW INDIA", "UNITED INDIA", "NATIONAL INSURANCE", "ORIENTAL INSURANCE",
    "MANIPALCIGNA", "ADITYA BIRLA HEALTH", "SBI GENERAL", "RELIANCE GENERAL",
    "FUTURE GENERALI", "CHOLAMANDALAM", "IFFCO TOKIO", "ROYAL SUNDARAM",
    "UNIVERSAL SOMPO", "GO DIGIT", "ACKO",
]

#: Fields that may carry the judgment document, in the order worth trying.
DOC_FIELDS = ("documentBase64", "judgmentOrderDocumentBase64",
              "judgemtmentDocumentBytea", "orderDocumentBytea")


def decode_pdf(row: dict) -> bytes | None:
    for field in DOC_FIELDS:
        value = row.get(field)
        if not isinstance(value, str) or len(value) < 100:
            continue
        try:
            raw = base64.b64decode(value, validate=False)
        except (binascii.Error, ValueError):
            continue
        if raw.startswith(b"%PDF"):
            return raw
    return None


def safe_name(case_no: str) -> str:
    out = case_no
    for bad in '<>:"|?*/\\ ':
        out = out.replace(bad, "_")
    return out[:120]


def load_seen() -> set[str]:
    if not INDEX.exists():
        return set()
    seen = set()
    for line in INDEX.open(encoding="utf-8"):
        try:
            seen.add(json.loads(line)["caseNumber"])
        except (json.JSONDecodeError, KeyError):
            continue
    return seen


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-date", default="2025-01-01")
    ap.add_argument("--to-date", default="2026-09-16")
    ap.add_argument("--max-pages", type=int, default=10,
                    help="pages per (commission, insurer) query")
    ap.add_argument("--commissions", type=int, default=None,
                    help="limit to the first N commissions, for a smoke test")
    ap.add_argument("--insurers", type=int, default=None)
    ap.add_argument("--delay", type=float, default=0.6)
    ap.add_argument("--no-pdfs", action="store_true",
                    help="index metadata only, skip writing PDFs")
    args = ap.parse_args()

    PDF_DIR.mkdir(parents=True, exist_ok=True)
    INDEX.parent.mkdir(parents=True, exist_ok=True)

    seen = load_seen()
    print(f"{len(seen)} cases already indexed")

    insurers = INSURERS[: args.insurers] if args.insurers else INSURERS
    stats = Counter()
    started = time.perf_counter()

    with EJagritiClient(delay=args.delay) as client:
        commissions = client.commissions()
        if args.commissions:
            commissions = commissions[: args.commissions]
        print(f"{len(commissions)} commissions x {len(insurers)} insurers "
              f"= {len(commissions) * len(insurers)} queries\n")

        with INDEX.open("a", encoding="utf-8") as index_fh:
            for ci, commission in enumerate(commissions, 1):
                found_here = 0
                for insurer in insurers:
                    for page in range(args.max_pages):
                        result = client.search(
                            commission.commission_id, insurer,
                            search_type=3,  # respondent
                            from_date=args.from_date, to_date=args.to_date,
                            page=page, size=30,
                        )
                        if not result.ok:
                            stats["query_failed"] += 1
                            break
                        if not result.rows:
                            break

                        for row in result.rows:
                            case_no = row.get("caseNumber")
                            if not case_no or case_no in seen:
                                stats["duplicate"] += 1
                                continue
                            seen.add(case_no)
                            found_here += 1

                            pdf_path = None
                            if not args.no_pdfs:
                                data = decode_pdf(row)
                                if data:
                                    dest = PDF_DIR / f"{safe_name(case_no)}.pdf"
                                    dest.write_bytes(data)
                                    pdf_path = str(dest.relative_to(ROOT))
                                    stats["pdf_saved"] += 1
                                else:
                                    stats["no_pdf"] += 1

                            # Store metadata without the base64 blobs, which
                            # would make the index file enormous.
                            meta = {k: v for k, v in row.items()
                                    if k not in DOC_FIELDS}
                            meta["_commission"] = commission.name
                            meta["_commission_id"] = commission.commission_id
                            meta["_searched_insurer"] = insurer
                            meta["_pdf_path"] = pdf_path
                            index_fh.write(json.dumps(meta, ensure_ascii=False) + "\n")
                            stats["indexed"] += 1

                        index_fh.flush()
                        time.sleep(args.delay)

                elapsed = time.perf_counter() - started
                print(f"  [{ci:2d}/{len(commissions)}] {commission.name[:28]:<30} "
                      f"+{found_here:4d} new   total {stats['indexed']:5d}   "
                      f"pdfs {stats['pdf_saved']:5d}   {elapsed / 60:.1f} min")

    print(f"\n{'=' * 60}")
    for key, n in stats.most_common():
        print(f"  {key:<16} {n:6d}")
    print(f"  index -> {INDEX}")
    print(f"  pdfs  -> {PDF_DIR}")


if __name__ == "__main__":
    main()
