"""B1 (November plan) fact check, read-only: Q5 total training seconds
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json,glob,os
for p in [DATA + r"\runs\a3",DATA + r"\runs\a3_life",DATA + r"\runs\a3_life_preBug18",REPO + r"\runs\a3_v2",REPO + r"\runs\a3_life_r2"]:
    tot=0;seeded=0;n=0
    for f in glob.glob(os.path.join(p,'*.json')):
        r=json.load(open(f,encoding='utf-8'))
        if 'train_seconds' in r:
            tot+=r['train_seconds'];n+=1
            if '-s' in os.path.basename(f)[-8:]: seeded+=r['train_seconds']
    print(p, n, round(tot,1), 'seeded-only', round(seeded,1))
