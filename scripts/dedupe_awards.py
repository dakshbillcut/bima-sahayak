"""Deduplicate the award corpus (owner's decision, 14 Oct 2026).

Two kinds of duplicate, both exact:

* **repeated rows**: the same ``award_id`` on more than one row
  (``awards.jsonl``: 2,629 extra rows, mostly life books parsed twice);
* **the same award under two ids**: identical ``full_text`` (whitespace and
  case normalised) under different ids. Every such group shares one case
  number. Most come from a book held twice under different filename casing
  (``MediClaim-Book14.pdf`` / ``Mediclaim-Book14.pdf``) or consecutive books
  that overlap.

One record is kept per normalised text: the first by (file, source_doc,
source_page_start, award_id), with ``awards.jsonl`` before
``awards_recent.jsonl``. Nothing is deleted. The originals are kept as
``*.with_duplicates.jsonl``, and every dropped id is mapped to the id kept in
``award_duplicates.jsonl``. The script always reads the originals, never its
own output, so running it twice gives the same files. If ``awards.jsonl`` no
longer matches the stamp of the last deduplicated output (someone re-ran
``build_award_db.py``), that file is a fresh parse and becomes the new
original. The DuckDB copies are rebuilt from the deduplicated files; the old
databases are kept as ``*.with_duplicates.duckdb``.

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/dedupe_awards.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed"
FILES = ("awards.jsonl", "awards_recent.jsonl")
STAMP = DATA / "award_dedup.stamp.json"


def norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def original(name: str) -> Path:
    """The file with duplicates, read on every run. Never overwrites a kept original.

    * no kept original yet: the current file is the original; move it aside;
    * kept original and the current file is our last output (stamp matches):
      leave both;
    * kept original and the current file is not our output (a fresh parse):
      the old original is renamed with a timestamp, then the fresh one is kept;
    * kept original but no stamp: cannot tell which is which; refuse.

    (The first version moved the current file over the kept original whenever
    the stamp was missing, and on 14 Oct destroyed both originals; they were
    recovered byte for byte from the DuckDB copies.)
    """
    kept = DATA / name.replace(".jsonl", ".with_duplicates.jsonl")
    current = DATA / name
    if not kept.exists():
        current.rename(kept)
        return kept
    if not current.exists():
        return kept
    if not STAMP.exists():
        sys.exit(f"{kept.name} exists but {STAMP.name} does not: cannot tell whether "
                 f"{name} is a fresh parse or this script's output. Refusing to move anything.")
    stamped = json.loads(STAMP.read_text(encoding="utf-8"))
    if _sha(current) != stamped.get(name):
        from datetime import UTC, datetime
        aside = kept.with_name(kept.stem + f".{datetime.now(UTC):%Y%m%dT%H%M%SZ}.jsonl")
        kept.rename(aside)
        current.rename(kept)
    return kept


def rebuild_duckdb(name: str) -> None:
    import duckdb
    db = DATA / name.replace(".jsonl", ".duckdb")
    old = DATA / name.replace(".jsonl", ".with_duplicates.duckdb")
    if db.exists() and not old.exists():
        db.rename(old)
    db.unlink(missing_ok=True)
    con = duckdb.connect(str(db))
    con.execute("CREATE TABLE awards AS SELECT * FROM read_json_auto(?, "
                "maximum_object_size=67108864)", [(DATA / name).as_posix()])
    con.close()


def load(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def dedupe(files: dict[str, list[dict]]) -> tuple[dict[str, list[dict]], list[dict]]:
    """Returns the kept rows per file and the duplicate map."""
    order = {name: i for i, name in enumerate(files)}
    rows = [(name, r) for name, rs in files.items() for r in rs]
    rows.sort(key=lambda nr: (order[nr[0]], nr[1].get("source_doc") or "",
                              nr[1].get("source_page_start") or 0, nr[1]["award_id"]))
    seen_text: dict[str, tuple[str, str]] = {}
    seen_row: set[tuple[str, str]] = set()
    kept: dict[str, list[dict]] = {name: [] for name in files}
    dupes = []
    for name, r in rows:
        key = norm(r["full_text"])
        if (name, r["award_id"]) in seen_row:
            dupes.append({"file": name, "dropped_id": r["award_id"], "kept_id": r["award_id"],
                          "kept_file": name, "kind": "repeated row",
                          "source_doc": r.get("source_doc")})
            continue
        seen_row.add((name, r["award_id"]))
        if key in seen_text:
            kfile, kid = seen_text[key]
            dupes.append({"file": name, "dropped_id": r["award_id"], "kept_id": kid,
                          "kept_file": kfile, "kind": "same text, other id",
                          "source_doc": r.get("source_doc")})
            continue
        seen_text[key] = (name, r["award_id"])
        kept[name].append(r)
    return kept, dupes


def counts(rows: list[dict]) -> dict:
    return {"rows": len(rows), "ids": len({r["award_id"] for r in rows}),
            "texts": len({norm(r["full_text"]) for r in rows}),
            "by_line": dict(Counter(r.get("line") if r.get("line") in ("health", "life")
                                    else "other" for r in rows))}


def main() -> None:
    files = {name: load(original(name)) for name in FILES}
    kept, dupes = dedupe(files)
    for name, rows in kept.items():
        with (DATA / name).open("w", encoding="utf-8", newline="\n") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (DATA / "award_duplicates.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
        for d in dupes:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    STAMP.write_text(json.dumps({n: _sha(DATA / n) for n in FILES}, indent=1), encoding="utf-8")
    for name in FILES:
        rebuild_duckdb(name)
    summary = {name: {"before": counts(files[name]), "after": counts(kept[name])} for name in FILES}
    summary["dropped"] = dict(Counter(d["kind"] for d in dupes))
    summary["dropped_by_source_doc"] = dict(Counter(d["source_doc"] for d in dupes
                                                    if d["kind"] != "repeated row").most_common(15))
    summary["rule"] = ("one record per whitespace- and case-normalised full_text; first by "
                       "(file, source_doc, source_page_start, award_id); originals kept as "
                       "*.with_duplicates.jsonl")
    write_json(ROOT / "results" / "award_dedup.json", summary, script=__file__,
               inputs=[original(n) for n in FILES])
    print(json.dumps({k: v for k, v in summary.items() if k != "dropped_by_source_doc"}, indent=1))


if __name__ == "__main__":
    main()
