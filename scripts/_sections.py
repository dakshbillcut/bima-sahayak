import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(x) for x in (ROOT/"data/processed/awards.jsonl").open(encoding="utf-8")]
print(f"{len(rows)} awards")
sec = Counter()
combos = Counter()
for r in rows:
    names = json.loads(r["sections_found"])
    sec.update(names)
    combos[tuple(sorted(set(names)))] += 1
print("\nsection presence:")
for k, v in sec.most_common():
    print(f"   {k:<26} {v:6d}  {v/len(rows):5.0%}")
print("\ntop section combinations:")
for k, v in combos.most_common(8):
    print(f"   {v:6d}  {list(k)}")
# how many have a usable premise (facts or contention or insurer reply)
usable = sum(1 for r in rows if set(json.loads(r["sections_found"])) & {"facts","complainant_contention","insurer_reply"})
print(f"\nawards with at least one premise-safe section: {usable} ({usable/len(rows):.0%})")
