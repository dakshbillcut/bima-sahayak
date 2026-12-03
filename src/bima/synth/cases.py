"""B3 claim cases: a varied policy plus a claim, tagged with the engine stages they trigger.

The October generator (`bima.synth.bills`) pairs every bill with one fixed
policy (10% co-pay, 1%-of-SI room cap, proportionate deduction, no
deductible, no sub-limits), never generates ICU and never touches an
exclusion. On its claims the engine's stages fire in one pattern, so "four
stages" there is one rule, not four interacting ones (B1 answers, Q2).

This module leaves that generator untouched (earlier experiments are
prefixes of its seeds) and builds on it:

* **policies vary**: sum insured, cumulative bonus, deductible, co-pay
  (always or above an age), room and ICU caps (percent of SI, rupees, or
  none), proportionate deduction and its exempt heads, sub-limits keyed to
  the diagnosis, waiting periods, and listed exclusions;
* **ICU stays**, ICU-only. Mixed ward + ICU stays are left out: the engine
  applies one limit to the whole stay (Track A's A0.3 pins this as a known
  limitation), so the answer key on a mixed stay is itself open;
* **exclusions**: maternity (Excl18) when the policy has no maternity
  benefit, line-level dietary supplements (Excl14), and investigation-only
  admissions (Excl04) asserted as a fact of the case;
* **prior utilisation** this policy year, so the sum-insured cap binds;
* every case is **tagged** with the stages the engine actually applied.

Strata (B3): ``interacting_rules`` counts the money rules that changed the
payable amount after non-payable removal: room (cap and proportionate
deduction count once), sub-limit, sum-insured cap, deductible, co-pay, and
line-level policy exclusions. easy <= 1 (or repudiated), medium = 2,
hard >= 3.
"""
from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal

from ..engine.claims import adjudicate
from ..schemas.build import absent, sourced
from ..schemas.claim import Adjudication, ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Exclusion,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    SubLimit,
    WaitingPeriod,
)
from .bills import GENERATOR_VERSION, generate_bill

DOC = "synth-b3"

#: Money rules counted for the strata. Room cap and proportionate deduction
#: are one rule; non-payable removal is not counted (it fires on every claim).
INTERACTING = {
    "room_rent_cap": "room", "room_rent_proportionate": "room",
    "sub_limit": "sub_limit", "sum_insured_cap": "sum_insured_cap",
    "deductible": "deductible", "co_pay": "co_pay", "policy_exclusion": "policy_exclusion",
}

#: Sub-limits keyed by a word the engine finds in the diagnosis.
SUB_LIMITS: list[tuple[str, list[tuple[str, int]]]] = [
    ("cataract", [("abs", 40_000), ("abs", 50_000), ("pct", 10)]),
    ("hernia", [("abs", 50_000), ("abs", 75_000)]),
    ("knee", [("abs", 150_000), ("abs", 200_000), ("pct", 25)]),
    ("fibroid", [("abs", 60_000), ("abs", 80_000)]),
    ("calculus", [("abs", 50_000), ("abs", 70_000)]),
    ("haemorrhoids", [("abs", 40_000), ("abs", 50_000)]),
    ("coronary", [("pct", 30), ("pct", 50)]),
    ("caesarean", [("abs", 50_000), ("abs", 35_000)]),
]
SPECIFIC_DISEASES = ["cataract", "hernia", "haemorrhoids", "calculus", "fibroid", "osteoarthritis"]
EXEMPT_SETS = [["pharmacy", "consumables", "implant"],
               ["pharmacy", "consumables", "implant", "ambulance"],
               ["consumables", "implant"], []]
ICU_RATES = [8_000, 12_000, 15_000, 20_000, 25_000]
ICU_LIKELY = ("dengue", "pneumonia", "coronary", "meningioma")
EXCLUSION_TEXT = {
    "Excl04": "Investigation and Evaluation",
    "Excl09": "Hazardous or Adventure sports",
    "Excl12": "Alcoholism, drug or substance abuse",
    "Excl14": "Dietary supplements and substances",
    "Excl18": "Maternity",
}


def _limit(kind: str, value: int, per: str = "day") -> Limit:
    if kind == "pct":
        return Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal(value), per=per)
    if kind == "abs":
        return Limit(basis=LimitBasis.ABSOLUTE, amount=Decimal(value), per=per)
    return Limit(basis=LimitBasis.NO_LIMIT, per=per)


def _s(value, clause: str, quote: str, page: int = 2):
    return sourced(value, doc_id=DOC, page=page, clause_id=clause, quote=quote)


def random_policy(rng: random.Random, sum_insured: Decimal) -> PolicySpec:
    """A policy with independently varied terms (see the module docstring)."""
    bonus = rng.choice([0, 0, 0, 10, 25, 50])
    deductible = rng.choice([0, 0, 0, 0, 0, 25_000, 50_000, 100_000])
    copay_pct = rng.choice([0, 0, 0, 10, 10, 20])
    copay_age = copay_pct and rng.random() < 0.3

    r = rng.random()
    if r < 0.45:
        normal = ("pct", 1)
    elif r < 0.55:
        normal = ("pct", 2)
    elif r < 0.80:
        normal = ("abs", rng.choice([3_000, 4_000, 5_000, 7_500]))
    else:
        normal = ("none", 0)
    r = rng.random()
    icu = (("pct", 2) if r < 0.5 else
           ("abs", rng.choice([8_000, 10_000, 15_000])) if r < 0.8 else ("none", 0))
    prop = normal[0] != "none" and rng.random() < 0.7
    exempt = rng.choice(EXEMPT_SETS)

    subs = []
    for name, options in SUB_LIMITS:
        if rng.random() < 0.35:
            kind, value = rng.choice(options)
            subs.append(SubLimit(name=name, limit=_limit(kind, value, per="hospitalisation")))

    has_maternity = rng.random() < 0.3
    waits = [WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
             WaitingPeriod(kind="ped", months=rng.choice([24, 36, 48]), exclusion_code="Excl01")]
    if rng.random() < 0.6:
        waits.append(WaitingPeriod(kind="specific_disease", months=24,
                                   applies_to=list(SPECIFIC_DISEASES), exclusion_code="Excl02"))
    if has_maternity:
        waits.append(WaitingPeriod(kind="maternity", months=rng.choice([9, 24])))
    excl = [code for code, p in (("Excl04", 0.8), ("Excl09", 0.5), ("Excl12", 0.8),
                                 ("Excl14", 0.7), ("Excl18", 0.0 if has_maternity else 0.7))
            if rng.random() < p]

    def fmt(lim):
        k, v = lim
        return "no limit" if k == "none" else f"{v}% of sum insured" if k == "pct" else f"Rs {v:,}"

    return PolicySpec(
        insurer="Synthetic General", product_name="Synthetic Health Plan (B3)",
        uin="SYNHLIP26001V012627", doc_id=DOC, source_kind="merged",
        sum_insured=_s(Money(amount=sum_insured), "SCH.1", "Sum Insured", page=1),
        cumulative_bonus_pct=(_s(Decimal(bonus), "SCH.2", f"Cumulative bonus {bonus}%", page=1)
                              if bonus else absent()),
        restoration_available=absent(),
        deductible=(_s(Money(amount=Decimal(deductible)), "SCH.3", f"Deductible Rs {deductible:,}",
                       page=1) if deductible else absent()),
        co_pay=(_s(CoPay(percent=Decimal(copay_pct),
                         applies_when="age_above_60" if copay_age else "always",
                         age_threshold=60 if copay_age else None),
                   "CIS.6", f"{copay_pct}% co-payment") if copay_pct else absent()),
        room_rent=RoomRentRule(
            normal_room=_s(_limit(*normal), "4.1", f"Room rent {fmt(normal)} per day", page=3),
            icu=_s(_limit(*icu), "4.2", f"ICU {fmt(icu)} per day", page=3),
            room_category=absent(),
            proportionate_deduction_applies=_s(
                prop, "4.3", "associated medical expenses payable proportionately"
                if prop else "no proportionate deduction", page=3),
            proportionate_deduction_excluded_heads=_s(
                exempt, "4.3", "excluded from proportionate deduction: "
                + (", ".join(exempt) or "none"), page=3),
        ),
        sub_limits=_s(subs, "4.4", "sub-limits", page=4),
        pre_hospitalisation_days=_s(30, "3.1", "30 days"),
        post_hospitalisation_days=_s(60, "3.2", "60 days"),
        day_care_covered=_s(True, "3.3", "covered"),
        ayush_covered=absent(), domiciliary_covered=absent(),
        waiting_periods=_s(waits, "6", "waiting periods", page=5),
        exclusions=_s([Exclusion(code=c, title=EXCLUSION_TEXT[c], text=EXCLUSION_TEXT[c],
                                 is_standard=True) for c in excl], "7", "exclusions", page=6),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=_s(48, "8.1", "48h", page=7),
            emergency_intimation_hours=_s(24, "8.2", "24h", page=7),
            planned_intimation_hours=_s(48, "8.3", "48h", page=7),
            document_submission_days=_s(15, "8.4", "15d", page=7)),
    )


def _to_icu(claim: ClaimInput, rate: int) -> ClaimInput:
    """Every room day becomes an ICU day at ``rate``; nursing follows the rate."""
    days = claim.length_of_stay_days
    lines = []
    for ln in claim.lines:
        if ln.head is ChargeHead.ROOM:
            day = sum(x.head is ChargeHead.ICU for x in lines) + 1
            lines.append(ln.model_copy(update={
                "description": f"ICU charges (day {day})",
                "head": ChargeHead.ICU, "amount": Decimal(rate), "rate": Decimal(rate)}))
        elif ln.head is ChargeHead.NURSING:
            lines.append(ln.model_copy(update={"amount": Decimal(int(rate * 0.25)) * days}))
        else:
            lines.append(ln)
    return claim.model_copy(update={"lines": lines, "room_rate_charged": Decimal(rate),
                                    "room_category_occupied": "ICU", "icu_days": days})


def stage_tags(result: Adjudication) -> set[str]:
    if result.repudiation_grounds:
        return {"repudiated"}
    return {s.rule_id.split(":")[0] for s in result.steps}


def interacting_rules(stages: set[str]) -> int:
    return len({INTERACTING[s] for s in stages if s in INTERACTING})


def stratum(stages: set[str]) -> str:
    if "repudiated" in stages:
        return "easy"
    k = interacting_rules(stages)
    return "easy" if k <= 1 else "medium" if k == 2 else "hard"


@dataclass
class Case:
    spec: PolicySpec
    claim: ClaimInput
    payable: Decimal
    stages: set[str]
    stratum: str
    repudiation_codes: list[str] = field(default_factory=list)

    @property
    def fingerprint(self) -> str:
        blob = self.spec.model_dump_json() + self.claim.model_dump_json()
        return hashlib.sha256(blob.encode()).hexdigest()

    def to_json(self) -> dict:
        return {"claim_id": self.claim.claim_id, "fingerprint": self.fingerprint,
                "stratum": self.stratum, "stages": sorted(self.stages),
                "interacting_rules": interacting_rules(self.stages),
                "repudiation_codes": self.repudiation_codes, "payable": str(self.payable),
                "spec": json.loads(self.spec.model_dump_json()),
                "claim": json.loads(self.claim.model_dump_json())}


def make_case(rng: random.Random, claim_id: str, *, bill_version: int = GENERATOR_VERSION) -> Case:
    """One case. ``bill_version`` is the bill generator's (``bima.synth.bills``);
    the stored B3 and B7 sets were built on version 1."""
    si = Decimal(rng.choice([300_000, 500_000, 500_000, 750_000, 1_000_000,
                             1_000_000, 1_500_000, 2_500_000]))
    spec = random_policy(rng, si)
    claim = generate_bill(rng, sum_insured=si, claim_id=claim_id, version=bill_version).claim
    diag = (claim.diagnosis or "").lower()

    if rng.random() < (0.5 if any(k in diag for k in ICU_LIKELY) else 0.08):
        claim = _to_icu(claim, rng.choice(ICU_RATES))
    extra = []
    if rng.random() < 0.25:
        extra.append(ClaimLine(description="Protein supplement (oral nutrition)",
                               head=ChargeHead.PHARMACY, amount=Decimal(rng.randint(8, 30) * 100),
                               is_non_payable=True, non_payable_reason="Excl14 dietary supplements"))
    if rng.random() < 0.2:
        extra.append(ClaimLine(description="Ambulance charges", head=ChargeHead.AMBULANCE,
                               amount=Decimal(rng.randint(15, 40) * 100)))
    update: dict = {}
    if extra:
        lines = list(claim.lines) + extra
        for i, ln in enumerate(lines):
            ln.source_line_item_id = i
        update["lines"] = lines
    if rng.random() < 0.2:
        update["sum_insured_already_used"] = Decimal(round(int(si) * rng.uniform(0.3, 0.95), -3))
    if rng.random() < 0.03:
        update["asserted_exclusions"] = ["Excl04"]
    if update:
        claim = claim.model_copy(update=update)
    # keep the admission recent relative to inception for some cases, so waits bite
    if rng.random() < 0.1:
        claim = claim.model_copy(update={
            "policy_inception": claim.admission_date - timedelta(days=rng.randint(10, 700))})

    result = adjudicate(spec, claim)
    stages = stage_tags(result)
    codes = [g.split(":")[0] for g in result.repudiation_grounds]
    return Case(spec=spec, claim=claim, payable=result.payable_amount, stages=stages,
                stratum=stratum(stages), repudiation_codes=codes)


def generate_cases(n: int, *, seed: int, bill_version: int = GENERATOR_VERSION) -> list[Case]:
    rng = random.Random(seed)
    return [make_case(rng, f"B3-{seed}-{i:05d}", bill_version=bill_version) for i in range(n)]
