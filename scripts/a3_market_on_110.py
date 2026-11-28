"""A3 market flags restated on the 110 standalone hospitalisation specs (L6).

N-A3T-1 and, until 28 Nov, the Terms to watch screen compared each policy with
the 123 in-patient specs of docs/TERM_FLAGS.md §1 (a file-name filter,
``bima.terms.market._is_inpatient``). Owner decision L6 restates coverage
figures on the 110 specs that results/spec_product_lines.json files under
``category == "hospitalisation"``. This script computes the market flags on
both populations with the same rule (``Market.from_specs``, worse than >= 75%
of the policies that state the term) and writes them side by side. Since the
owner's decision of 28 Nov the screen itself uses the 110
(``bima.terms.market.population_files``); the 123 are kept here for comparison.

    python scripts/a3_market_on_110.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

LINES = ROOT / "results" / "spec_product_lines.json"
OUT = ROOT / "results" / "a3_market_flags_110.json"


def standalone_files(lines_path: Path = LINES) -> list[str]:
    """Spec file names with category == "hospitalisation", in file order."""
    rows = json.loads(Path(lines_path).read_text(encoding="utf-8"))["rows"]
    return [r["spec"] for r in rows if r.get("category") == "hospitalisation"]


def summarise(flags_by_policy: dict[str, list[str]]) -> dict:
    """Counts from {policy: [flagged term, ...]}."""
    by_term = Counter(t for terms in flags_by_policy.values() for t in terms)
    return {"policies": len(flags_by_policy),
            "with_a_flag": sum(1 for t in flags_by_policy.values() if t),
            "flags": sum(by_term.values()),
            "by_term": dict(sorted(by_term.items()))}


def _run(specs: dict[str, object]) -> dict[str, list[str]]:
    from bima.terms.market import Market
    m = Market.from_specs(list(specs.values()))
    return {name: sorted(f.term for f in m.flags(spec)) for name, spec in specs.items()}


def main() -> None:
    from bima.eval.stats import wilson
    from bima.runprov import write_json
    from bima.schemas.policy_spec import PolicySpec
    from bima.terms.market import SPECS, _is_inpatient

    def load(name: str):
        return PolicySpec.model_validate_json((SPECS / name).read_text(encoding="utf-8"))

    old_names = [p.name for p in sorted(SPECS.glob("*.json")) if _is_inpatient(p)]
    new_names = sorted(standalone_files())
    old = _run({n: load(n) for n in old_names})
    new = _run({n: load(n) for n in new_names})

    def block(flags: dict[str, list[str]], label: str) -> dict:
        s = summarise(flags)
        ci = wilson(s["with_a_flag"], s["policies"])
        return {"population": label, **s,
                "share_with_a_flag": round(ci.point, 4),
                "wilson_95": [round(ci.lo, 3), round(ci.hi, 3)],
                "flagged_policies": {k: v for k, v in flags.items() if v}}

    both = sorted(set(old_names) & set(new_names))
    # On the specs in both populations: did the change of market move a flag?
    moved = {n: {"on_123": old[n], "on_110": new[n]} for n in both if old[n] != new[n]}
    payload = {
        "rule": "docs/TERM_FLAGS.md §1: worse than >= 75% of the policies that state the term "
                "(configs/term_flags.json market_worse_than_pct); same code, two populations",
        "old_123_in_patient": block(old, "123 in-patient specs (file-name filter, TERM_FLAGS §1)"),
        "new_110_standalone": block(new, "110 standalone hospitalisation specs "
                                         "(spec_product_lines.json category == hospitalisation, L6)"),
        "overlap": {"in_both": len(both),
                    "only_in_123": sorted(set(old_names) - set(new_names)),
                    "only_in_110": sorted(set(new_names) - set(old_names)),
                    "flags_changed_on_shared_specs": moved},
    }
    write_json(OUT, payload, script=__file__,
               inputs=[LINES, ROOT / "configs" / "term_flags.json"])
    o, n = payload["old_123_in_patient"], payload["new_110_standalone"]
    print(f"  123: {o['with_a_flag']} / {o['policies']} with a flag {o['wilson_95']}, "
          f"{o['flags']} flags")
    print(f"  110: {n['with_a_flag']} / {n['policies']} with a flag {n['wilson_95']}, "
          f"{n['flags']} flags")
    print(f"  shared {len(both)}; only in 123: {len(payload['overlap']['only_in_123'])}; "
          f"only in 110: {len(payload['overlap']['only_in_110'])}; "
          f"flags changed on shared specs: {len(moved)}")
    print(f"  -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
