"""B7: settlement letters v2, priced the way the audit prices a claim.

Why (reports/B7_design.md, amendment of 16 Nov 2026): the v1 letters were
priced by the engine on the generator's own non-payable flags, while the audit
(and the app) re-derive non-payable status from IRDAI's list. The generator
bills some IRDAI items as payable ("Oxygen mask adult", the defect Track A
reported), so in 92 of 200 cases the v1 letter's "correct payable" differs from
the engine on the same bill, and correct deductions looked like over-deductions.

v2 keeps everything about each case (policy, claim, bill images) and the v1
letter's realised injection types, in order. It re-prices the letter with the
engine on the claim whose lines went through ``bima.claims.audit``'s own
conversion, using a per-case random stream (seed 20261116 + case number) for
the injected amounts. Built before any LLM reader runs; its hash goes in the
results file.

    python scripts/build_b7_letters_v2.py
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from bima.claims.audit import _claim_lines  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402
from bima.synth.settlement import letter_for  # noqa: E402
from run_b7_readers import _bill, true_lines  # noqa: E402

CASES = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
OUT = ROOT / "data" / "benchmarks" / "b7" / "letters_v2.json"
SEED = 20261116


def _json(x):
    if isinstance(x, dict):
        return {k: _json(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_json(v) for v in x]
    return str(x) if not isinstance(x, (str, int, float, bool, type(None))) else x


def main() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    letters = {}
    lost = Counter()
    for case in cases:
        spec = PolicySpec.model_validate(case["spec"])
        claim = ClaimInput.model_validate(case["claim"])
        converted = claim.model_copy(update={"lines": _claim_lines(_bill(claim, true_lines(claim)))})
        inject = [x["type"] for x in case["letter"]["injected"]]
        rng = random.Random(SEED + int(case["claim_id"].rsplit("-", 1)[1]))
        letter = _json(letter_for(spec, converted, rng, inject))
        got = [x["type"] for x in letter["injected"]]
        for kind in inject:
            if kind not in got:
                lost[kind] += 1
        letters[case["claim_id"]] = letter
    text = json.dumps({"seed": SEED, "letters": letters}, indent=1, sort_keys=True)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    out = {"letters": len(letters), "sha256": sha,
           "clean": sum(not v["injected"] for v in letters.values()),
           "injections": dict(Counter(x["type"] for v in letters.values() for x in v["injected"])),
           "wrongful_deductions": sum(d["wrongful"] for v in letters.values() for d in v["deductions"]),
           "v1_injections_not_realised_in_v2": dict(lost)}
    write_json(ROOT / "results" / "b7_letters_v2.json", out, script=__file__, inputs=[CASES])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
