"""B1 (November plan) fact check, read-only: Q3/Q10 corpus counts by file, line, year, outcome; outcome-known rate
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json, hashlib, collections, sys, re
D = DATA + r"\data\processed"
LINEMAP = {"health":"health","life":"life"}
def grp(l): return l if l in ("health","life") else "other"
out = {}
for f in ["awards.jsonl","awards.with_duplicates.jsonl","awards_recent.jsonl","awards_recent.with_duplicates.jsonl"]:
    rows=0; texts=set(); ntexts=set(); ids=set(); docs=set()
    byline=collections.Counter(); byrawline=collections.Counter(); byyear=collections.Counter(); byout=collections.Counter(); lo=collections.Counter()
    keys=None
    with open(D+"\\"+f, encoding="utf-8") as fh:
        for ln in fh:
            r=json.loads(ln); rows+=1
            if keys is None: keys=sorted(r.keys())
            t=r.get("full_text") or ""
            texts.add(hashlib.sha256(t.encode()).hexdigest())
            ntexts.add(hashlib.sha256(re.sub(r"\s+"," ",t).strip().lower().encode()).hexdigest())
            ids.add(r["award_id"]); docs.add(r["source_doc"])
            g=grp(r.get("line")); byline[g]+=1; byrawline[r.get("line")]+=1
            d=r.get("award_date"); byyear[str(d)[:4] if d else "None"]+=1
            o=r.get("outcome"); byout[o]+=1; lo[(g,o)]+=1
    known={g: sum(v for (gg,o),v in lo.items() if gg==g and o!="unknown") for g in ("health","life","other")}
    out[f]=dict(rows=rows,distinct_exact_text=len(texts),distinct_normalised_text=len(ntexts),distinct_ids=len(ids),source_docs=len(docs),
      by_line=dict(byline),by_raw_line=dict(byrawline),by_year=dict(sorted(byyear.items())),by_outcome=dict(byout.most_common()),
      line_outcome={f"{a}|{b}":v for (a,b),v in sorted(lo.items())},
      known_outcome={g:(known[g],byline[g],round(known[g]/byline[g],4) if byline[g] else None) for g in known}, keys=keys)
json.dump(out, sys.stdout, indent=1)
