"""Parse every downloaded award bundle into a queryable DuckDB database.

DuckDB rather than Postgres: no server to run, the file is copyable, and every
query in the analysis is read-only analytics over a few hundred thousand rows.
Swap in Postgres if concurrent annotation writes ever need it.

Emits both the database and a JSONL dump, because the JSONL is what gets
released as the benchmark artefact and the database is what gets queried
during development.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import duckdb  # noqa: E402

from bima.parsing.award_parser import parse_document  # noqa: E402
from bima.schemas.award import Award  # noqa: E402


def flatten(award: Award) -> dict:
    """One row per award. Nested fields are JSON-encoded for DuckDB."""
    return {
        "award_id": award.award_id,
        "source_doc": award.source_doc,
        "source_page_start": award.source_page_start,
        "case_no": award.case_no,
        "award_no": award.award_no,
        "centre": award.centre,
        "complainant": award.complainant,
        "insurer": award.insurer,
        "insurer_normalised": award.insurer_normalised,
        "line": award.line.value,
        "award_date": award.award_date.isoformat() if award.award_date else None,
        "award_year": award.award_date.year if award.award_date else None,
        "policy_no": award.policy_no,
        "sum_insured": float(award.sum_insured) if award.sum_insured is not None else None,
        "outcome": award.outcome.value,
        "outcome_evidence": award.outcome_evidence,
        "denial_grounds": json.dumps([g.value for g in award.denial_grounds]),
        "n_denial_grounds": len(award.denial_grounds),
        "clauses_cited": json.dumps(award.clauses_cited),
        "awarded_amount": float(award.awarded_amount) if award.awarded_amount is not None else None,
        "n_amounts": len(award.amounts),
        "amount_roles": json.dumps(sorted({a.role for a in award.amounts if a.role})),
        "sections_found": json.dumps([s.name for s in award.sections]),
        "n_chars": len(award.full_text),
        "usable_for_a1": award.is_usable_for_deduction_ground_truth,
        "parse_warnings": json.dumps(award.parse_warnings),
        "full_text": award.full_text,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="+",
                    default=[str(ROOT / "data" / "raw" / "cio_books"),
                             str(ROOT / "data" / "raw" / "cio_awards")])
    ap.add_argument("--glob", default="*.pdf")
    ap.add_argument("--db", default=str(ROOT / "data" / "processed" / "awards.duckdb"))
    ap.add_argument("--jsonl", default=str(ROOT / "data" / "processed" / "awards.jsonl"))
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    files: list[Path] = []
    for d in args.dirs:
        p = Path(d)
        if p.exists():
            files.extend(sorted(p.glob(args.glob)))
    if args.limit:
        files = files[: args.limit]
    if not files:
        print("no PDFs found; run the downloaders first")
        return

    print(f"Parsing {len(files)} bundles ...")
    rows: list[dict] = []
    failed: list[tuple[str, str]] = []
    for i, path in enumerate(files, 1):
        try:
            awards = parse_document(path)
        except Exception as err:  # noqa: BLE001 - one bad PDF must not stop the build
            failed.append((path.name, f"{type(err).__name__}: {err}"))
            continue
        rows.extend(flatten(a) for a in awards)
        if i % 20 == 0 or len(awards) > 60:
            print(f"  [{i:4d}/{len(files)}] {len(awards):4d} awards  {path.name[:62]}")

    if not rows:
        print("no awards parsed")
        return

    out_jsonl = Path(args.jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    db_path = Path(args.db)
    db_path.unlink(missing_ok=True)
    con = duckdb.connect(str(db_path))
    con.execute(
        f"CREATE TABLE awards AS SELECT * FROM read_json_auto('{out_jsonl.as_posix()}')"
    )
    con.execute("CREATE INDEX idx_line ON awards(line)")
    con.execute("CREATE INDEX idx_outcome ON awards(outcome)")

    total = con.execute("SELECT count(*) FROM awards").fetchone()[0]
    print(f"\n{'=' * 62}\n  {total} awards parsed from {len(files) - len(failed)} bundles")

    def table(title: str, sql: str) -> None:
        print(f"\n{title}")
        print("-" * 54)
        for row in con.execute(sql).fetchall():
            label = row[0] if row[0] is not None else "(none)"
            print(f"  {str(label)[:34]:<34} {row[1]:6d}")

    table("By line of business",
          "SELECT line, count(*) c FROM awards GROUP BY 1 ORDER BY c DESC")
    table("By outcome",
          "SELECT outcome, count(*) c FROM awards GROUP BY 1 ORDER BY c DESC")
    table("Top insurers (normalised)",
          "SELECT insurer_normalised, count(*) c FROM awards "
          "WHERE insurer_normalised IS NOT NULL GROUP BY 1 ORDER BY c DESC LIMIT 15")
    table("Top ombudsman centres",
          "SELECT centre, count(*) c FROM awards WHERE centre IS NOT NULL "
          "GROUP BY 1 ORDER BY c DESC LIMIT 12")
    table("Awards per year",
          "SELECT award_year, count(*) c FROM awards WHERE award_year BETWEEN 1998 AND 2026 "
          "GROUP BY 1 ORDER BY 1")

    grounds = Counter()
    for (raw,) in con.execute("SELECT denial_grounds FROM awards").fetchall():
        grounds.update(json.loads(raw))
    print("\nDenial grounds (health awards included)")
    print("-" * 54)
    for name, n in grounds.most_common(15):
        print(f"  {name:<34} {n:6d}")

    health = con.execute("SELECT count(*) FROM awards WHERE line='health'").fetchone()[0]
    a1 = con.execute("SELECT count(*) FROM awards WHERE usable_for_a1").fetchone()[0]
    dated = con.execute("SELECT count(*) FROM awards WHERE award_date IS NOT NULL").fetchone()[0]
    known = con.execute("SELECT count(*) FROM awards WHERE outcome<>'unknown'").fetchone()[0]

    print(f"\n{'=' * 62}")
    print(f"  health-line awards          {health:6d}")
    print(f"  outcome determined          {known:6d}  ({known / total:.0%})")
    print(f"  award date parsed           {dated:6d}  ({dated / total:.0%})")
    print(f"  usable as A1 ground truth   {a1:6d}   <- states both billed and awarded")
    print(f"\n  db    -> {db_path}\n  jsonl -> {out_jsonl}")
    if failed:
        print(f"\n  {len(failed)} bundle(s) failed to parse:")
        for name, err in failed[:8]:
            print(f"    {name[:56]}: {err}")
    con.close()


if __name__ == "__main__":
    main()
