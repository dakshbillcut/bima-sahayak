"""Do e-Jagriti judgment PDFs carry a text layer?

The last unverified part of open question 3, and it decides whether the
e-Jagriti pipeline needs an OCR stage. Older Indian court PDFs are frequently
scanned, so this is not safe to assume either way.

Search results appear to carry the document both as a path and inline as
base64, so both routes are tried.
"""
from __future__ import annotations

import base64
import binascii
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pymupdf  # noqa: E402

from bima.acquisition.ejagriti import BASE, EJagritiClient  # noqa: E402

OUT_DIR = ROOT / "data" / "raw" / "ejagriti"

#: Fields that might hold the document, in the order worth trying.
BASE64_FIELDS = ("judgmentOrderDocumentBase64", "documentBase64",
                 "judgemtmentDocumentBytea", "orderDocumentBytea")
PATH_FIELDS = ("judgemtmentDocumentPath", "orderDocumentPath")


def decode_base64(value: object) -> bytes | None:
    if not isinstance(value, str) or len(value) < 100:
        return None
    try:
        raw = base64.b64decode(value, validate=False)
    except (binascii.Error, ValueError):
        return None
    return raw if raw.startswith(b"%PDF") else None


def analyse(data: bytes, label: str) -> dict:
    doc = pymupdf.open(stream=data, filetype="pdf")
    pages = range(min(doc.page_count, 10))
    chars = [len(doc[i].get_text("text").strip()) for i in pages]
    sample = doc[0].get_text("text")[:400] if doc.page_count else ""
    result = {
        "label": label,
        "pages": doc.page_count,
        "mean_chars": round(statistics.mean(chars)) if chars else 0,
        "sample": sample,
    }
    doc.close()
    result["text_based"] = result["mean_chars"] > 200
    return result


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    with EJagritiClient() as client:
        commissions = client.commissions()
        delhi = next((c for c in commissions if c.name == "DELHI"), commissions[0])
        print(f"Searching {delhi.name} for cases against insurers ...")

        result = client.search(delhi.commission_id, "INSURANCE", search_type=3)
        if not result.rows:
            print(f"no rows: {result.message}")
            return
        print(f"{len(result.rows)} cases\n")

        checked = 0
        for row in result.rows:
            if checked >= 3:
                break
            case_no = row.get("caseNumber", "?")

            # Route 1: inline base64.
            data, source = None, ""
            for field in BASE64_FIELDS:
                data = decode_base64(row.get(field))
                if data:
                    source = f"inline:{field}"
                    break

            # Route 2: a path we fetch.
            if data is None:
                for field in PATH_FIELDS:
                    path = row.get(field)
                    if not isinstance(path, str) or not path.strip():
                        continue
                    url = path if path.startswith("http") else f"{BASE}/{path.lstrip('/')}"
                    try:
                        resp = client._client.get(url)
                    except Exception as err:  # noqa: BLE001
                        print(f"  {case_no}: {field} fetch failed, {type(err).__name__}")
                        continue
                    if resp.status_code == 200 and resp.content.startswith(b"%PDF"):
                        data, source = resp.content, f"path:{field}"
                        break
                    print(f"  {case_no}: {field} -> HTTP {resp.status_code}, "
                          f"{len(resp.content)}B, not a PDF")

            if data is None:
                present = [k for k in BASE64_FIELDS + PATH_FIELDS if row.get(k)]
                print(f"  {case_no}: no document retrieved. "
                      f"non-empty document fields: {present or 'none'}")
                continue

            info = analyse(data, f"{case_no} via {source}")
            dest = OUT_DIR / f"{case_no.replace('/', '_')}.pdf"
            dest.write_bytes(data)
            checked += 1

            print(f"  {case_no}")
            print(f"     source     {source}")
            print(f"     pages      {info['pages']}")
            print(f"     chars/page {info['mean_chars']}")
            print(f"     TEXT LAYER {'YES' if info['text_based'] else 'NO -> OCR NEEDED'}")
            print(f"     sample     {info['sample'][:200]!r}\n")

        if checked == 0:
            print("\nNo judgment documents could be retrieved from the search response.")
            print("The document fields are probably populated only on a per-case")
            print("detail endpoint, which is the next thing to find.")


if __name__ == "__main__":
    main()
