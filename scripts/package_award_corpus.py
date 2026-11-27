"""B9: package the parsed award corpus for release (nothing is published here).

Writes ``dist/award_corpus/`` (gitignored):

* ``awards.jsonl``: both files combined, each row with ``corpus`` = "2003-2017"
  or "2018-2023", with Aadhaar-shaped and PAN-shaped strings masked in every
  string field (``mask_ids``; lead's decision of 28 Nov 2026, the owner having
  chosen to publish names, phones, addresses and emails as they are). The
  ``n_chars`` field still counts the text before masking;
* ``awards.duckdb``: the same, table ``awards``;
* ``award_duplicates.jsonl``: every id dropped by deduplication and why;
* ``award_sources.csv``: every source PDF with URL, archive URL and sha256;
* ``DATASHEET.md``, ``rebuild_award_corpus.py``;
* ``README.md``: the Hugging Face dataset card, the datasheet under a short
  YAML header (licence "other": no licence granted, research use only);
* ``MANIFEST.json``: sha256 and size of every file, row counts, git commit.

Publishing is the owner's decision (destination, licence, takedown contact);
see docs/PERMISSIONS.md and REPORT_FOR_REVIEW (B9 question).

    BIMA_DATA_ROOT=<data checkout> python scripts/package_award_corpus.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.privacy.redact import AADHAAR, PAN  # noqa: E402  (the patterns the B9 scan used)
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OUT = ROOT / "dist" / "award_corpus"
CARD_HEADER = """---
pretty_name: Indian Insurance Ombudsman awards (Bima Sahayak)
license: other
license_name: "No licence granted; research use only"
language:
- en
size_categories:
- 10K<n<100K
tags:
- legal
- insurance
- india
---

"""


AADHAAR_TOKEN = "[AADHAAR-SHAPED NUMBER REMOVED]"
PAN_TOKEN = "[PAN-SHAPED STRING REMOVED]"
#: A 4-4-4 group right after a hyphen or dash, "/", "X- " or an undecodable character is
#: the tail of a complaint or award number (BHU-L-0029-2021-0301, BHU-L<em dash>0021-2021-0284,
#: IO/KOL/A/LI/2021-2022-0123): kept.
_REFERENCE_TAIL = re.compile("(?:[-/\ufffd\u2013\u2014]|[A-Za-z]-\\s)$")


def mask_ids(text: str) -> tuple[str, dict[str, int]]:
    """Replace Aadhaar-shaped 4-4-4 digit groups and PAN-shaped strings with fixed tokens.

    The patterns are the redactor's (``bima.privacy.redact``), the ones the B9 scan counted.
    """
    n = {"aadhaar_shaped": 0, "pan_shaped": 0}

    def aadhaar(m: re.Match) -> str:
        if _REFERENCE_TAIL.search(m.string[max(0, m.start() - 3):m.start()]):
            return m.group()
        n["aadhaar_shaped"] += 1
        return AADHAAR_TOKEN

    def pan(m: re.Match) -> str:
        n["pan_shaped"] += 1
        return PAN_TOKEN

    return PAN.sub(pan, AADHAAR.sub(aadhaar, text)), n


def mask_row(row: dict) -> tuple[dict, dict[str, int]]:
    """``mask_ids`` over every top-level string field; other fields unchanged."""
    total = {"aadhaar_shaped": 0, "pan_shaped": 0}
    out = {}
    for k, v in row.items():
        if isinstance(v, str):
            v, n = mask_ids(v)
            for key in total:
                total[key] += n[key]
        out[k] = v
    return out, total


def card(datasheet: str) -> str:
    """The dataset card: YAML header, then the datasheet unchanged."""
    return CARD_HEADER + datasheet


def main() -> None:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    masked = {"aadhaar_shaped": 0, "pan_shaped": 0, "records": 0}
    with (OUT / "awards.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        for name, corpus in (("awards.jsonl", "2003-2017"), ("awards_recent.jsonl", "2018-2023")):
            n = 0
            for line in (DATA / name).open(encoding="utf-8"):
                row, hits = mask_row(json.loads(line))
                if any(hits.values()):
                    masked["records"] += 1
                for k, v in hits.items():
                    masked[k] += v
                out.write(json.dumps({"corpus": corpus, **row}, ensure_ascii=False) + "\n")
                n += 1
            counts[corpus] = n
    db = OUT / "awards.duckdb"
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.execute(f"CREATE TABLE awards AS SELECT * FROM read_json_auto("
                f"'{(OUT / 'awards.jsonl').as_posix()}', format='newline_delimited', "
                f"maximum_object_size=67108864)")
    con.close()
    shutil.copy(DATA / "award_duplicates.jsonl", OUT / "award_duplicates.jsonl")
    shutil.copy(ROOT / "data" / "manifests" / "award_sources.csv", OUT / "award_sources.csv")
    shutil.copy(ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md", OUT / "DATASHEET.md")
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    (OUT / "README.md").write_bytes(card(sheet).encode("utf-8"))
    shutil.copy(ROOT / "scripts" / "rebuild_award_corpus.py", OUT / "rebuild_award_corpus.py")
    files = {}
    for f in sorted(OUT.iterdir()):
        if f.name == "MANIFEST.json":
            continue
        h = hashlib.sha256()
        with f.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        files[f.name] = {"bytes": f.stat().st_size, "sha256": h.hexdigest(),
                         "over_50MB": f.stat().st_size > 50 * 2**20}
    manifest = {"rows": counts, "total_rows": sum(counts.values()), "masked": masked, "files": files}
    write_json(OUT / "MANIFEST.json", manifest, script=__file__,
               inputs=[DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    write_json(ROOT / "results" / "b9_package.json", manifest, script=__file__)
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
