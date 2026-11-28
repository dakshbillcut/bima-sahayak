"""Re-key B3 and B7 in the wording order (owner decision, 28 Nov 2026): keys_v3.

    python scripts/b3_rekey_order.py

Owner (``OWNER_ANSWERS_28NOV.md`` section 5, item 1): "Every policy uses the
insurers' wording order (deductible and co-payment on the admissible amount,
then the sum-insured cap). Make it keys_v3 beside v1 and v2 (all kept),
re-score every stored run on it at no cost, and use v3 for the paper's main
numbers with v1 and v2 in the appendix."

The locked sets (``data/benchmarks/b3/{dev,test,hard}.json``,
``data/benchmarks/b7/cases.json``) and the version-2 keys
(``keys_v2.json``) are not touched; this script checks both hashes and writes
``keys_v3.json`` beside them. Every key in it is computed with the frozen-key
semantics of ``scripts/b3_rekey_medical.py`` (an unlimited ambulance benefit
where the synthetic policy states none, the engine before L8(b)), so only the
stage order and the disease match move a key:

* ``v1``, ``v2_wait``, ``v2_both``: recomputed in the old order
  (``stage_order("cap_first")``); they must equal ``keys_v2.json`` exactly, or
  the script stops.
* ``v3``: the wording order with the ``v2_wait`` match (waiting-period list by
  cited disease group, sub-limits literal, as the models' sheets stated a
  keyword rule for sub-limits). **The main key from 28 Nov 2026.**
* ``v3_both``: the wording order with waiting periods and sub-limits by
  disease group (the engine's default).

A claim moves when its ``v3`` key differs from its ``v2_wait`` key; it is
classed by what the order changes (deductible only, co-pay only, both). The
moved sets are compared with RD's sensitivity
(``results/review_rd.json``, ``d1_order_sensitivity_b3_b7``). Synthetic bills
and policies; no model is called.
"""
from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import CAP_FIRST, WORDING, adjudicate, stage_order  # noqa: E402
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
FAMILY = {"b3_dev": ("b3", "dev"), "b3_test": ("b3", "test"), "b3_hard": ("b3", "hard"),
          "b7_cases": ("b7", "cases")}
KEYS_V2 = {"b3": ROOT / "data" / "benchmarks" / "b3" / "keys_v2.json",
           "b7": ROOT / "data" / "benchmarks" / "b7" / "keys_v2.json"}
KEYS_V3 = {"b3": ROOT / "data" / "benchmarks" / "b3" / "keys_v3.json",
           "b7": ROOT / "data" / "benchmarks" / "b7" / "keys_v3.json"}
RD = ROOT / "results" / "review_rd.json"
OUT = ROOT / "results" / "b3_rekey_order.json"
UNLIMITED = Limit(basis=LimitBasis.NO_LIMIT, per="hospitalisation")
OWNER = ("Every policy uses the insurers' wording order (deductible and co-payment on the "
         "admissible amount, then the sum-insured cap). Make it keys_v3 beside v1 and v2 (all "
         "kept), re-score every stored run on it at no cost, and use v3 for the paper's main "
         "numbers with v1 and v2 in the appendix.")
#: reading -> (stage order, waiting-period match medical, sub-limit match medical)
READINGS = {"v1": (CAP_FIRST, False, False), "v2_wait": (CAP_FIRST, True, False),
            "v2_both": (CAP_FIRST, True, True), "v3": (WORDING, True, False),
            "v3_both": (WORDING, True, True)}
DESCRIBE = {
    "v1": "cap first; literal keyword match (the frozen key; superseded 28 Nov 2026)",
    "v2_wait": "cap first; waiting-period list by cited disease group, sub-limits literal "
               "(superseded by v3 on 28 Nov 2026)",
    "v2_both": "cap first; waiting periods and sub-limits by cited disease group",
    "v3": "wording order (deductible, then co-payment, then the sum-insured cap); "
          "waiting-period list by cited disease group, sub-limits literal (the main key "
          "from 28 Nov 2026)",
    "v3_both": "wording order; waiting periods and sub-limits by cited disease group",
}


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


def payable(spec: PolicySpec, claim: ClaimInput, reading: str):
    order, wait, sub = READINGS[reading]
    with stage_order(order), matching(waiting_period=wait, sub_limit=sub):
        return adjudicate(spec, claim)


def order_cause(res) -> str:
    """Which late stages the wording order moved ahead of the cap."""
    ids = {s.rule_id for s in res.steps}
    ded, cop = "deductible" in ids, "co_pay" in ids
    return "both" if ded and cop else "deductible" if ded else "co_pay" if cop else "neither"


def rekey(cases: list[dict]) -> tuple[dict, list[dict]]:
    keys, moved = {}, []
    for c in cases:
        spec = frozen(PolicySpec.model_validate(c["spec"]))
        claim = ClaimInput.model_validate(c["claim"])
        res = {r: payable(spec, claim, r) for r in READINGS}
        k = {r: rs(v.payable_amount) for r, v in res.items()}
        keys[c["claim_id"]] = k
        if k["v3"] != k["v2_wait"] or k["v3_both"] != k["v2_both"]:
            moved.append({
                "claim_id": c["claim_id"], "stratum": c.get("stratum"),
                "v1": k["v1"], "v2_wait": k["v2_wait"], "v3": k["v3"],
                "v2_both": k["v2_both"], "v3_both": k["v3_both"],
                "difference_v3_minus_v2_wait": rs(Decimal(k["v3"]) - Decimal(k["v2_wait"])),
                "moves_in": [r for r, base in (("v3", "v2_wait"), ("v3_both", "v2_both"))
                             if k[r] != k[base]],
                "cause": order_cause(res["v3"]),
                "admissible": rs(res["v3"].admissible_amount)})
    return keys, moved


def main() -> None:
    out: dict = {"owner_decision_28_nov": OWNER, "synthetic": True,
                 "semantics": "frozen keys (ambulance as before L8(b)); only the stage order "
                              "and the disease match change",
                 "readings": DESCRIBE, "main_reading": "v3", "sets": {}, "locks": {},
                 "keys_v2_reproduced": {}}
    v2 = {fam: json.loads(p.read_text(encoding="utf-8")) for fam, p in KEYS_V2.items()}
    rd = json.loads(RD.read_text(encoding="utf-8"))["d1_order_sensitivity_b3_b7"]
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
        keys, moved = rekey(cases)
        fam, part = FAMILY[name]
        old = v2[fam]["keys"][part]
        bad = [cid for cid, k in keys.items()
               if any(k[r] != old[cid][r] for r in ("v1", "v2_wait", "v2_both"))]
        frozen_bad = [c["claim_id"] for c in cases
                      if Decimal(keys[c["claim_id"]]["v1"]) != Decimal(c["payable"])]
        if bad or frozen_bad or set(keys) != set(old):
            sys.exit(f"{name}: the cap-first readings do not reproduce keys_v2 / the frozen "
                     f"payable ({len(bad)} / {len(frozen_bad)} claims, first "
                     f"{(bad or frozen_bad)[:5]}); stop")
        out["keys_v2_reproduced"][name] = {"claims": len(keys), "v1_v2_wait_v2_both_equal": True,
                                           "v1_equals_locked_payable": True}
        ids = {r: sorted(m["claim_id"] for m in moved if r in m["moves_in"])
               for r in ("v3", "v3_both")}
        rd_ids = {r: sorted(x["claim_id"] for x in rd[name][r]["rows"])
                  for r in ("v1", "v2_wait", "v2_both")}
        rd_alt = {r: {x["claim_id"]: x["deductible_and_co_pay_first"] for x in rd[name][r]["rows"]}
                  for r in ("v2_wait", "v2_both")}
        diffs = [Decimal(m["difference_v3_minus_v2_wait"]) for m in moved if "v3" in m["moves_in"]]
        out["sets"][name] = {
            "cases": len(cases),
            "moved": {r: len(v) for r, v in ids.items()},
            "moved_ids": ids,
            "by_cause_v3": {c: sorted(m["claim_id"] for m in moved
                                      if "v3" in m["moves_in"] and m["cause"] == c)
                            for c in ("deductible", "co_pay", "both")},
            "difference_v3_minus_v2_wait": {
                "min": rs(min(diffs, default=Decimal(0))), "max": rs(max(diffs, default=Decimal(0))),
                "sum": rs(sum(diffs, Decimal(0)))},
            "v3_never_below_v2_wait": all(Decimal(k["v3"]) >= Decimal(k["v2_wait"])
                                          for k in keys.values()),
            "rd_sensitivity": {
                "moved_by_reading": {r: len(v) for r, v in rd_ids.items()},
                "same_ids_as_v3": rd_ids["v2_wait"] == ids["v3"],
                "same_ids_as_v3_both": rd_ids["v2_both"] == ids["v3_both"],
                "same_amounts_v3": all(keys[c]["v3"] == a for c, a in rd_alt["v2_wait"].items()),
                "same_amounts_v3_both": all(keys[c]["v3_both"] == a
                                            for c, a in rd_alt["v2_both"].items())},
            "claims": moved}
        files[fam][part] = keys
        s = out["sets"][name]
        print(name, s["moved"], {c: len(v) for c, v in s["by_cause_v3"].items()},
              s["difference_v3_minus_v2_wait"], "RD same:", s["rd_sensitivity"])
    for fam, path in KEYS_V3.items():
        body = {"owner_decision_28_nov": OWNER, "synthetic": True,
                "supersedes": {"keys_v2": {"file": str(KEYS_V2[fam].relative_to(ROOT)).replace(
                    "\\", "/"), "sha256": sha256(KEYS_V2[fam])},
                    **{n: out["locks"][n] for n in SETS if n.startswith(fam)}},
                "key_field_superseded": "payable (kept unchanged in the locked files)",
                "main_reading": "v3",
                "readings": DESCRIBE, "semantics": out["semantics"],
                "matcher": "bima.engine.disease_synonyms (ICD-10 WHO 2019, checked 28 Nov 2026)",
                "stage_order": "bima.engine.claims.stage_order (wording | cap_first)",
                "made_by": "scripts/b3_rekey_order.py", "keys": files[fam]}
        path.write_bytes((json.dumps(body, indent=1) + "\n").encode("utf-8"))
        out.setdefault("keys_v3", {})[fam] = {
            "file": str(path.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(path)}
    write_json(OUT, out, script=__file__,
               inputs=[*(ROOT / p for p in SETS.values()), *KEYS_V2.values(), RD])


if __name__ == "__main__":
    main()
