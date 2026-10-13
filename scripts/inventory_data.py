"""Walk every dataset on disk and emit a machine-readable inventory.

The catalogue this feeds is only worth having if each figure in it was counted
rather than remembered, so nothing here is hard-coded: file counts, byte
totals, CSV row counts, JSONL record counts and column names are all read from
the artefacts themselves. A dataset that has gone missing shows up as missing
rather than as its last known size.

    python scripts/inventory_data.py            # human-readable summary
    python scripts/inventory_data.py --json out.json

Counting is deliberately cheap: CSV rows are counted with the ``csv`` module
rather than by splitting on newlines, because these files carry quoted fields
containing commas and newlines, and a naive count understates them. That is not
hypothetical — reading a manifest with ``awk -F,`` is how this project nearly
"repaired" 44,162 healthy rows down to 28,308.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

csv.field_size_limit(10_000_000)


def human(n: int) -> str:
    step = 1024.0
    size = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < step:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= step
    return f"{size:.1f} PB"


def walk_dir(path: Path) -> dict:
    """File count, byte total and extension breakdown for one directory."""
    if not path.exists():
        return {"exists": False, "files": 0, "bytes": 0, "by_ext": {}}
    files = 0
    total = 0
    exts: Counter = Counter()
    for p in path.rglob("*"):
        if not p.is_file():
            continue
        files += 1
        with contextlib.suppress(OSError):
            total += p.stat().st_size
        exts[p.suffix.lower() or "(none)"] += 1
    return {"exists": True, "files": files, "bytes": total,
            "human": human(total), "by_ext": dict(exts.most_common(6))}


def csv_shape(path: Path, group_by: str | None = None) -> dict:
    """Rows, columns, and optionally a value breakdown for one column."""
    if not path.exists():
        return {"exists": False}
    rows = 0
    columns: list[str] = []
    groups: Counter = Counter()
    try:
        with path.open(encoding="utf-8", errors="replace", newline="") as fh:
            reader = csv.DictReader(fh)
            columns = list(reader.fieldnames or [])
            for row in reader:
                rows += 1
                if group_by and group_by in row:
                    groups[(row[group_by] or "").strip() or "(blank)"] += 1
    except (OSError, csv.Error) as err:
        return {"exists": True, "error": f"{type(err).__name__}: {err}"}
    out = {"exists": True, "rows": rows, "columns": columns,
           "bytes": path.stat().st_size, "human": human(path.stat().st_size)}
    if group_by:
        out["breakdown"] = dict(groups.most_common(12))
    return out


def jsonl_shape(path: Path, group_by: str | None = None,
                sample_keys: bool = True) -> dict:
    if not path.exists():
        return {"exists": False}
    rows = 0
    keys: list[str] = []
    groups: Counter = Counter()
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rows += 1
                if rows == 1 and sample_keys:
                    try:
                        keys = list(json.loads(line).keys())
                    except json.JSONDecodeError:
                        keys = []
                if group_by:
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    groups[str(obj.get(group_by, "(missing)"))] += 1
    except OSError as err:
        return {"exists": True, "error": str(err)}
    out = {"exists": True, "rows": rows, "columns": keys,
           "bytes": path.stat().st_size, "human": human(path.stat().st_size)}
    if group_by:
        out["breakdown"] = dict(groups.most_common(12))
    return out


def json_shape(path: Path) -> dict:
    if not path.exists():
        return {"exists": False}
    try:
        obj = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError) as err:
        return {"exists": True, "error": str(err)}
    size = path.stat().st_size
    if isinstance(obj, list):
        keys = list(obj[0].keys()) if obj and isinstance(obj[0], dict) else []
        return {"exists": True, "rows": len(obj), "columns": keys,
                "bytes": size, "human": human(size)}
    if isinstance(obj, dict):
        return {"exists": True, "rows": len(obj),
                "columns": list(obj.keys())[:20],
                "bytes": size, "human": human(size)}
    return {"exists": True, "rows": 1, "columns": [], "bytes": size,
            "human": human(size)}


def count_files(path: Path, pattern: str = "*") -> int:
    return sum(1 for p in path.glob(pattern) if p.is_file()) if path.exists() else 0


def insurer_breakdown(manifest: Path, column: str = "insurer") -> dict:
    return csv_shape(manifest, group_by=column).get("breakdown", {})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path, default=None)
    args = ap.parse_args()

    D = ROOT / "data"
    inv: dict = {"root": str(ROOT), "raw": {}, "manifests": {},
                 "processed": {}, "reference": {}, "runs": {}}

    # ---- raw document corpora ----------------------------------------
    for name in ("cio_books", "cio_awards", "cio_reports", "cis", "wordings",
                 "health_wordings", "life_wordings", "schedules", "ejagriti",
                 "gi_council", "reference", "transfer"):
        inv["raw"][name] = walk_dir(D / "raw" / name)

    # ---- manifests ----------------------------------------------------
    manifests = {
        "cio_manifest.csv": None,
        "cio_books_manifest.csv": None,
        "cio_books_dedup.csv": None,
        "cis_manifest.csv": "insurer",
        "cis_classified.csv": "verdict",
        "wordings_manifest.csv": "insurer",
        "insurer_docs_manifest.csv": "insurer",
        "insurer_docs_wayback.csv": "insurer",
        "insurer_docs_browser.csv": "insurer",
        "insurer_docs_all.csv": "doc_type",
        "life_policy_docs.csv": "insurer",
        "health_policy_docs.csv": "insurer",
        "policy_schedules.csv": "insurer",
    }
    for fname, group in manifests.items():
        inv["manifests"][fname] = csv_shape(D / "manifests" / fname, group_by=group)
    for fname in ("ejagriti_commissions.json", "ejagriti_discovery.json",
                  "ejagriti_probe.json", "ejagriti_schema.json",
                  "insurer_index_probe.json", "irdai_probe.json",
                  "ncdrc_probe.json", "rate_tables.json",
                  "rate_tables_wayback.json", "robots_positions.json",
                  "transfer_corpora.json", "contractnli_cuad.json"):
        inv["manifests"][fname] = json_shape(D / "manifests" / fname)
    inv["manifests"]["cdx_raw.jsonl"] = jsonl_shape(D / "manifests" / "cdx_raw.jsonl")
    inv["manifests"]["cio_domain_sweep.jsonl"] = jsonl_shape(
        D / "manifests" / "cio_domain_sweep.jsonl")

    # ---- processed ----------------------------------------------------
    inv["processed"]["awards.jsonl"] = jsonl_shape(
        D / "processed" / "awards.jsonl", group_by="outcome")
    inv["processed"]["awards_line"] = jsonl_shape(
        D / "processed" / "awards.jsonl", group_by="line", sample_keys=False)
    inv["processed"]["ejagriti_cases.jsonl"] = jsonl_shape(
        D / "processed" / "ejagriti_cases.jsonl")
    inv["processed"]["wording_findings.jsonl"] = jsonl_shape(
        D / "processed" / "wording_findings.jsonl")
    inv["processed"]["life_corpus_verified.csv"] = csv_shape(
        D / "processed" / "life_corpus_verified.csv", group_by="verdict")
    for split in ("train", "dev", "test"):
        inv["processed"][f"a3_{split}.jsonl"] = jsonl_shape(
            D / "processed" / "a3_entailment" / f"{split}.jsonl", group_by="label")
    inv["processed"]["cis_extracted"] = walk_dir(D / "processed" / "cis_extracted")
    inv["processed"]["policy_specs_bound"] = walk_dir(
        D / "processed" / "policy_specs_bound")
    inv["processed"]["contractnli"] = walk_dir(D / "processed" / "contractnli")
    db = D / "processed" / "awards.duckdb"
    inv["processed"]["awards.duckdb"] = (
        {"exists": True, "bytes": db.stat().st_size, "human": human(db.stat().st_size)}
        if db.exists() else {"exists": False})

    # ---- reference ----------------------------------------------------
    for f in sorted((D / "reference").glob("*.csv")):
        inv["reference"][f.name] = csv_shape(f)
    for f in sorted((D / "reference").glob("*.json")):
        inv["reference"][f.name] = json_shape(f)

    # ---- runs ----------------------------------------------------------
    for run in sorted((ROOT / "runs").iterdir()) if (ROOT / "runs").exists() else []:
        if run.is_dir():
            inv["runs"][run.name] = walk_dir(run)

    # ---- totals ---------------------------------------------------------
    raw_files = sum(v.get("files", 0) for v in inv["raw"].values())
    raw_bytes = sum(v.get("bytes", 0) for v in inv["raw"].values())
    inv["totals"] = {
        "raw_files": raw_files, "raw_bytes": raw_bytes,
        "raw_human": human(raw_bytes),
        "all_data_bytes": walk_dir(D)["bytes"],
        "all_data_human": walk_dir(D)["human"],
        "pdfs": sum(v.get("by_ext", {}).get(".pdf", 0) for v in inv["raw"].values()),
    }

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(inv, indent=2), encoding="utf-8")
        print(f"-> {args.json}")

    print(f"\n{'=' * 78}\n  RAW DOCUMENT CORPORA\n{'=' * 78}")
    print(f"  {'directory':<20} {'files':>8} {'size':>10}  top extensions")
    print("-" * 78)
    for name, v in inv["raw"].items():
        if not v.get("exists"):
            print(f"  {name:<20} {'MISSING':>8}")
            continue
        exts = ", ".join(f"{k} {n}" for k, n in list(v["by_ext"].items())[:3])
        print(f"  {name:<20} {v['files']:>8,} {v['human']:>10}  {exts}")
    print(f"  {'TOTAL':<20} {raw_files:>8,} {human(raw_bytes):>10}  "
          f"{inv['totals']['pdfs']:,} PDFs")

    print(f"\n{'=' * 78}\n  MANIFESTS\n{'=' * 78}")
    print(f"  {'file':<34} {'rows':>9} {'size':>10}  columns")
    print("-" * 78)
    for name, v in inv["manifests"].items():
        if not v.get("exists"):
            print(f"  {name:<34} {'MISSING':>9}")
            continue
        cols = len(v.get("columns", []))
        print(f"  {name:<34} {v.get('rows', 0):>9,} {v.get('human', ''):>10}  {cols} cols")

    print(f"\n{'=' * 78}\n  PROCESSED\n{'=' * 78}")
    for name, v in inv["processed"].items():
        if not v.get("exists"):
            print(f"  {name:<34} MISSING")
            continue
        n = v.get("rows", v.get("files", 0))
        label = "rows" if "rows" in v else "files"
        print(f"  {name:<34} {n:>9,} {label:<6} {v.get('human', ''):>10}")
        if v.get("breakdown"):
            for k, c in v["breakdown"].items():
                print(f"      {k:<28} {c:>8,}")

    print(f"\n{'=' * 78}\n  REFERENCE TABLES\n{'=' * 78}")
    for name, v in inv["reference"].items():
        print(f"  {name:<44} {v.get('rows', 0):>7,} rows  {v.get('human', ''):>9}")

    print(f"\n{'=' * 78}\n  EXPERIMENT RUNS\n{'=' * 78}")
    for name, v in inv["runs"].items():
        print(f"  {name:<12} {v['files']:>4} files  {v['human']:>9}")

    print(f"\n  everything under data/: {inv['totals']['all_data_human']}")


if __name__ == "__main__":
    main()
