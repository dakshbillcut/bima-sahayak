"""What the medical match (28 Nov 2026) does to the engine on the real policy library.

    python scripts/medical_match_library_impact.py [--claims 200 --seed 11]

The basket of ``scripts/measure_spec_change.py`` (synthetic claims from
``bima.synth.bills.generate_corpus``, seed 11) against every parsed wording in
``data/policy_specs/wordings``: each (policy, claim) pair adjudicated in the
superseded keyword mode and with the cited disease groups, waiting period
only and both. Counts the pairs whose payout or repudiation changes, by
diagnosis, listed word and cited term. Synthetic claims, real parsed wordings;
no model. Output ``results/engine_medical_match_library_impact.json``.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.engine.claims import adjudicate  # noqa: E402
from bima.engine.disease_synonyms import condition_match, matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.policy_spec import PolicySpec  # noqa: E402
from bima.synth.bills import generate_corpus  # noqa: E402

SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "engine_medical_match_library_impact.json"


def run(spec, claim, wait: bool, sub: bool) -> tuple[str, bool]:
    with matching(waiting_period=wait, sub_limit=sub):
        adj = adjudicate(spec, claim)
    return str(adj.payable_amount), bool(adj.repudiation_grounds)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--claims", type=int, default=200)
    ap.add_argument("--seed", type=int, default=11)
    a = ap.parse_args()
    claims = [b.claim for b in generate_corpus(a.claims, seed=a.seed)]
    files = sorted(SPECS.glob("*.json"))
    counts = Counter()
    by_diag, by_word = Counter(), Counter()
    examples = []
    for f in files:
        spec = PolicySpec.model_validate_json(f.read_text(encoding="utf-8"))
        for c in claims:
            kw = run(spec, c, False, False)
            w = run(spec, c, True, False)
            b = run(spec, c, True, True)
            counts["pairs"] += 1
            if w != kw:
                counts["moved_wait"] += 1
                counts["newly_repudiated_wait"] += (w[1] and not kw[1])
            if b != kw:
                counts["moved_both"] += 1
                by_diag[c.diagnosis] += 1
                words = [m for wp in spec.waiting_periods.value for cond in wp.applies_to
                         if (m := condition_match(cond, c.diagnosis, "waiting_period"))
                         and not m.literal]
                words += [m for s in spec.sub_limits.value
                          if (m := condition_match(s.name, c.diagnosis, "sub_limit"))
                          and not m.literal]
                for m in words:
                    by_word[f"{m.word} <- {m.term.term} ({m.term.code})"] += 1
                if len(examples) < 10:
                    examples.append({"spec": f.name, "claim": c.claim_id, "diagnosis": c.diagnosis,
                                     "keyword": kw, "wait": w, "both": b})
    out = {"synthetic_claims": True, "specs": len(files), "claims": len(claims),
           "seed": a.seed, **dict(counts), "moved_by_diagnosis": dict(by_diag),
           "cited_terms_used": dict(by_word.most_common()),
           "cited_terms_note": "a moved pair counts once for each listed word that matched it",
           "examples": examples}
    write_json(OUT, out, script=__file__, seed=a.seed)
    print({k: v for k, v in out.items() if k != "examples"})


if __name__ == "__main__":
    main()
