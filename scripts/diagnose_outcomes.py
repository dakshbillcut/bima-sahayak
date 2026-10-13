"""Sample awards whose outcome the rules could not determine, and show how
each one actually ends. The tail is where the operative holding lives, so the
endings cluster into a small number of phrasings we can add to the ruleset."""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(line) for line in (ROOT / "data" / "processed" / "awards.jsonl").open(encoding="utf-8")]
unknown = [r for r in rows if r["outcome"] == "unknown"]
print(f"{len(unknown)} of {len(rows)} awards have an undetermined outcome\n")

# Last non-empty sentence of each award, normalised, to find common endings.
endings = Counter()
for r in unknown:
    text = re.sub(r"\s+", " ", r["full_text"]).strip()
    tail = text[-320:]
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", tail) if len(s.strip()) > 12]
    if sents:
        key = re.sub(r"\d+", "#", sents[-1].lower())[:95]
        endings[key] += 1

print("Most common closing sentences among undetermined awards")
print("-" * 100)
for phrase, n in endings.most_common(30):
    print(f"{n:5d}  {phrase}")

print("\n\nFull tails of 6 samples")
print("=" * 100)
for r in unknown[:: max(len(unknown) // 6, 1)][:6]:
    text = re.sub(r"\s+", " ", r["full_text"]).strip()
    print(f"\n--- {r['source_doc']} / {r['case_no']} ({r['n_chars']} chars)")
    print(text[-620:])
