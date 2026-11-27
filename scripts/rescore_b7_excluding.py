"""B7 scores with and without the ambulance-rule-ambiguous cases (owner, 27 Nov 2026).

    python scripts/rescore_b7_excluding.py

Offline re-scoring of the stored readings in ``runs/b7/<arm>.rows.jsonl``
with ``scripts/run_b7_readers.py``'s own ``--summarise`` code (letters v2);
no model is called.

**Frozen-key semantics.** B7's reference payable and its letters were built
before the engine applied IRDAI List I item 67 (road ambulance payable only as
the policy's own capped benefit, lead prompt L8(b)). The owner kept those keys
frozen, so the scoring here gives every case's synthetic policy an unlimited
ambulance benefit, which is exactly the earlier engine's behaviour on these
cases (no B7 policy states an ambulance benefit). The "all 200" figures are
then checked against the committed ``results/b7_readers_v2.json``; any
difference is reported, not hidden.

Subsets: all 200 cases, and all but the 27 cases flagged
``ambulance_rule_ambiguous`` in ``results/engine_rule_impact.json``.
Output: ``results/b7_readers_v2_excl_ambulance.json``. Synthetic bills only.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import sourced  # noqa: E402
from bima.schemas.policy_spec import Limit, LimitBasis, PolicySpec  # noqa: E402

OUT = ROOT / "results" / "b7_readers_v2_excl_ambulance.json"
IMPACT = ROOT / "results" / "engine_rule_impact.json"
PUBLISHED = ROOT / "results" / "b7_readers_v2.json"
UNLIMITED = Limit(basis=LimitBasis.NO_LIMIT, per="hospitalisation")


class FrozenKeySpec(PolicySpec):
    """A PolicySpec whose ambulance benefit is unlimited unless one is stated."""

    @classmethod
    def model_validate(cls, obj, *a, **kw):  # type: ignore[override]
        spec = PolicySpec.model_validate(obj, *a, **kw)
        b = spec.ambulance_benefit
        if b is None or b.is_missing or b.value is None:
            spec = spec.model_copy(update={"ambulance_benefit": sourced(
                UNLIMITED, page=1, clause_id="frozen-key semantics (pre-L8(b))")})
        return spec


def _module():
    spec = importlib.util.spec_from_file_location("run_b7_readers",
                                                  ROOT / "scripts" / "run_b7_readers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.PolicySpec = FrozenKeySpec
    return mod


def score(mod, case_ids: set[str] | None, tmp: Path) -> dict:
    """Run the module's summarise on a subset of cases; return its output."""
    cases = json.loads((ROOT / "data" / "benchmarks" / "b7" / "cases.json").read_text(encoding="utf-8"))
    if case_ids is not None:
        cases = [c for c in cases if c["claim_id"] in case_ids]
    tmp.write_text(json.dumps(cases), encoding="utf-8")
    mod.CASES = tmp
    captured = {}
    mod.write_json = lambda path, out, **kw: captured.setdefault("out", out)
    # Rows of cases outside the subset are dropped before scoring.
    real_loads = mod.json.loads
    keep = {c["claim_id"] for c in cases}

    class _J:
        @staticmethod
        def loads(s, *a, **k):
            obj = real_loads(s, *a, **k)
            if isinstance(obj, dict) and "case" in obj and obj["case"] not in keep:
                return {"lines": None}
            return obj

        dumps = staticmethod(json.dumps)

    mod.json = _J
    try:
        mod.summarise("v2")
    finally:
        mod.json = json
    return captured["out"]


HEAD = ("bills_all_lines_found", "payable_exact", "reconciled", "owed_exact")


def brief(out: dict) -> dict:
    res = {}
    for arm, v in out["arms"].items():
        row = {"all": {k: v["all"][k] for k in HEAD},
               "precision": v["all"]["wrongful_deductions"]["precision"],
               "recall": v["all"]["wrongful_deductions"]["recall"],
               "line_recall": v["all"]["line_recall"],
               "by_quality": {q: {k: v["by_quality"][q][k] for k in HEAD}
                              for q in v["by_quality"]}}
        res[arm] = row
    return res


def main() -> None:
    amb = set(json.loads(IMPACT.read_text(encoding="utf-8"))["ambulance_rule_ambiguous"]["b7_cases"])
    tmp = OUT.with_suffix(".cases.tmp.json")
    try:
        full = score(_module(), None, tmp)
        all_ids = {c["claim_id"] for c in json.loads(
            (ROOT / "data" / "benchmarks" / "b7" / "cases.json").read_text(encoding="utf-8"))}
        excl = score(_module(), all_ids - amb, tmp)
    finally:
        tmp.unlink(missing_ok=True)
    published = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    same = {arm: {k: published["arms"][arm]["all"][k] == full["arms"][arm]["all"][k]
                  for k in (*HEAD, "wrongful_deductions", "line_recall")}
            for arm in full["arms"] if arm in published["arms"]}
    out = {"synthetic": True, "letters": "v2", "semantics": "frozen keys (ambulance as before L8(b))",
           "excluded": sorted(amb), "n_excluded": len(amb),
           "letters_consistent_with_engine": {"all": full["letters_consistent_with_engine"],
                                              "excl_ambulance": excl["letters_consistent_with_engine"]},
           "all_200": brief(full), "excl_ambulance": brief(excl),
           "primary_all_200": full["primary"], "primary_excl_ambulance": excl["primary"],
           "matches_published_all_200": same}
    write_json(OUT, out, script=__file__, inputs=[IMPACT, PUBLISHED])
    for arm in out["all_200"]:
        a, e = out["all_200"][arm], out["excl_ambulance"][arm]
        print(f"{arm:20} payable {a['all']['payable_exact']['k']}/{a['all']['payable_exact']['n']}"
              f" -> {e['all']['payable_exact']['k']}/{e['all']['payable_exact']['n']}; all lines "
              f"{a['all']['bills_all_lines_found']['k']} -> {e['all']['bills_all_lines_found']['k']}; "
              f"P/R {a['precision']}/{a['recall']} -> {e['precision']}/{e['recall']}; "
              f"matches published: {all(same.get(arm, {}).values())}")


if __name__ == "__main__":
    main()
