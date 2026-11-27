"""What the November engine rules change in the frozen benchmark answer keys.

    python scripts/engine_rule_impact.py

The B3 sets (``data/benchmarks/b3/{dev,test,hard}.json``) and the B7 cases
(``data/benchmarks/b7/cases.json``) store the payable the engine computed
when they were built. Those keys are frozen: model results were scored
against them. This script recomputes every case with today's engine and
lists each case whose answer now differs, with the rule that moved it. It
changes no key and scores no model.

Owner decision (27 Nov 2026): the keys stay frozen; every case whose answer
the ambulance rule (L8(b)) moves is flagged as an "ambulance-rule ambiguity".
The flag list is ``ambulance_rule_ambiguous`` in the output, per set, and the
B3 and B7 reports give every headline score with and without those cases
(``scripts/analyse_b3.py``, ``scripts/rescore_b7_excluding.py``).

Synthetic bills and synthetic policies throughout.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402

SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
        "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
OUT = ROOT / "results" / "engine_rule_impact.json"


def _load(v):
    # B3 stores the nested objects as Python reprs of dicts; B7 as JSON.
    if isinstance(v, str):
        import ast
        return ast.literal_eval(v)
    return v


def main() -> None:
    out = {"sets": {}}
    for name, rel in SETS.items():
        cases = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        moved = []
        with_amb = 0
        for c in cases:
            spec = PolicySpec.model_validate(_load(c["spec"]))
            claim = ClaimInput.model_validate(_load(c["claim"]))
            adj = adjudicate(spec, claim)
            amb = [s for s in adj.steps if s.rule_id.startswith("ambulance")]
            has_amb = any(ln.head.value == "ambulance" for ln in claim.lines)
            with_amb += has_amb
            key = Decimal(str(c["payable"]))
            if adj.payable_amount != key:
                moved.append({"claim_id": c["claim_id"], "key": str(key),
                              "engine_now": str(adj.payable_amount),
                              "difference": str(adj.payable_amount - key),
                              "ambulance_steps": [(s.rule_id, str(s.amount)) for s in amb],
                              "stratum": c.get("stratum")})
        explained = sum(bool(m["ambulance_steps"]) for m in moved)
        out["sets"][name] = {"cases": len(cases), "with_an_ambulance_line": with_amb,
                             "answer_moved": len(moved),
                             "moved_with_an_ambulance_step": explained,
                             "moved": moved}
        print(f"{name}: {len(cases)} cases, {with_amb} with an ambulance line, "
              f"{len(moved)} answers moved ({explained} with an ambulance step)")
    out["flag"] = "ambulance_rule_ambiguity"
    out["flag_meaning"] = (
        "the frozen key was computed before IRDAI List I item 67 (ambulance) was applied; "
        "today's engine pays this claim differently. Keys are kept as frozen (owner, 27 Nov 2026).")
    out["ambulance_rule_ambiguous"] = {
        name: sorted(m["claim_id"] for m in v["moved"] if m["ambulance_steps"])
        for name, v in out["sets"].items()}
    write_json(OUT, out, script=__file__, inputs=[ROOT / p for p in SETS.values()])


if __name__ == "__main__":
    main()
