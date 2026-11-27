"""B1 (November plan) fact check, read-only: Q2 engine stages triggered per synthetic corpus
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import sys
from collections import Counter
sys.path.insert(0, REPO + r"\scripts")
from demo_synthetic_bills import spec_for
from bima.engine.claims import adjudicate
from bima.synth.bills import generate_corpus
from bima.schemas.claim import ChargeHead
EX=["pharmacy","consumables","implant"]
def run(seed,n,label):
    bills=generate_corpus(n,seed=seed, version=1)
    stage=Counter(); nst=Counter(); outc=Counter(); heads=Counter(); icu=0; rep=Counter()
    for b in bills:
        r=adjudicate(spec_for(b.sum_insured,exempt=EX),b.claim)
        outc[r.outcome.value]+=1
        ids={s.rule_id.split(':')[0] for s in r.steps}
        if r.repudiation_grounds:
            ids.add("REPUDIATED(admissibility)")
            for g in r.repudiation_grounds: rep[g.split(':')[0]]+=1
        for i in ids: stage[i]+=1
        nst[len(ids)]+=1
        for l in b.claim.lines: heads[l.head.value]+=1
        if b.claim.icu_days>0: icu+=1
    print(f"== {label}: seed={seed} n={n}")
    print(" outcomes",dict(outc)); print(" stages",dict(sorted(stage.items())))
    print(" n_stages_per_claim",dict(sorted(nst.items()))); print(" repud grounds",dict(rep))
    print(" icu_days>0 claims",icu," line heads",dict(heads))
for s,n,l in [(7,300,"300-bill demo"),(11,12,"A1"),(11,26,"B4"),(11,100,"B4 scaled"),(11,150,"A1 scaled/R5"),(11,200,"gate/metamorphic"),(20261022,60,"model ladder"),(20261022,3,"ladder pilot")]:
    run(s,n,l)
print("ChargeHead members:",[h.value for h in ChargeHead])
