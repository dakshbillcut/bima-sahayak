"""B1 (November plan) fact check, read-only: Q9 metamorphic relation pass counts (argument: rng seed, 11 as the gate study)
Written 11 Nov 2026 to answer Part 3 of AGENT_B_PROMPT_NOV.md (REPORT_FOR_REVIEW,
"Track B answers for the record"). Run with PYTHONPATH=src and BIMA_DATA_ROOT set.
"""
import os as _os
from pathlib import Path as _P
REPO = str(_P(__file__).resolve().parents[2])
DATA = _os.environ.get("BIMA_DATA_ROOT", REPO)
import sys
sys.path.insert(0, REPO + r"\scripts")
from demo_synthetic_bills import spec_for
from bima.synth.bills import generate_corpus
from bima.eval.metamorphic import run_suite
for n,cs,rs in [(200,11,int(sys.argv[1])),(40,11,3)]:
    cases=[(spec_for(b.sum_insured,exempt=["pharmacy","consumables","implant"]),b.claim) for b in generate_corpus(n,seed=cs, version=1)]
    print(f"n={n} corpus seed={cs} rng seed={rs}")
    for r in run_suite(cases,seed=rs): print(f"  {r.relation:5} checked {r.checked:3} passed {r.passed:3} skipped {r.skipped:3}")
