"""Building a PolicySpec and a ClaimInput from request JSON, and running them.

This is the one place where untrusted input becomes engine input, so it is also
the place that decides what "unknown" means. A Customer Information Sheet
routinely omits fields. The schema distinguishes `sourced(value, doc, page,
quote)` from `absent()`, and the engine behaves differently for each — treating
an unknown sum insured as zero over-deducted on 87% of real specs (silent bug
10). A request that omits a field therefore produces `absent()`, never 0.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from ..engine.claims import adjudicate, check_admissibility
from ..eval.gate import gate
from ..reference.non_payable import match as match_non_payable
from ..schemas.build import absent, sourced
from ..schemas.claim import ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    WaitingPeriod,
)

DOC = "demo_cis"

HEADS = {h.value: h for h in ChargeHead}

#: Heads the standard proportionate-deduction carve-out exempts.
EXEMPTIBLE = ("pharmacy", "consumables", "implant")

#: Does the hospital charge more for associated services in a higher room
#: category? "unknown" (the default) keeps the proportionate deduction and
#: states the amount at stake; "no" drops it (review finding D3).
DIFFERENTIAL_BILLING = {"yes": True, "no": False, "unknown": None}


class BadRequest(ValueError):
    """Input the caller can fix, reported as 400 with the field named."""


def _dec(value, field: str, *, minimum: Decimal | None = Decimal(0)) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: {value!r} is not a number") from exc
    if d != d or d.is_infinite():
        raise BadRequest(f"{field}: {value!r} is not a finite number")
    if minimum is not None and d < minimum:
        raise BadRequest(f"{field}: must be at least {minimum}, got {d}")
    return d


def _day(value, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: expected YYYY-MM-DD, got {value!r}") from exc


def build_policy(p: dict) -> PolicySpec:
    si = _dec(p.get("sum_insured"), "sum_insured", minimum=Decimal(1))
    cap_pct = _dec(p.get("room_cap_pct", 1), "room_cap_pct")
    copay_pct = _dec(p.get("copay_pct", 0), "copay_pct")
    deductible = _dec(p.get("deductible", 0), "deductible")
    if copay_pct > 100:
        raise BadRequest("copay_pct: a co-pay above 100% is not a policy")

    excluded = [h for h in EXEMPTIBLE if p.get(f"exclude_{h}", True)]

    return PolicySpec(
        insurer=p.get("insurer") or "Demo General Insurance",
        product_name=p.get("product_name") or "Demo Health Optima",
        uin="DEMOHLIP24001V012425",
        doc_id=DOC,
        source_kind="cis",
        sum_insured=sourced(Money(amount=si), doc_id=DOC, page=2,
                            clause_id="CIS.3",
                            quote=f"Sum Insured: Rs. {si:,.0f}"),
        cumulative_bonus_pct=absent(),
        restoration_available=sourced(True, doc_id=DOC, page=2,
                                      clause_id="CIS.9",
                                      quote="Restoration of Sum Insured: Yes"),
        # Absent, not zero: see the module docstring.
        deductible=(sourced(Money(amount=deductible), doc_id=DOC, page=2,
                            clause_id="CIS.4",
                            quote=f"Deductible: Rs. {deductible:,.0f}")
                    if deductible > 0 else absent()),
        co_pay=(sourced(CoPay(percent=copay_pct), doc_id=DOC, page=2,
                        clause_id="CIS.6",
                        quote=f"Co-payment: {copay_pct}% on every claim")
                if copay_pct > 0 else absent()),
        room_rent=RoomRentRule(
            normal_room=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=cap_pct, per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5",
                quote=f"Room Rent: {cap_pct}% of Sum Insured per day"),
            icu=sourced(
                Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=cap_pct * 2,
                      per="day"),
                doc_id=DOC, page=3, clause_id="CIS.5",
                quote="ICU: twice the normal room limit"),
            room_category=sourced("Single Private AC Room", doc_id=DOC, page=3,
                                  clause_id="CIS.5", quote="Single Private AC Room"),
            proportionate_deduction_applies=sourced(
                bool(p.get("proportionate", True)), doc_id=DOC, page=3,
                clause_id="4.3",
                quote=("If the Insured occupies a room with rent higher than "
                       "the eligible limit, all associated medical expenses "
                       "shall be payable in the proportion of the eligible "
                       "room rent to the room rent actually charged.")),
            proportionate_deduction_excluded_heads=sourced(
                excluded, doc_id=DOC, page=3, clause_id="4.3",
                quote=("Cost of " + ", ".join(excluded) + " shall be excluded "
                       "from proportionate deduction." if excluded
                       else "No head is excluded from proportionate deduction.")),
        ),
        sub_limits=sourced([], doc_id=DOC, page=4,
                           quote="No disease-wise sub-limits"),
        pre_hospitalisation_days=sourced(30, doc_id=DOC, page=2, quote="30 days"),
        post_hospitalisation_days=sourced(60, doc_id=DOC, page=2, quote="60 days"),
        day_care_covered=sourced(True, doc_id=DOC, page=2, quote="Covered"),
        ayush_covered=absent(),
        domiciliary_covered=absent(),
        waiting_periods=sourced(
            [WaitingPeriod(kind="initial", months=1, exclusion_code="Excl03"),
             WaitingPeriod(kind="ped", months=36, exclusion_code="Excl01"),
             WaitingPeriod(kind="specific_disease", months=24,
                           applies_to=["Cataract", "Hernia", "Hysterectomy"],
                           exclusion_code="Excl02")],
            doc_id=DOC, page=5, clause_id="CIS.7",
            quote="Waiting periods as stated"),
        exclusions=sourced([], doc_id=DOC, page=6,
                           quote="Standard exclusions Excl01-Excl18"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=sourced(48, doc_id=DOC, page=7, quote="48 hours"),
            emergency_intimation_hours=sourced(24, doc_id=DOC, page=7,
                                               quote="24 hours"),
            planned_intimation_hours=sourced(48, doc_id=DOC, page=7,
                                             quote="48 hours"),
            document_submission_days=sourced(15, doc_id=DOC, page=7,
                                             quote="15 days")),
    )


def build_claim(c: dict) -> ClaimInput:
    rows = c.get("lines")
    if not isinstance(rows, list) or not rows:
        raise BadRequest("lines: at least one billed line is required")

    lines: list[ClaimLine] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise BadRequest(f"lines[{i}]: expected an object")
        amount = _dec(row.get("amount", 0), f"lines[{i}].amount")
        if amount <= 0:
            continue
        description = str(row.get("description") or "").strip()
        if not description:
            raise BadRequest(f"lines[{i}].description: must not be empty")
        head_key = str(row.get("head") or "other")
        if head_key not in HEADS:
            raise BadRequest(
                f"lines[{i}].head: {head_key!r} is not one of "
                f"{sorted(HEADS)}")
        # Non-payable status is resolved from the IRDAI table, never taken
        # from the request: a caller must not be able to declare an item
        # payable.
        hit = match_non_payable(description)
        lines.append(ClaimLine(
            line_id=f"L{i:03d}", description=description, head=HEADS[head_key],
            amount=amount, is_non_payable=bool(hit),
            non_payable_reason=(hit.reason if hit else None)))

    if not lines:
        raise BadRequest("lines: every line was zero or negative")

    admission = _day(c.get("admission_date"), "admission_date")
    discharge = _day(c.get("discharge_date"), "discharge_date")
    if discharge < admission:
        raise BadRequest("discharge_date: cannot precede admission_date")
    inception = _day(c.get("policy_inception") or "2020-04-01", "policy_inception")
    if admission < inception:
        raise BadRequest("admission_date: cannot precede policy_inception")

    stay = max((discharge - admission).days, 1)
    billing = c.get("differential_billing")
    if billing in (None, ""):
        billing = "unknown"
    if billing not in DIFFERENTIAL_BILLING:
        raise BadRequest(f"differential_billing: {billing!r} is not one of "
                         f"{sorted(DIFFERENTIAL_BILLING)}")
    return ClaimInput(
        claim_id=str(c.get("claim_id") or "DEMO-0001"),
        policy_inception=inception,
        admission_date=admission,
        discharge_date=discharge,
        diagnosis=c.get("diagnosis") or "Acute appendicitis",
        is_pre_existing=bool(c.get("is_pre_existing")),
        icu_days=(stay if c.get("is_icu") else 0),
        room_category_occupied=c.get("room_occupied") or "Deluxe Room",
        room_rate_charged=_dec(c.get("room_charged_per_day", 0),
                               "room_charged_per_day"),
        lines=lines,
        hospital_differential_billing=DIFFERENTIAL_BILLING[billing],
    )


def run(payload: dict) -> dict:
    """Adjudicate, then gate. The single entry point the API and the tests use."""
    if not isinstance(payload, dict):
        raise BadRequest("expected a JSON object")
    spec = build_policy(payload.get("policy") or {})
    claim = build_claim(payload.get("claim") or {})

    adj = adjudicate(spec, claim)
    grounds = check_admissibility(spec, claim)

    candidate = payload.get("candidate")
    checked = (_dec(candidate, "candidate", minimum=None)
               if candidate not in (None, "") else adj.payable_amount)

    # No `lines=`: the gate's line-item reconciliation needs the *generator's*
    # own per-head working, and the engine does not publish one. An earlier
    # version invented an allocation here and made the gate flag the engine's
    # own answer. Feeding a verifier invented working is the error the gate
    # exists to catch.
    g = gate(spec, claim, checked)
    g_engine = gate(spec, claim, adj.payable_amount)

    eligible_room = (Decimal(str(payload["policy"]["sum_insured"]))
                     * Decimal(str(payload["policy"].get("room_cap_pct", 1))) / 100)

    return {
        "claim_id": adj.claim_id,
        "outcome": adj.outcome.value,
        "gross": float(adj.gross_amount),
        "admissible": float(adj.admissible_amount),
        "payable": float(adj.payable_amount),
        "total_deducted": float(adj.total_deducted),
        "steps": [{"label": s.label, "amount": float(s.amount),
                   "running_total": float(s.running_total),
                   "clause_id": s.clause_id, "rule": s.rule_id,
                   "because": s.explanation} for s in adj.steps],
        "repudiation_grounds": list(adj.repudiation_grounds),
        "warnings": list(adj.warnings),
        "lines": [{"description": ln.description, "head": ln.head.value,
                   "amount": float(ln.amount), "non_payable": ln.is_non_payable,
                   "reason": ln.non_payable_reason} for ln in claim.lines],
        "explain": adj.explain(),
        "eligible_room_per_day": float(eligible_room),
        "room_charged_per_day": float(claim.room_rate_charged or 0),
        "length_of_stay_days": claim.length_of_stay_days,
        "gate": {
            "checked": float(checked),
            "is_engine_answer": candidate in (None, ""),
            "flagged": g.flagged,
            "violations": list(g.violations),
            "p_lo": float(g.p_lo) if g.p_lo is not None else None,
            "p_hi": float(g.p_hi) if g.p_hi is not None else None,
            "relative_width": g.relative_width,
            "engine_answer_flagged": g_engine.flagged,
            "repudiated": bool(grounds),
            "grounds": list(grounds),
        },
    }
