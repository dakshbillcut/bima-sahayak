"""Life awards resolve far worse than health ones. Find the phrasings.

The health digests and the life monthly bundles are different document
families written by different centres in different decades, so a ruleset
tuned on mediclaim summaries under-reads life death-claim and mis-selling
awards. This lists how the undetermined life awards actually end.
"""
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = [json.loads(x) for x in (ROOT / "data/processed/awards.jsonl").open(encoding="utf-8")]
life = [r for r in rows if r["line"] == "life"]
unknown = [r for r in life if r["outcome"] == "unknown"]
print(f"life awards: {len(life)}, undetermined: {len(unknown)} ({len(unknown)/len(life):.0%})\n")

endings = Counter()
for r in unknown:
    text = re.sub(r"\s+", " ", r["full_text"]).strip()
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text[-400:]) if len(s.strip()) > 15]
    if sents:
        endings[re.sub(r"\d+", "#", sents[-1].lower())[:100]] += 1

print("most common closing sentences among undetermined LIFE awards")
print("-" * 104)
for phrase, n in endings.most_common(35):
    print(f"{n:5d}  {phrase}")
