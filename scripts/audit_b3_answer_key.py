"""B3 answer-key audit (post hoc, found after the `main` run on 11 Nov 2026).

Two defects in how the B3 generator words a policy make some engine answers
disputable for a careful reader, independent of any model:

* ``calculus``: the specified-disease wait and the sub-limit list "calculus"
  (meant: renal calculus). The engine matches the literal word, so
  "Cholelithiasis" (gallstones, a biliary calculus) is not caught; a careful
  reader may read it as listed.
* ``accident_carve_out``: the engine lifts the initial and specified-disease
  waits for accidents (IRDAI practice), but the policy text given to models
  does not state that carve-out.
* ``payable_irdai_item`` (reported by Track A, A4): the bill generator charges
  some items as payable whose names are on the IRDAI non-payable list (e.g.
  "Oxygen mask adult"); a careful reader may deduct them. Raised when removing
  every such line would change the engine's answer.

Each flag is decided mechanically from the case, for **every** case in a set
(not only those a model got wrong): a flag is raised only when the rule in
question changes the engine's answer. Output: results/b3_answer_key_audit.json.

    python scripts/audit_b3_answer_key.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.engine.claims import adjudicate  # noqa: E402
from bima.reference.non_payable import match  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402


def flags(case: dict) -> list[str]:
    spec = PolicySpec.model_validate(case["spec"])
    claim = ClaimInput.model_validate(case["claim"])
    base = adjudicate(spec, claim).payable_amount
    out = []
    diag = (claim.diagnosis or "").lower()
    listed = any("calculus" in w.applies_to for w in spec.waiting_periods.value) or any(
        s.name == "calculus" for s in spec.sub_limits.value)
    if listed and "lithiasis" in diag and "calculus" not in diag:
        # what the engine would pay if "calculus" covered this diagnosis
        alt_claim = claim.model_copy(update={"diagnosis": claim.diagnosis + " (calculus)"})
        if adjudicate(spec, alt_claim).payable_amount != base:
            out.append("calculus")
    risky = [ln for ln in claim.lines if not ln.is_non_payable and match(ln.description)]
    if risky:
        alt_lines = [ln.model_copy(update={"is_non_payable": True}) if ln in risky else ln
                     for ln in claim.lines]
        if adjudicate(spec, claim.model_copy(update={"lines": alt_lines})).payable_amount != base:
            out.append("payable_irdai_item")
    if claim.is_accident:
        alt = adjudicate(spec, claim.model_copy(update={"is_accident": False})).payable_amount
        if alt != base:
            out.append("accident_carve_out")
    return out


def main() -> None:
    res = {}
    for name in ("dev", "test", "hard"):
        cases = json.loads((ROOT / "data" / "benchmarks" / "b3" / f"{name}.json")
                           .read_text(encoding="utf-8"))
        flagged = {c["claim_id"]: f for c in cases if (f := flags(c))}
        res[name] = {"n": len(cases), "flagged": len(flagged),
                     "by_flag": {k: sum(k in v for v in flagged.values())
                                 for k in ("calculus", "accident_carve_out", "payable_irdai_item")},
                     "by_stratum": {s: sum(1 for c in cases if c["claim_id"] in flagged
                                           and c["stratum"] == s)
                                    for s in ("easy", "medium", "hard")},
                     "claims": flagged}
        print(name, {k: v for k, v in res[name].items() if k != "claims"})
    write_json(ROOT / "results" / "b3_answer_key_audit.json",
               {"post_hoc": "found after the main run, 11 Nov 2026; applied to every case",
                **res}, script=__file__)


if __name__ == "__main__":
    main()
