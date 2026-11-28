"""C3 finding (28 Nov 2026): the specified-disease waiting period matched by keyword v. medically.

    python scripts/b3_waitlist_medical_impact.py

The engine (``bima.engine.claims.check_admissibility``) applies the
specified-disease waiting period (Excl02) only when one of the words in
``applies_to`` is a substring of the diagnosis. The hand-calc sheet prints that
list as "specific_disease 24 months (cataract, hernia, haemorrhoids, calculus,
fibroid, osteoarthritis)" (``bima.models.deduction_a1.describe_policy``),
without the "applies when the diagnosis mentions" wording the sub-limit lines
carry. On 28 Nov 2026 Daksh and Amey adjudicated claim B3-20261111-00093
(diagnosis "Cholelithiasis", 8 of 24 months served) as **differ**: under the
sheet's text gallstone disease is "calculus", so the claim is repudiated.

This script changes no engine behaviour and no frozen key. It

1. re-does the 00093 arithmetic both ways in ``Decimal`` from the claim's own
   bill and policy (``hand_check_00093``), without calling the engine;
2. counts, in every stored claim set, the claims whose diagnosis is medically in
   a disease group the policy lists but is not matched by the keyword test,
   using the explicit synonym table ``SYNONYMS`` below;
3. computes what the medical reading would move: each case is re-run through
   the unchanged engine with a *copy* of its policy whose lists also carry the
   synonyms that match the diagnosis (waiting period alone; sub-limit alone;
   both). Nothing is written back.

Synthetic bills and synthetic policies throughout.

**Superseded as the rule, 28 Nov 2026.** The owner decided the medical reading
("Match the waiting-period disease list (and sub-limits) medically, using a
fixed, cited synonym table, no LLM"); the engine now matches by the cited
table in ``bima.engine.disease_synonyms``. This script is the record of the
draft count made before that decision: it runs the engine in the superseded
keyword mode (``matching(waiting_period=False, sub_limit=False)``) so that it
still reproduces ``results/b3_waitlist_medical_impact.json``. The re-keying
itself is ``scripts/b3_rekey_medical.py``.
"""
from __future__ import annotations

import ast
import json
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.engine.claims import adjudicate  # noqa: E402
from bima.engine.disease_synonyms import matching  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.claim import ClaimInput  # noqa: E402
from bima.schemas.policy_spec import PolicySpec, SubLimit  # noqa: E402

SETS = {"b3_dev": "data/benchmarks/b3/dev.json", "b3_test": "data/benchmarks/b3/test.json",
        "b3_hard": "data/benchmarks/b3/hard.json", "b7_cases": "data/benchmarks/b7/cases.json"}
OUT = ROOT / "results" / "b3_waitlist_medical_impact.json"
KIT = ROOT / "tools" / "handcalc" / "kit.json"
AUDIT = ROOT / "results" / "b3_answer_key_audit.json"
RULE_IMPACT = ROOT / "results" / "engine_rule_impact.json"
CLAIM_00093 = "B3-20261111-00093"

#: The medical reading, written down. Each listed group (the words the B3
#: generator puts in ``applies_to`` and in sub-limit names) maps to lower-case
#: substrings of a diagnosis that mean a disease of that group. The group word
#: itself is first, so the keyword test is the first entry of each row.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "calculus": ("calculus", "calculi",
                 "cholelithiasis", "choledocholithiasis",          # gallstones, bile-duct stones
                 "nephrolithiasis", "urolithiasis", "ureterolithiasis",  # urinary-tract stones
                 "sialolithiasis",                                 # salivary stones
                 "gallstone", "gall stone", "gall bladder stone", "gallbladder stone",
                 "kidney stone", "renal stone", "ureteric stone", "urinary stone",
                 "bladder stone"),
    "cataract": ("cataract", "phacoemulsification", "lens opacity", "lenticular opacity"),
    "hernia": ("hernia", "hernioplasty", "herniorrhaphy", "herniotomy"),
    "haemorrhoids": ("haemorrhoids", "haemorrhoid", "hemorrhoid", "piles"),
    "fibroid": ("fibroid", "leiomyoma", "fibromyoma", "myoma"),
    "osteoarthritis": ("osteoarthritis", "osteoarthrosis", "osteo-arthritis", "osteo arthritis",
                       "degenerative joint disease", "gonarthrosis", "coxarthrosis"),
}


def keyword_groups(diagnosis: str | None, words) -> list[str]:
    """The engine's test: a listed word that is a substring of the diagnosis."""
    diag = (diagnosis or "").lower()
    return [w for w in words if w.lower() in diag]


def medical_groups(diagnosis: str | None, words) -> list[str]:
    """Listed groups the diagnosis is medically in, by ``SYNONYMS``."""
    diag = (diagnosis or "").lower()
    return [w for w in words if any(s in diag for s in SYNONYMS.get(w.lower(), (w.lower(),)))]


def synonyms_hit(diagnosis: str | None, group: str) -> list[str]:
    diag = (diagnosis or "").lower()
    return [s for s in SYNONYMS.get(group.lower(), ()) if s in diag]


def medical_spec(spec: PolicySpec, claim: ClaimInput, *, wait: bool, sub: bool) -> PolicySpec:
    """A copy of the policy whose lists also carry the synonyms that match this
    diagnosis, so the unchanged engine applies the medical reading."""
    data = spec.model_copy(deep=True)
    if wait:
        for wp in data.waiting_periods.value:
            if wp.kind == "specific_disease":
                extra = [s for g in wp.applies_to for s in synonyms_hit(claim.diagnosis, g)]
                wp.applies_to = list(wp.applies_to) + [s for s in extra if s not in wp.applies_to]
    if sub:
        add = []
        for sl in data.sub_limits.value:
            if keyword_groups(claim.diagnosis, [sl.name]):
                continue                                    # the engine already applies it
            hits = synonyms_hit(claim.diagnosis, sl.name)
            if hits:
                add.append(SubLimit(name=hits[0], limit=sl.limit, applies_to_codes=sl.applies_to_codes))
        data.sub_limits.value = list(data.sub_limits.value) + add
    return data


def rs(v) -> str:
    """Rupees to paise, as text (the engine returns Decimal 0 on repudiation)."""
    return str(Decimal(v).quantize(Decimal("0.01"), ROUND_HALF_UP))


def _load(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def months_between(inception: date, admission: date) -> int:
    """Whole months served, written out again here (not the engine's property)."""
    m = (admission.year - inception.year) * 12 + (admission.month - inception.month)
    return m - 1 if admission.day < inception.day else m


def hand_check_00093(case: dict) -> dict:
    """B3-20261111-00093 by hand, in Decimal, from the stored bill and policy.

    Only the rules this claim triggers are written out; each precondition is
    asserted from the data, so the function fails rather than mis-computes if
    the case is not the one the adjudication describes."""
    spec, claim = case["spec"], case["claim"]
    two = Decimal("0.01")
    lines = claim["lines"]
    gross = sum((Decimal(ln["amount"]) for ln in lines), Decimal(0))
    nonpay = sum((Decimal(ln["amount"]) for ln in lines if ln["is_non_payable"]), Decimal(0))
    after_np = gross - nonpay
    si = Decimal(spec["sum_insured"]["value"]["amount"])
    room = spec["room_rent"]["normal_room"]["value"]
    assert room["basis"] == "pct_sum_insured" and int(claim["icu_days"]) == 0
    room_limit = (si * Decimal(room["percent"]) / 100).quantize(two, ROUND_HALF_UP)
    charged = Decimal(claim["room_rate_charged"])
    assert charged <= room_limit                     # no room excess, no proportionate deduction
    diag = claim["diagnosis"]
    assert not keyword_groups(diag, [s["name"] for s in spec["sub_limits"]["value"]])
    assert spec["cumulative_bonus_pct"]["value"] is None
    used = Decimal(claim["sum_insured_already_used"])
    available = si - used
    admissible = min(after_np, available)
    deductible = Decimal(spec["deductible"]["value"]["amount"])
    after_ded = max(admissible - deductible, Decimal(0))
    assert spec["co_pay"]["value"] is None
    keyword_payable = after_ded.quantize(two, ROUND_HALF_UP)

    wp = next(w for w in spec["waiting_periods"]["value"] if w["kind"] == "specific_disease")
    served = months_between(date.fromisoformat(claim["policy_inception"]),
                            date.fromisoformat(claim["admission_date"]))
    in_window = served < wp["months"] and not claim["is_accident"]
    kw = keyword_groups(diag, wp["applies_to"])
    med = medical_groups(diag, wp["applies_to"])
    amb = sum((Decimal(ln["amount"]) for ln in lines
               if ln["head"] == "ambulance" and not ln["is_non_payable"]), Decimal(0))
    return {
        "claim_id": case["claim_id"], "diagnosis": diag,
        "steps_keyword_reading": {
            "gross": rs(gross), "non_payable": rs(nonpay), "after_non_payable": rs(after_np),
            "room_rate_charged": rs(charged), "room_limit_1pct_si": str(room_limit),
            "room_excess": "0.00", "proportionate": "not triggered (room within limit)",
            "sub_limit": "none matches the diagnosis",
            "sum_insured_available": rs(available), "admissible": rs(admissible),
            "deductible": rs(deductible), "co_pay": "none",
            "payable": str(keyword_payable)},
        "frozen_key": case["payable"],
        "keyword_reading_matches_key": keyword_payable == Decimal(case["payable"]),
        "waiting_period": {"months": wp["months"], "served": served,
                           "inception": claim["policy_inception"],
                           "admission": claim["admission_date"],
                           "listed": wp["applies_to"], "keyword_match": kw,
                           "medical_match": med,
                           "synonym_used": synonyms_hit(diag, "calculus")},
        "medical_reading_payable": "0.00" if (in_window and med) else str(keyword_payable),
        "medical_reading_ground": (f"Excl02: {served} of {wp['months']} months served; "
                                   f"'{diag}' is in the listed group {med}") if (in_window and med) else None,
        "note_ambulance": (f"the frozen key pays the Rs {amb:,.2f} ambulance line; under today's "
                           f"engine (L8b) the keyword reading would pay "
                           f"{keyword_payable - amb:,.2f}" if amb else None)}


def main() -> None:
    kit_ids = set(json.loads(KIT.read_text(encoding="utf-8"))["claim_ids"])
    audit = json.loads(AUDIT.read_text(encoding="utf-8"))
    audit_sets = {"b3_dev": "dev", "b3_test": "test", "b3_hard": "hard"}
    amb = json.loads(RULE_IMPACT.read_text(encoding="utf-8"))["ambulance_rule_ambiguous"]
    out: dict = {"rule_now": ("engine: Excl02 applies when a word of applies_to is a substring of "
                              "the lower-cased diagnosis (src/bima/engine/claims.py, "
                              "check_admissibility); sub-limits likewise by name "
                              "(adjudicate, step 5)"),
                 "rule_tested": "medical: also any synonym in SYNONYMS for a listed group",
                 "synonyms": {k: list(v) for k, v in SYNONYMS.items()},
                 "applied": False, "sets": {}}
    for name, rel in SETS.items():
        cases = json.loads((ROOT / rel).read_text(encoding="utf-8"))
        if name == "b3_test":
            out["hand_check_00093"] = hand_check_00093(
                next(c for c in cases if c["claim_id"] == CLAIM_00093))
        diag_gap: dict[str, int] = {}
        gap_wait, gap_sub, moved = [], [], []
        for c in cases:
            spec = PolicySpec.model_validate(_load(c["spec"]))
            claim = ClaimInput.model_validate(_load(c["claim"]))
            waits = [w for w in spec.waiting_periods.value if w.kind == "specific_disease"]
            listed_w = [g for w in waits for g in w.applies_to]
            listed_s = [s.name for s in spec.sub_limits.value]
            gw = [g for g in medical_groups(claim.diagnosis, listed_w)
                  if not keyword_groups(claim.diagnosis, [g])]
            gs = [g for g in medical_groups(claim.diagnosis, listed_s)
                  if not keyword_groups(claim.diagnosis, [g])]
            if gw:
                gap_wait.append(c["claim_id"])
            if gs:
                gap_sub.append(c["claim_id"])
            if gw or gs:
                diag_gap[claim.diagnosis] = diag_gap.get(claim.diagnosis, 0) + 1
            if not (gw or gs):
                continue
            now = adjudicate(spec, claim).payable_amount
            res = {k: adjudicate(medical_spec(spec, claim, wait=w, sub=s), claim).payable_amount
                   for k, w, s in (("wait", True, False), ("sub", False, True), ("both", True, True))}
            if any(v != now for v in res.values()):
                months = claim.months_since_inception
                moved.append({
                    "claim_id": c["claim_id"], "stratum": c.get("stratum"),
                    "diagnosis": claim.diagnosis, "months_served": months,
                    "wait_months": [w.months for w in waits],
                    "groups_wait": gw, "groups_sub": gs,
                    "frozen_key": rs(c["payable"]), "engine_now": rs(now),
                    "medical_wait_only": rs(res["wait"]), "medical_sub_only": rs(res["sub"]),
                    "medical_both": rs(res["both"]),
                    "in_handcalc_kit": c["claim_id"] in kit_ids,
                    "answer_key_audit_flags": audit.get(audit_sets.get(name, ""), {})
                    .get("claims", {}).get(c["claim_id"], []),
                    "ambulance_rule_ambiguous": c["claim_id"] in amb.get(name, [])})
        by = {k: [m for m in moved if m[f"medical_{k}"] != m["engine_now"]]
              for k in ("wait_only", "sub_only", "both")}
        out["sets"][name] = {
            "cases": len(cases),
            "diagnosis_medically_in_listed_group_not_keyword": {
                "waiting_period_list": len(gap_wait), "sub_limit_list": len(gap_sub),
                "either": len(set(gap_wait) | set(gap_sub)), "by_diagnosis": diag_gap},
            "would_move": {k: len(v) for k, v in by.items()},
            "would_move_to_repudiation_by_wait": sum(
                m["medical_wait_only"] == "0.00" and m["engine_now"] != "0.00"
                for m in by["wait_only"]),
            "moved": moved}
        print(name, {k: v for k, v in out["sets"][name].items() if k != "moved"})
    hc = out["hand_check_00093"]
    print("00093 keyword", hc["steps_keyword_reading"]["payable"], "medical",
          hc["medical_reading_payable"], "key", hc["frozen_key"])
    write_json(OUT, out, script=__file__,
               inputs=[*(ROOT / p for p in SETS.values()), KIT, AUDIT, RULE_IMPACT])


if __name__ == "__main__":
    with matching(waiting_period=False, sub_limit=False):     # the engine before 28 Nov
        main()
