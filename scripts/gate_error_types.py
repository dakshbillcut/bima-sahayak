"""Examiner finding B4: the gate on realistic error types, not scalar perturbations.

Design, fixed before this script was run:
``reports/review/RB_gate_error_types_design.md``.

On each claim of the locked B3 test set (synthetic bills, varied synthetic
policies) the current engine gives the reference payout P. Each error type
makes a wrong payout W by running the engine on a mutated policy or claim (or
by redoing stages 5 to 8 in another order), and the committed gate checks W
against the *original* policy and claim, with no line items. Types are
reported one by one. The same file holds the gate's false alarms on the
unmutated answers and the section 7.4 scalar perturbations on the same claims.

    python scripts/gate_error_types.py     -> results/gate_error_types.json
    python scripts/gate_error_types.py --version 2 --out results/gate_error_types_v2.json

``--order`` (default ``wording``, the engine's default since 28 Nov 2026) sets
the stage order of the engine, the gate and the canonical order; ``--order
cap_first`` reproduces the files written before. In the wording order T16 to
T18 are the same mistakes relative to the new canonical order, and T21 is the
old order itself.

``--version`` picks the gate (1, the product gate, or 2; see
``reports/review/RB_gate_v2_design.md``).

No API calls, no GPU.
"""
from __future__ import annotations

import argparse
import ast
import json
import random
import statistics
import sys
import warnings
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import (  # noqa: E402
    STAGE_ORDERS,
    WORDING,
    adjudicate,
    check_admissibility,
    current_stage_order,
    stage_order,
)
from bima.engine.disease_synonyms import condition_match  # noqa: E402
from bima.engine.exclusions import line_exclusion_code  # noqa: E402
from bima.eval.gate import gate  # noqa: E402
from bima.eval.stats import wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.build import absent, sourced  # noqa: E402
from bima.schemas.claim import ChargeHead, ClaimInput  # noqa: E402
from bima.schemas.policy_spec import Limit, LimitBasis, Money, PolicySpec  # noqa: E402

SEED = 20261128
TEST = ROOT / "data" / "benchmarks" / "b3" / "test.json"
OUT = ROOT / "results" / "gate_error_types.json"
DESIGN = ROOT / "reports" / "review" / "RB_gate_error_types_design.md"
RUPEE = Decimal("1")
TWO_DP = Decimal("0.01")
SCALAR = [-100, -50, -10, -1, 1, 10, 50, 100]

#: Engine rule ids of stages 5 to 8; every other step belongs to stages 2 to 4.
LATE = {"sub_limit", "sum_insured_cap", "deductible", "co_pay"}
#: Stages 5 to 8 in the engine's order, per stage order (``bima.engine.claims``):
#: the wording order (default since 28 Nov 2026) and the cap-first order the
#: design of this script was written for (``--order cap_first`` reproduces it).
CANONICAL_BY_ORDER = {
    "cap_first": ("sub_limit", "si_cap", "deductible", "co_pay"),
    "wording": ("sub_limit", "deductible", "co_pay", "si_cap"),
}
ORDERS_BY_ORDER = {
    "cap_first": {
        "T16": ("sub_limit", "si_cap", "co_pay", "deductible"),
        "T17": ("sub_limit", "co_pay", "si_cap", "deductible"),
        "T18": ("deductible", "sub_limit", "si_cap", "co_pay"),
    },
    # The same three mistakes relative to the wording order, plus the old order
    # itself as a mistake (T21).
    "wording": {
        "T16": ("sub_limit", "co_pay", "deductible", "si_cap"),
        "T17": ("sub_limit", "deductible", "si_cap", "co_pay"),
        "T18": ("deductible", "sub_limit", "co_pay", "si_cap"),
        "T21": ("sub_limit", "si_cap", "deductible", "co_pay"),
    },
}
TYPE_LABELS_WORDING = {
    "T17": "Stage order: sum-insured cap before co-payment",
    "T18": "Stage order: deductible before sub-limit",
    "T21": "Stage order: sum-insured cap before deductible and co-payment "
           "(the engine's order before 28 Nov 2026)",
}

TYPES = {
    "T01": "Wrong room category: treated as within entitlement (no room limit)",
    "T02": "Wrong room category: ward and ICU limits swapped",
    "T03": "Missed exclusion or waiting period (repudiated claim paid)",
    "T04": "Wrongful repudiation (admissible claim paid 0)",
    "T05": "Missed line-level policy exclusion (Excl14 supplements paid)",
    "T06": "Non-payable (IRDAI list) items paid",
    "T07": "Missed proportionate deduction",
    "T08": "Proportionate deduction applied to exempt heads",
    "T09": "Missed sub-limit",
    "T10": "Missed co-payment",
    "T11": "Age condition on co-payment ignored (applied to everyone)",
    "T12": "Missed deductible",
    "T13": "Deductible applied twice",
    "T14": "Prior use of the sum insured ignored",
    "T15": "Cumulative bonus ignored",
    "T16": "Stage order: co-payment before deductible",
    "T17": "Stage order: co-payment before sum-insured cap",
    "T18": "Stage order: deductible before sub-limit and sum-insured cap",
    "T19": "One payable bill line missed (seeded)",
    "T20": "One payable bill line counted twice (seeded)",
}
TYPES_CAP_FIRST = dict(TYPES)


def configure(order: str) -> None:
    """Set the canonical order, the order mutations and the type table for
    ``order`` (``"wording"`` or ``"cap_first"``)."""
    global CANONICAL, ORDERS, TYPES
    CANONICAL = CANONICAL_BY_ORDER[order]
    ORDERS = ORDERS_BY_ORDER[order]
    TYPES = dict(TYPES_CAP_FIRST)
    if order == "wording":
        TYPES.update(TYPE_LABELS_WORDING)


configure(WORDING)


def r2(x: Decimal) -> Decimal:
    return Decimal(x).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _obj(v):
    # B3 stores the nested objects as Python reprs of dicts.
    return ast.literal_eval(v) if isinstance(v, str) else v


def load_cases(path: Path = TEST) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    return [{"claim_id": r["claim_id"], "stratum": r.get("stratum"),
             "key_v1": Decimal(str(r["payable"])),
             "spec": PolicySpec.model_validate(_obj(r["spec"])),
             "claim": ClaimInput.model_validate(_obj(r["claim"]))} for r in rows]


# ------------------------------------------------------------------ mutations
def _room(spec: PolicySpec, **update) -> PolicySpec:
    return spec.model_copy(update={"room_rent": spec.room_rent.model_copy(update=update)})


def _present(field) -> bool:
    return field is not None and not field.is_missing


def _no_limit():
    return sourced(Limit(basis=LimitBasis.NO_LIMIT, per="day"), quote="no limit")


def _pay(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    return adjudicate(spec, claim).payable_amount


def _flip_lines(claim: ClaimInput, pick) -> ClaimInput | None:
    """Make the non-payable lines that ``pick`` selects payable."""
    lines, hit = [], False
    for ln in claim.lines:
        if ln.is_non_payable and pick(ln):
            lines.append(ln.model_copy(update={"is_non_payable": False,
                                               "non_payable_reason": None}))
            hit = True
        else:
            lines.append(ln)
    return claim.model_copy(update={"lines": lines}) if hit else None


def _is_excl14(ln) -> bool:
    return line_exclusion_code(ln.non_payable_reason) == "Excl14"


def balance_after_stage4(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """The engine's running total after stages 2 to 4."""
    adj = adjudicate(spec, claim)
    total = adj.gross_amount
    for step in adj.steps:
        if step.rule_id.split(":")[0] not in LATE:
            total = step.running_total
    return total


def late_stages(spec: PolicySpec, claim: ClaimInput, balance: Decimal,
                order: tuple[str, ...]) -> Decimal:
    """Stages 5 to 8 of the engine, in ``order``. Mirrors ``adjudicate``."""
    total = r2(balance)
    si = spec.sum_insured.value.amount if _present(spec.sum_insured) else None
    for stage in order:
        if stage == "sub_limit":
            for sub in spec.sub_limits.value or []:
                if condition_match(sub.name, claim.diagnosis, "sub_limit") is None:
                    continue
                cap = sub.limit.resolve(si, total)
                if cap is not None and total > cap:
                    total = r2(total - r2(total - cap))
        elif stage == "si_cap":
            if si is not None and si > 0:
                bonus = (spec.cumulative_bonus_pct.value
                         if _present(spec.cumulative_bonus_pct) else Decimal(0))
                avail = max(r2(si * (1 + bonus / Decimal(100))
                               - claim.sum_insured_already_used), Decimal(0))
                if total > avail:
                    total = r2(total - r2(total - avail))
        elif stage == "deductible":
            if _present(spec.deductible) and spec.deductible.value.amount > 0:
                total = r2(total - r2(min(spec.deductible.value.amount, total)))
        elif stage == "co_pay" and _copay_applies(spec, claim):
            pct = spec.co_pay.value.percent
            total = r2(total - r2(total * pct / Decimal(100)))
    return max(total, Decimal(0))


def _copay_applies(spec: PolicySpec, claim: ClaimInput) -> bool:
    """Mirrors the engine's stage 8 condition."""
    if not _present(spec.co_pay) or spec.co_pay.value.percent <= 0:
        return False
    rule = spec.co_pay.value
    if rule.applies_when.startswith("age_above") and rule.age_threshold is not None:
        return claim.insured_age is not None and claim.insured_age > rule.age_threshold
    if rule.applies_when == "zone_mismatch":
        zone = spec.zone.value if _present(spec.zone) else None
        return bool(zone and claim.zone and zone != claim.zone)
    return True


def _pick_line(claim: ClaimInput, rng: random.Random) -> int | None:
    idx = [i for i, ln in enumerate(claim.lines)
           if not ln.is_non_payable and ln.amount > 0
           and ln.head not in (ChargeHead.ROOM, ChargeHead.ICU)]
    return rng.choice(idx) if idx else None


def wrong_payout(tid: str, spec: PolicySpec, claim: ClaimInput, truth: Decimal,
                 admissible: bool, rng: random.Random) -> Decimal | None:
    """The payout a drafter making error ``tid`` would give; None if it does not apply."""
    rr = spec.room_rent
    if tid == "T01":
        return _pay(_room(spec, normal_room=_no_limit(), icu=_no_limit()), claim)
    if tid == "T02":
        return _pay(_room(spec, normal_room=rr.icu, icu=rr.normal_room), claim)
    if tid == "T03":
        if admissible:
            return None
        s = spec.model_copy(update={"waiting_periods": sourced([], quote="none"),
                                    "exclusions": sourced([], quote="none")})
        return _pay(s, claim.model_copy(update={"asserted_exclusions": []}))
    if tid == "T04":
        return Decimal(0) if admissible and truth > 0 else None
    if tid in ("T05", "T06"):
        pick = _is_excl14 if tid == "T05" else (lambda ln: not _is_excl14(ln))
        c = _flip_lines(claim, pick)
        return None if c is None else _pay(spec, c)
    if tid == "T07":
        if not (_present(rr.proportionate_deduction_applies)
                and rr.proportionate_deduction_applies.value):
            return None
        return _pay(_room(spec, proportionate_deduction_applies=sourced(False, quote="no")),
                    claim)
    if tid == "T08":
        if not (_present(rr.proportionate_deduction_excluded_heads)
                and rr.proportionate_deduction_excluded_heads.value):
            return None
        return _pay(_room(spec, proportionate_deduction_excluded_heads=sourced([], quote="none")),
                    claim)
    if tid == "T09":
        if not (_present(spec.sub_limits) and spec.sub_limits.value):
            return None
        return _pay(spec.model_copy(update={"sub_limits": sourced([], quote="none")}), claim)
    if tid == "T10":
        if not _present(spec.co_pay):
            return None
        return _pay(spec.model_copy(update={"co_pay": absent()}), claim)
    if tid == "T11":
        if not _present(spec.co_pay) or spec.co_pay.value.applies_when == "always":
            return None
        cp = spec.co_pay.value.model_copy(update={"applies_when": "always",
                                                  "age_threshold": None})
        return _pay(spec.model_copy(update={"co_pay": sourced(cp, quote="co-pay")}), claim)
    if tid in ("T12", "T13"):
        if not _present(spec.deductible):
            return None
        new = (absent() if tid == "T12" else
               sourced(Money(amount=spec.deductible.value.amount * 2), quote="deductible"))
        return _pay(spec.model_copy(update={"deductible": new}), claim)
    if tid == "T14":
        if claim.sum_insured_already_used <= 0:
            return None
        return _pay(spec, claim.model_copy(update={"sum_insured_already_used": Decimal(0)}))
    if tid == "T15":
        if not _present(spec.cumulative_bonus_pct):
            return None
        return _pay(spec.model_copy(update={"cumulative_bonus_pct": absent()}), claim)
    if tid in ORDERS:
        if not admissible:
            return None
        return late_stages(spec, claim, balance_after_stage4(spec, claim), ORDERS[tid])
    if tid in ("T19", "T20"):
        i = _pick_line(claim, rng)
        if i is None:
            return None
        lines = list(claim.lines)
        if tid == "T19":
            del lines[i]
        else:
            lines.insert(i + 1, lines[i].model_copy())
        return _pay(spec, claim.model_copy(update={"lines": lines}))
    raise KeyError(tid)


# ------------------------------------------------------------------- scoring
def check_kind(violations: list[str]) -> str:
    """Which gate check fired first: repudiation, zero floor, bill, or interval bound."""
    v = " | ".join(violations)
    if "is repudiated" in v:
        return "repudiation"
    if "payable is 0 on an admissible claim" in v:
        return "zero_floor"
    if "exceeds the bill" in v or "is negative" in v:
        return "elementary"
    if "the most the policy can pay" in v:
        return "upper_bound"
    if "the least the policy can pay" in v:
        return "lower_bound"
    return "other"


def rate_block(caught: int, n: int) -> dict:
    miss = n - caught
    w = wilson(miss, n)
    return {"n": n, "caught": caught, "missed": miss,
            "miss_rate": None if n == 0 else round(miss / n, 4),
            "miss_rate_wilson_95": None if n == 0 else [round(w.lo, 4), round(w.hi, 4)]}


def run(cases: list[dict], version: int = 1) -> dict:
    prepared = []
    for c in cases:
        spec, claim = c["spec"], c["claim"]
        adj = adjudicate(spec, claim)
        prepared.append((c, adj.payable_amount, not check_admissibility(spec, claim)))

    # ---- the stage-order re-implementation must reproduce the engine
    reproduce = sum(late_stages(c["spec"], c["claim"],
                                balance_after_stage4(c["spec"], c["claim"]),
                                CANONICAL) == truth
                    for c, truth, adm in prepared if adm)
    n_adm = sum(adm for _, _, adm in prepared)

    # ---- controls: the gate on the unmutated engine answers
    alarms = []
    for c, truth, adm in prepared:
        g = gate(c["spec"], c["claim"], truth, version=version)
        if g.flagged:
            alarms.append({"claim_id": c["claim_id"], "check": check_kind(g.violations),
                           "zero_admissible": adm and truth == 0})
    kinds = Counter(a["check"] for a in alarms)
    fa = wilson(len(alarms), len(prepared))
    controls = {
        "claims": len(prepared), "false_alarms": len(alarms),
        "rate": round(len(alarms) / len(prepared), 4),
        "wilson_95": [round(fa.lo, 4), round(fa.hi, 4)],
        "by_check": dict(kinds),
        "zero_payable_admissible_claims": sum(1 for _, t, adm in prepared if adm and t == 0),
        "flagged_claim_ids": [a["claim_id"] for a in alarms],
    }
    rest = len(prepared) - controls["zero_payable_admissible_claims"]
    rest_alarms = sum(1 for a in alarms if not a["zero_admissible"])
    w_rest = wilson(rest_alarms, rest)
    controls["excluding_zero_payable_admissible"] = {
        "claims": rest, "false_alarms": rest_alarms,
        "wilson_95": [round(w_rest.lo, 4), round(w_rest.hi, 4)]}

    # ---- error types
    types = {}
    for tid, label in TYPES.items():
        applies = changed = caught = over = under = 0
        rel, by_check, missed_ids = [], Counter(), []
        for i, (c, truth, adm) in enumerate(prepared):
            rng = random.Random(SEED * 1000 + i)
            if tid == "T20":
                rng.random()            # T19 and T20 draw from separate positions
            w = wrong_payout(tid, c["spec"], c["claim"], truth, adm, rng)
            if w is None:
                continue
            applies += 1
            if abs(w - truth) <= RUPEE:
                continue
            changed += 1
            over += w > truth
            under += w < truth
            if truth > 0:
                rel.append(float(abs(w - truth) / truth))
            g = gate(c["spec"], c["claim"], w, version=version)
            if g.flagged:
                caught += 1
                by_check[check_kind(g.violations)] += 1
            elif len(missed_ids) < 10:
                missed_ids.append(c["claim_id"])
        types[tid] = {"error": label, "applies": applies,
                      "no_change": applies - changed, **rate_block(caught, changed),
                      "over": over, "under": under,
                      "median_rel_error": round(statistics.median(rel), 4) if rel else None,
                      "caught_by": dict(by_check), "first_missed": missed_ids}

    # ---- scalar perturbations on the same claims (section 7.4's design)
    payable = [(c, t) for c, t, adm in prepared if t > 0]
    scalar = []
    for pct in SCALAR:
        factor = Decimal(100 + pct) / Decimal(100)
        hit = sum(gate(c["spec"], c["claim"], (t * factor).quantize(TWO_DP),
                       version=version).flagged
                  for c, t in payable)
        scalar.append({"perturbation_pct": pct, **rate_block(hit, len(payable))})

    # ---- interval position of the reference payout
    widths, gap_lo, at_lo, pinned = [], [], 0, 0
    for c, t in payable:
        g = gate(c["spec"], c["claim"], t, version=version)
        b = c["claim"].gross_amount
        widths.append(g.relative_width)
        gap_lo.append(float((t - g.p_lo) / b))
        at_lo += (t - g.p_lo) <= RUPEE
        pinned += (g.p_hi - g.p_lo) <= Decimal("1.01")

    return {
        "synthetic": True,
        "gate_version": version,
        "stage_order": current_stage_order(),
        "design": "reports/review/RB_gate_error_types_design.md",
        "reference": "current engine (medical disease matching, ambulance rule), not the frozen v1 key",
        "claims": len(prepared),
        "engine_equals_frozen_v1_key": sum(t == c["key_v1"] for c, t, _ in prepared),
        "admissible": n_adm, "repudiated": len(prepared) - n_adm,
        "payable_gt_0": len(payable),
        "stage_order_reimplementation_reproduces_engine": f"{reproduce}/{n_adm}",
        "seed_line_choice": SEED,
        "controls": controls,
        "error_types": types,
        "scalar_perturbations": scalar,
        "interval": {
            "n": len(payable),
            "width_share_of_bill_median": round(statistics.median(widths), 4),
            "pinned_within_rs1": pinned,
            "truth_minus_p_lo_share_of_bill_median": round(statistics.median(gap_lo), 4),
            "truth_within_rs1_of_p_lo": at_lo,
        },
    }


def main() -> None:
    warnings.filterwarnings("ignore")
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, choices=(1, 2), default=1)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--order", choices=STAGE_ORDERS, default=WORDING,
                    help="engine and gate stage order (cap_first reproduces the files "
                         "written before 28 Nov 2026)")
    args = ap.parse_args()
    configure(args.order)
    with stage_order(args.order):
        out = run(load_cases(), version=args.version)
    ctl = out["controls"]
    print(f"{out['claims']} claims; engine = frozen v1 key on "
          f"{out['engine_equals_frozen_v1_key']}; admissible {out['admissible']}; "
          f"payable {out['payable_gt_0']}; stage re-implementation "
          f"{out['stage_order_reimplementation_reproduces_engine']}")
    print(f"controls: {ctl['false_alarms']} false alarms of {out['claims']} "
          f"{ctl['by_check']}")
    for tid, r in out["error_types"].items():
        print(f"{tid} {r['error'][:58]:<58} n={r['n']:>3} caught={r['caught']:>3} "
              f"miss={r['miss_rate']} {r['miss_rate_wilson_95']}")
    for r in out["scalar_perturbations"]:
        print(f"scalar {r['perturbation_pct']:+}%: {r['caught']}/{r['n']}")
    print(out["interval"])
    write_json(args.out, out, script=__file__, seed=SEED,
               inputs=[TEST, DESIGN, DESIGN.with_name("RB_gate_v2_design.md"),
                       ROOT / "src" / "bima" / "eval" / "gate.py",
                       ROOT / "src" / "bima" / "engine" / "claims.py",
                       ROOT / "src" / "bima" / "engine" / "disease_synonyms.py"])
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
