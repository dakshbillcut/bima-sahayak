"""B9: package the parsed award corpus for release (nothing is published here).

Writes ``dist/award_corpus/`` (gitignored):

* ``awards.jsonl``: both files combined, each row with ``corpus`` = "2003-2017"
  or "2018-2023";
* ``awards.duckdb``: the same, table ``awards``;
* ``award_duplicates.jsonl``: every id dropped by deduplication and why;
* ``award_sources.csv``: every source PDF with URL, archive URL and sha256;
* ``DATASHEET.md``, ``rebuild_award_corpus.py``;
* ``README.md``: the Hugging Face dataset card, the datasheet under a short
  YAML header (no licence field: the licence is still the owner's to decide);
* ``MANIFEST.json``: sha256 and size of every file, row counts, git commit.

Publishing is the owner's decision (destination, licence, takedown contact);
see docs/PERMISSIONS.md and REPORT_FOR_REVIEW (B9 question).

    BIMA_DATA_ROOT=<data checkout> python scripts/package_award_corpus.py
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
OUT = ROOT / "dist" / "award_corpus"
CARD_HEADER = """---
pretty_name: Indian Insurance Ombudsman awards (Bima Sahayak)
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


def card(datasheet: str) -> str:
    """The dataset card: YAML header, then the datasheet unchanged."""
    return CARD_HEADER + datasheet


def main() -> None:
    import duckdb

    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    with (OUT / "awards.jsonl").open("w", encoding="utf-8") as out:
        for name, corpus in (("awards.jsonl", "2003-2017"), ("awards_recent.jsonl", "2018-2023")):
            n = 0
            for line in (DATA / name).open(encoding="utf-8"):
                row = json.loads(line)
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
    manifest = {"rows": counts, "total_rows": sum(counts.values()), "files": files}
    write_json(OUT / "MANIFEST.json", manifest, script=__file__,
               inputs=[DATA / "awards.jsonl", DATA / "awards_recent.jsonl"])
    write_json(ROOT / "results" / "b9_package.json", manifest, script=__file__)
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
