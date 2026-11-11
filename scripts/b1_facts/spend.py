"""B1 (November plan) fact check, read-only: Q8/Q15 ledger spend by task and purpose (optional filter argument)
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import json,sys
from collections import defaultdict,Counter
from decimal import Decimal as D
F=DATA + r"\results\spend.jsonl"
rows=[json.loads(l) for l in open(F,encoding='utf-8') if l.strip()]
print("events",Counter(r['event'] for r in rows))
res={r['id']:r for r in rows if r['event']=='reserve'}
closed={}
for r in rows:
    if r['event']!='reserve': closed.setdefault(r['id'],[]).append(r)
# per (task,purpose): reserves, settled, cost, open
agg=defaultdict(lambda: dict(res=0,settled=0,cost=D(0),open=0,open_est=D(0),models=Counter(),first=None,last=None))
for i,r in res.items():
    k=(r.get('task'),r.get('purpose'))
    a=agg[k]; a['res']+=1; a['models'][r.get('model')]+=1
    a['first']=min(a['first'] or r['utc'],r['utc']); a['last']=max(a['last'] or r['utc'],r['utc'])
    if i in closed:
        for c in closed[i]:
            if c['event']=='settle': a['settled']+=1; a['cost']+=D(c.get('cost_usd') or 0)
    else: a['open']+=1; a['open_est']+=D(r.get('estimate_usd') or 0)
# settles without reserve
orph=[r for r in rows if r['event']=='settle' and r['id'] not in res]
print("settles without reserve:",len(orph), "cost", sum(D(r.get('cost_usd') or 0) for r in orph))
oc=defaultdict(lambda:[0,D(0)])
for r in orph: oc[(r.get('task'),r.get('model'),r.get('note','')[:20])][0]+=1; oc[(r.get('task'),r.get('model'),r.get('note','')[:20])][1]+=D(r.get('cost_usd') or 0)
for k,v in oc.items(): print("  orphan",k,v[0],round(v[1],4))
sel=sys.argv[1] if len(sys.argv)>1 else ''
for k,a in sorted(agg.items(),key=lambda x:x[1]['first']):
    if sel and sel.lower() not in str(k).lower(): continue
    print(k,"res",a['res'],"settled",a['settled'],"cost",round(a['cost'],4),"OPEN",a['open'],"open_est",round(a['open_est'],4),a['first'][:16],a['last'][:16],dict(a['models']))
