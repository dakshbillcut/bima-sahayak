"""Re-key B3 and B7 with the medical match (owner decision, 28 Nov 2026).

    python scripts/b3_rekey_medical.py

Owner: "Match the waiting-period disease list (and sub-limits) medically, using
a fixed, cited synonym table, no LLM. Re-key the 5 test claims, keep the old
keys and scores as superseded, and report both."

The frozen keys (``payable`` in ``data/benchmarks/b3/{dev,test,hard}.json`` and
``data/benchmarks/b7/cases.json``) are hash-locked (``results/b3_sets.json``,
``results/b7_benchmark.json``) and are not touched. This script writes the
version-2 keys beside them (``keys_v2.json`` in each folder), in two readings:

* ``v2_wait``: only the specified-disease waiting period (Excl02) is matched
  by the cited disease groups (``bima.engine.disease_synonyms``); sub-limits
  stay literal. The fair reading for models that saw the old sheets, whose
  waiting-period line never stated a keyword test.
* ``v2_both``: waiting periods and sub-limits by disease group (the engine
  now).

Both readings use the engine's stage order of before 28 Nov 2026 (the
sum-insured cap before the deductible and co-pay, ``stage_order("cap_first")``);
the wording-order keys are ``keys_v3.json`` (``scripts/b3_rekey_order.py``).

**Only the medical match moves a key.** Every key is computed with frozen-key
semantics: the case's policy gets an unlimited ambulance benefit, which is the
engine's behaviour before L8(b) on these synthetic policies (none states an
ambulance benefit; ``scripts/rescore_b7_excluding.py``). The script first
checks that, in the superseded keyword mode, this reproduces every frozen key
exactly, and stops otherwise. The L8(b) ambulance rule stays a separate,
flagged matter (``results/engine_rule_impact.json``), as the owner decided on
27 Nov.

Each claim that moves is classed by what moves it: ``wait_only`` (the waiting
period alone moves it, the sub-limit alone does not), ``sub_only``, or
``both_needed`` / ``either``. Synthetic bills and policies throughout; no
model is called.
"""
from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import CAP_FIRST, adjudicate, stage_order  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import sourced  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import Limit, LimitBasis, PolicySpec  # noqa: E402

SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
        "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
LOCKS = {"b3_dev": ("results/b3_sets.json", ("sets", "dev", "sha256")),
         "b3_test": ("results/b3_sets.json", ("sets", "test", "sha256")),
         "b3_hard": ("results/b3_sets.json", ("sets", "hard", "sha256")),
         "b7_cases": ("results/b7_benchmark.json", ("sha256",))}
KEYS_V2 = {"b3": ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json",
           "b7": ROOT / "data" / "benchmarks" / "b7" / "keys_v2.json"}
OUT = ROOT / "results" / "b3_rekey_medical.json"
IMPACT = ROOT / "results" / "engine_rule_impact.json"
DRAFT = ROOT / "results" / "b3_waitlist_medical_impact.json"
UNLIMITED = Limit(basis=LimitBasis.NO_LIMIT, per="hospitalisation")
OWNER = ("Match the waiting-period disease list (and sub-limits) medically, using a fixed, "
         "cited synonym table, no LLM. Re-key the 5 test claims, keep the old keys and scores "
         "as superseded, and report both.")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen(spec: PolicySpec) -> PolicySpec:
    """Ambulance as before L8(b): unlimited unless the policy states a benefit."""
    b = spec.ambulance_benefit
    if b is None or b.is_missing or b.value is None:
        return spec.model_copy(update={"ambulance_benefit": sourced(
            UNLIMITED, page=1, clause_id="frozen-key semantics (pre-L8(b))")})
    return spec


def rs(v: Decimal) -> str:
    return f"{Decimal(v):.2f}"


def payable(spec, claim, *, wait: bool, sub: bool) -> Decimal:
    """The frozen-key semantics: cap-first stage order, the given match."""
    with stage_order(CAP_FIRST), matching(waiting_period=wait, sub_limit=sub):
        return adjudicate(spec, claim).payable_amount


def rekey(cases: list[dict]) -> tuple[dict, list[dict], list[str]]:
    """Version-2 keys are cap-first by definition (the engine's order before
    28 Nov 2026); the wording-order keys are ``keys_v3.json``
    (``scripts/b3_rekey_order.py``)."""
    with stage_order(CAP_FIRST):
        return _rekey(cases)


def _rekey(cases: list[dict]) -> tuple[dict, list[dict], list[str]]:
    keys, moved, mismatch = {}, [], []
    for c in cases:
        spec = PolicySpec.model_validate(c["spec"])
        claim = ClaimInput.model_validate(c["claim"])
        fs = frozen(spec)
        v1 = Decimal(c["payable"])
        kw = payable(fs, claim, wait=False, sub=False)
        if kw != v1:
            mismatch.append(c["claim_id"])
        w = payable(fs, claim, wait=True, sub=False)
        s = payable(fs, claim, wait=False, sub=True)
        b = payable(fs, claim, wait=True, sub=True)
        keys[c["claim_id"]] = {"v1": rs(v1), "v2_wait": rs(w), "v2_both": rs(b)}
        if w != v1 or b != v1:
            klass = ("wait_only" if w != v1 and s == v1 else
                     "sub_only" if s != v1 and w == v1 else "either")
            with matching(waiting_period=False, sub_limit=False):
                today_kw = adjudicate(spec, claim).payable_amount
            moved.append({
                "claim_id": c["claim_id"], "stratum": c.get("stratum"),
                "diagnosis": claim.diagnosis, "months_served": claim.months_since_inception,
                "v1": rs(v1), "v2_wait": rs(w), "v2_sub_alone": rs(s), "v2_both": rs(b),
                "moved_by": klass,
                "moves_in": [r for r, v in (("v2_wait", w), ("v2_both", b)) if v != v1],
                "today_engine_keyword": rs(today_kw),
                "today_engine_medical": rs(adjudicate(spec, claim).payable_amount)})
    return keys, moved, mismatch


def main() -> None:
    out: dict = {"owner_decision_28_nov": OWNER, "synthetic": True,
                 "semantics": "frozen keys (ambulance as before L8(b)); only the match changes",
                 "readings": {"v1": "frozen key (literal keyword; superseded 28 Nov 2026)",
                              "v2_wait": "waiting-period list by cited disease group; "
                                         "sub-limits literal",
                              "v2_both": "waiting periods and sub-limits by cited disease group"},
                 "sets": {}, "locks": {}}
    files: dict[str, dict] = {"b3": {}, "b7": {}}
    for name, rel in SETS.items():
        path = ROOT / rel
        lock_file, keypath = LOCKS[name]
        locked = json.loads((ROOT / lock_file).read_text(encoding="utf-8"))
        for k in keypath:
            locked = locked[k]
        digest = sha256(path)
        out["locks"][name] = {"file": rel, "sha256": digest, "locked_in": lock_file,
                              "matches_lock": digest == locked}
        if digest != locked:
            sys.exit(f"{rel}: sha256 {digest} differs from the lock in {lock_file}; stop")
        cases = json.loads(path.read_text(encoding="utf-8"))
        keys, moved, mismatch = rekey(cases)
        if mismatch:
            sys.exit(f"{name}: frozen-key semantics fail to reproduce {len(mismatch)} keys "
                     f"(first {mismatch[:5]}); stop")
        by = {r: [m["claim_id"] for m in moved if r in m["moves_in"]] for r in ("v2_wait", "v2_both")}
        out["sets"][name] = {
            "cases": len(cases), "v1_reproduced_in_keyword_mode": len(cases),
            "moved": {"v2_wait": len(by["v2_wait"]), "v2_both": len(by["v2_both"])},
            "moved_ids": by,
            "by_cause": {k: [m["claim_id"] for m in moved if m["moved_by"] == k]
                         for k in ("wait_only", "sub_only", "either")},
            "to_repudiation": [m["claim_id"] for m in moved if m["v2_both"] == "0.00"
                               and m["v1"] != "0.00"],
            "claims": moved}
        files[name.split("_")[0]][name.split("_", 1)[1]] = keys
        print(name, out["sets"][name]["moved"], out["sets"][name]["by_cause"])
    for fam, path in KEYS_V2.items():
        body = {"owner_decision_28_nov": OWNER, "synthetic": True,
                "supersedes": {n: out["locks"][n] for n in SETS if n.startswith(fam)},
                "key_field_superseded": "payable (kept unchanged in the locked files)",
                "readings": out["readings"],
                "semantics": out["semantics"],
                "matcher": "bima.engine.disease_synonyms (ICD-10 WHO 2019, checked 28 Nov 2026)",
                "made_by": "scripts/b3_rekey_medical.py", "keys": files[fam]}
        path.write_text(json.dumps(body, indent=1) + "\n", encoding="utf-8", newline="\n")
        out.setdefault("keys_v2", {})[fam] = {"file": str(path.relative_to(ROOT)).replace("\\", "/"),
                                              "sha256": sha256(path)}
    draft = json.loads(DRAFT.read_text(encoding="utf-8"))["sets"]
    out["draft_comparison"] = {
        name: {"draft_wait_only": draft[name]["would_move"]["wait_only"],
               "draft_both": draft[name]["would_move"]["both"],
               "now_v2_wait": out["sets"][name]["moved"]["v2_wait"],
               "now_v2_both": out["sets"][name]["moved"]["v2_both"],
               "same_ids_both": sorted(m["claim_id"] for m in draft[name]["moved"]
                                       if m["medical_both"] != m["engine_now"])
               == sorted(out["sets"][name]["moved_ids"]["v2_both"])}
        for name in SETS}
    write_json(OUT, out, script=__file__, inputs=[*(ROOT / p for p in SETS.values()), DRAFT])


if __name__ == "__main__":
    main()
