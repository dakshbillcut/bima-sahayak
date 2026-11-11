"""B1 (November plan) fact check, read-only: Q3 award blocks that look like book-split failures (by length)
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json, collections
D = DATA + r"\data\processed"
for f in ["awards.jsonl","awards_recent.jsonl"]:
    c=collections.Counter(); tot=collections.Counter(); top=[]
    for l in open(D+"\\"+f,encoding="utf-8"):
        r=json.loads(l); g=r["line"] if r["line"] in ("health","life") else "other"
        n=len(r["full_text"]); tot[g]+=1
        for th in (20000,50000,100000):
            if n>th: c[(g,th)]+=1
        top.append((n,r["award_id"],r["line"],r["source_doc"],r["outcome"],r.get("n_chars")))
    top.sort(reverse=True)
    print(f, dict(tot), {f"{g}>{th}":v for (g,th),v in sorted(c.items())})
    for t in top[:6]: print("  ",t)
