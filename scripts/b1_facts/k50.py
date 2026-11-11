"""B1 (November plan) fact check, read-only: Q3 outcome-known rate excluding blocks over 50,000 characters
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json,collections
D=DATA + r'/data/processed/'
for f in ['awards.jsonl','awards_recent.jsonl']:
  t=collections.Counter();k=collections.Counter()
  for l in open(D+f,encoding='utf-8'):
    r=json.loads(l)
    if len(r['full_text'])>50000: continue
    g=r['line'] if r['line'] in ('health','life') else 'other'; t[g]+=1; k[g]+=r['outcome']!='unknown'
  print(f,{g:(k[g],t[g],round(k[g]/t[g],4)) for g in t})
