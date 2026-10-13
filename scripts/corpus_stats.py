"""Corpus summary. Run after any parser change to see what moved."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import duckdb  # noqa: E402  (sys.path must be set first)

con = duckdb.connect(str(ROOT / "data/processed/awards.duckdb"), read_only=True)
total = con.execute("SELECT count(*) FROM awards").fetchone()[0]
print(f"TOTAL AWARDS: {total}\n")

for title, sql in [
    ("by line", "SELECT line, count(*) c FROM awards GROUP BY 1 ORDER BY c DESC"),
    ("by outcome", "SELECT outcome, count(*) c FROM awards GROUP BY 1 ORDER BY c DESC"),
]:
    print(title)
    for k, n in con.execute(sql).fetchall():
        print(f"   {str(k):<20} {n:6d}  {n/total:5.1%}")
    print()

print("outcome coverage by line")
print(f"   {'line':<10} {'total':>7} {'determined':>11} {'rate':>7}")
for line, tot, det in con.execute("""
    SELECT line, count(*), sum(CASE WHEN outcome<>'unknown' THEN 1 ELSE 0 END)
    FROM awards GROUP BY 1 ORDER BY 2 DESC""").fetchall():
    print(f"   {line:<10} {tot:>7} {det:>11} {det/tot:>6.0%}")

a1 = con.execute("SELECT count(*) FROM awards WHERE usable_for_a1").fetchone()[0]
dated = con.execute("SELECT count(*) FROM awards WHERE award_date IS NOT NULL").fetchone()[0]
centre = con.execute("SELECT count(*) FROM awards WHERE centre IS NOT NULL").fetchone()[0]
ins = con.execute("SELECT count(*) FROM awards WHERE insurer_normalised IS NOT NULL").fetchone()[0]
print(f"\n   award date parsed     {dated:6d}  {dated/total:5.0%}")
print(f"   centre attributed     {centre:6d}  {centre/total:5.0%}")
print(f"   insurer normalised    {ins:6d}  {ins/total:5.0%}")
print(f"   A1 ground truth       {a1:6d}")
