"""Measure the gate's false-alarm rate on the engine's own answers, at scale.

Reports 03 and 05 say the gate raised "zero false alarms across 560 claims on
seven seeds". No such test exists: ``tests/test_gate.py`` checks soundness on
three seeds (11, 404, 77) at 80 claims each, 240 claims. This script makes the
measurement the reports describe, so the paper can quote a number that has a
file behind it.

The design is fixed here, before running:

    sweep A   seeds 11, 404, 77 (the test seeds) + 1, 2, 3, 4    x  80 claims  = 560
    sweep B   seeds 1000..1019                                    x 200 claims  = 4,000

Same policy template, exempt heads and generator as the tests. A false alarm is
``gate(spec, claim, engine_answer).flagged``. No API, no GPU.

    python scripts/gate_soundness_sweep.py      -> results/gate_soundness.json
"""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "demo_synthetic_bills", ROOT / "scripts" / "demo_synthetic_bills.py")
_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_demo)

EXEMPT = ["pharmacy", "consumables", "implant"]
SWEEPS = {
    "A_seven_seeds_x80": ([11, 404, 77, 1, 2, 3, 4], 80),
    "B_twenty_seeds_x200": (list(range(1000, 1020)), 200),
}


def wilson_upper(k: int, n: int, z: float = 1.959963984540054) -> float:
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre + half


def sweep(seeds: list[int], n: int) -> dict:
    per_seed, examples = {}, []
    for seed in seeds:
        flagged = payable = repudiated = 0
        for bill in generate_corpus(n, seed=seed, version=1):
            spec = _demo.spec_for(bill.sum_insured, exempt=EXEMPT)
            truth = adjudicate(spec, bill.claim).payable_amount
            result = gate(spec, bill.claim, truth)
            payable += truth > 0
            repudiated += truth == 0
            if result.flagged:
                flagged += 1
                if len(examples) < 5:
                    examples.append({"seed": seed, "claim_id": bill.claim.claim_id,
                                     "violations": result.violations})
        per_seed[str(seed)] = {"claims": n, "payable": payable,
                               "repudiated": repudiated, "false_alarms": flagged}
    claims = len(seeds) * n
    alarms = sum(s["false_alarms"] for s in per_seed.values())
    return {"seeds": seeds, "claims_per_seed": n, "claims": claims,
            "false_alarms": alarms,
            "false_alarm_rate_wilson_95_upper": round(wilson_upper(alarms, claims), 5),
            "per_seed": per_seed, "first_false_alarms": examples}


def main() -> None:
    out = {name: sweep(seeds, n) for name, (seeds, n) in SWEEPS.items()}
    for name, r in out.items():
        print(f"{name}: {r['false_alarms']} false alarms in {r['claims']} claims "
              f"(95% upper bound {r['false_alarm_rate_wilson_95_upper']:.4%})")
    write_json(ROOT / "results" / "gate_soundness.json", out, script=__file__,
               seed=None)


if __name__ == "__main__":
    main()
