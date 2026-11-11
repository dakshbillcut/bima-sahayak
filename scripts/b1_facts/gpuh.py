"""B1 (November plan) fact check, read-only: Q5 training-loop minutes per run directory
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json,glob,os,collections
roots=[REPO + r"\runs",DATA + r"\runs"]
for root in roots:
    for d in sorted(os.listdir(root)):
        p=os.path.join(root,d)
        if not os.path.isdir(p): continue
        rows=[]
        for f in sorted(glob.glob(os.path.join(p,'*.json'))):
            try: r=json.load(open(f,encoding='utf-8'))
            except Exception: continue
            if isinstance(r,dict) and 'train_seconds' in r:
                rows.append((os.path.basename(f),r.get('model'),r.get('stage'),r.get('train_examples'),r.get('epochs'),r.get('seed'),round(r['train_seconds']/60,1)))
        if rows:
            tot=sum(x[-1] for x in rows)
            print(f"== {root}\{d}: {len(rows)} runs, total train min {tot:.1f} = {tot/60:.2f} h")
            byst=collections.defaultdict(list)
            for x in rows: byst[(x[1],x[2],x[3],x[4])].append(x[-1])
            for k,v in byst.items(): print('   ',k,'seeds/n',len(v),'min each',v)
