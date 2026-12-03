"""Deterministic claims engine.

The control experiment for A1. Given a PolicySpec and a ClaimInput this
computes the settled amount by executing the policy's rules in a fixed order,
and records every step.

The order below is not interchangeable. Applying co-pay before the
sum-insured cap, or the deductible after co-pay, changes the answer by
thousands of rupees, so the order is stated once, here, and tested.

    1.  admissibility gates      waiting periods and exclusions; may repudiate
                                 (exclusions: see ``engine.exclusions``)
    2.  non-payable items        IRDAI 145-item list, and lines the policy's
                                 own exclusions remove (Excl14); ambulance
                                 (List I item 67) beyond the policy's own
                                 ambulance benefit (see ``engine.ambulance``)
    3.  room rent cap            excess room charge itself
    4.  proportionate deduction  scale associated heads by eligible/charged
    5.  sub-limits               per-procedure caps
                                 (waiting-period lists and sub-limit names are
                                 matched by cited disease group: see
                                 ``engine.disease_synonyms``)
    6.  deductible               flat amount borne by the insured
    7.  co-pay                   percentage of what remains
    8.  sum insured cap          net of prior utilisation in the policy year

Steps 6 to 8 are the **wording order** (``WORDING``, the default for every
policy since 28 Nov 2026, owner decision in ``OWNER_ANSWERS_28NOV.md``
section 5, item 1): the deductible and the co-payment come off the admissible
amount and the result is then capped at the balance sum insured, as the Care
and Niva Bupa wordings that state an assessment order say (30 of 30 readable
clauses put the deductible first, 28 the co-payment too;
``results/review_rd.json``). The engine's original order, the cap first and
then the deductible and the co-pay (``CAP_FIRST``), is kept only so that the
version-1 and version-2 benchmark keys and every result computed before
28 Nov 2026 can be reproduced: ``adjudicate(..., order="cap_first")`` or
``with stage_order("cap_first"):``. Whichever order runs, the result states
the other order's figure when they differ.

The order is a modelling choice: no IRDAI document held on disk prescribes
one (searched 28 Nov 2026; ``reports/review/RD.md``). Two further rules
follow the policy wordings:

* **Top-up and super top-up** products (``PolicySpec.cover_type``) always use
  the wording order, also under ``CAP_FIRST``, and a super top-up's
  deductible is on the aggregate of the policy year
  (``ClaimInput.deductible_already_met``).
* **Differential billing** (``ClaimInput.hospital_differential_billing``):
  step 4 is skipped when the hospital does not charge by room category, and
  heads it bills at one rate are never scaled.

Every quantisation is to two decimal places, ROUND_HALF_UP, because that is
what insurers do and matching them exactly is the metric.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import ROUND_HALF_UP, Decimal

from ..schemas.claim import (
    Adjudication,
    ChargeHead,
    ClaimInput,
    DeductionStep,
    Outcome,
)
from ..schemas.policy_spec import LimitBasis, PolicySpec
from ..schemas.provenance import Evidence, Sourced
from .ambulance import ruling as ambulance_ruling
from .disease_synonyms import condition_match
from .exclusions import clause_of, find_exclusions, line_exclusion_code

TWO_DP = Decimal("0.01")

#: Deductible and co-payment on the admissible amount, then the sum-insured cap
#: (the default since 28 Nov 2026; see the module docstring).
WORDING = "wording"
#: Sum-insured cap, then deductible, then co-payment: the engine's order before
#: 28 Nov 2026, kept to reproduce the version-1 and version-2 keys.
CAP_FIRST = "cap_first"
STAGE_ORDERS = (WORDING, CAP_FIRST)

_ORDER: ContextVar[str] = ContextVar("bima_stage_order", default=WORDING)


def _check_order(order: str) -> str:
    if order not in STAGE_ORDERS:
        raise ValueError(f"unknown stage order {order!r}; one of {STAGE_ORDERS}")
    return order


@contextmanager
def stage_order(order: str) -> Iterator[None]:
    """Choose, for this context only, the order of the last three stages.

    ``stage_order("cap_first")`` is the engine of before 28 Nov 2026; it exists
    only so that superseded keys and results can be reproduced and re-scored
    side by side. The gate (``bima.eval.gate``) and the settlement prompt
    (``bima.models.deduction_a1.system_for``) read the same setting.
    """
    token = _ORDER.set(_check_order(order))
    try:
        yield
    finally:
        _ORDER.reset(token)


def current_stage_order() -> str:
    """The stage order in force in the current context."""
    return _ORDER.get()

#: Non-payable items are disallowed on the regulator's authority rather than
#: on any clause of the policy, so the audit trail cites the circular.
#:
#: Which circular (owner decision L8(d), checked 27 Nov 2026 against the
#: owner's downloads of 15 Nov 2026, ``data/manual/irdai/regulations/``):
#: the list is Annexure I (Lists I to IV, pp. 26-30 of 155) of Section 1 of
#: the Master Circular on Standardization of Health Insurance Products,
#: IRDAI/HLT/REG/CIR/193/07/2020 (22 July 2020). The 2024 Master Circular on
#: Health Insurance Business, IRDAI/HLT/CIR/PRO/84/5/2024 (29 May 2024), lists
#: that circular as superseded (Annexure-6, item 1, p. 43 of the annexure
#: volume) and carries no list of its own: its six annexures are the CIS
#: format, the product-filing forms, the withdrawal form and the list of
#: superseded circulars. No later document on disk carries the list, so the
#: 2020 citation stays, marked as such. Details: ``NON_PAYABLE_SOURCE`` and
#: ``docs/REGULATORY_FINDINGS.md``.
NON_PAYABLE_AUTHORITY = ("IRDAI/HLT/REG/CIR/193/07/2020 Annexure I "
                         "(2020; superseded 2024, no list in the 2024 circular)")

NON_PAYABLE_SOURCE = {
    "document": "Master Circular on Standardization of Health Insurance Products",
    "reference": "IRDAI/HLT/REG/CIR/193/07/2020",
    "dated": "2020-07-22",
    "where": "Section 1, Annexure I, Lists I-IV, pages 26-30 of 155",
    "status": ("Listed as superseded in Annexure-6 (item 1) of the Master Circular "
               "on Health Insurance Business, IRDAI/HLT/CIR/PRO/84/5/2024 "
               "(29 May 2024), which carries no list of non-payable items"),
    "retrieved": "2026-11-15",
    "url": ("https://irdai.gov.in/documents/37343/366029/Master+Circular+on+"
            "Standardization+of+Health+Insurance+Products.pdf/"
            "40548736-71a8-1b76-e28d-0df899407e1e"),
}


#: IRDAI's June 2020 norms on proportionate deductions, "Modified Guidelines
#: on Product filing in Health Insurance Business-Norms on Proportionate
#: Deductions", IRDAI/HLT/REG/CIR/151/06/2020, 11 June 2020 (2 pages; held
#: since 28 Nov 2026 as data/manual/irdai/regulations/Norms_on_Proportionate_
#: Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf, SHA-256 8b786b22...e938ec).
#: Quoted verbatim; clauses 4 to 7 are on page 1, clause 8 on page 2
#: (``tests/test_proportionate_norms_151.py`` checks each quote against the
#: PDF). Clause 8 applies them to products filed from 1 October 2020 and to
#: renewals from 1 April 2021. The 2024 Master Circular on Health Insurance
#: Business lists the circular as superseded (Annexure-6, item 19) and its
#: texts held do not restate it, so the engine applies the policy record and
#: states what these clauses would change (``docs/REGULATORY_FINDINGS.md`` 5).
IRDAI_151 = "IRDAI/HLT/REG/CIR/151/06/2020"
IRDAI_151_CLAUSE_4 = (
    "The following expenses are not allowed to be part of the definition of "
    "'associate medical expenses'. a. Cost of pharmacy and consumables; b. Cost "
    "of implants and medical devices c. Cost of diagnostics")
IRDAI_151_CLAUSE_6 = (
    "Insurers shall ensure that proportionate deductions are not applied in "
    "respect of the hospitals which do not follow differential billing or for "
    "those expenses in respect of which differential billing is not adopted "
    "based on the room category. This shall be clearly specified in the policy "
    "terms and conditions.")
IRDAI_151_CLAUSE_7 = (
    "Insurers are not permitted to apply proportionate deduction for 'ICU "
    "charges' as different categories of ICU are not there.")
IRDAI_151_STATUS = (
    "The norm covers products filed from 1 October 2020 and renewals from "
    "1 April 2021 (clause 8, p. 2); the 2024 Master Circular on Health "
    "Insurance Business lists the circular as superseded.")

#: The differential-billing carve-out (review D3): IRDAI's clause 6, which 19
#: of the 130 parsed documents (17 of the 110 standalone hospitalisation
#: products) carry in their own wording (``results/review_rd.json``).
DIFFERENTIAL_BILLING_NORM = (
    f"IRDAI's June 2020 norm says: \"{IRDAI_151_CLAUSE_6}\" ({IRDAI_151}, "
    f"clause 6, p. 1). Wordings that carry it include the Oriental ART & "
    f"Surrogacy Policy (clause 5.13, p. 16). {IRDAI_151_STATUS} Check your "
    f"policy's proportionate deduction clause.")


def _with_room_rule(spec: PolicySpec, field_name: str, value, clause: str,
                    quote: str) -> PolicySpec:
    """The same policy with one room-rent field set from an IRDAI clause, for
    the alternative figure a warning states. Never the engine's answer."""
    room = spec.room_rent.model_copy(update={field_name: Sourced(
        value=value, confidence=1.0, extractor="alternative reading (warning only)",
        evidence=[Evidence(doc_id=f"irdai:{IRDAI_151}", page=1, clause_id=clause,
                           quote=quote)])})
    return spec.model_copy(update={"room_rent": room})


def _both_readings(spec: PolicySpec, claim: ClaimInput, field_name: str, as_applied,
                   alternative, clause: str, quote: str) -> tuple[Decimal, Decimal]:
    """(payable as applied, payable under the IRDAI clause's reading).

    The first figure states the engine's own choice explicitly, which gives
    the same arithmetic without the warning, so neither call recurses."""
    return tuple(adjudicate(_with_room_rule(spec, field_name, v, clause, quote),
                            claim).payable_amount for v in (as_applied, alternative))


def _icu_rule(spec: PolicySpec) -> bool | None:
    """The wording's answer to clause 7, or None when the record is silent."""
    field = getattr(spec.room_rent, "proportionate_deduction_on_icu_stay", None)
    return None if field is None or field.is_missing else bool(field.value)


def _co_pay_applies(spec: PolicySpec, claim: ClaimInput) -> bool:
    """Whether the policy's co-pay rule fires for this claim (age, zone)."""
    cop = spec.co_pay
    if cop is None or cop.is_missing or cop.value.percent <= 0:
        return False
    rule = cop.value
    if rule.applies_when.startswith("age_above") and rule.age_threshold is not None:
        return claim.insured_age is not None and claim.insured_age > rule.age_threshold
    if rule.applies_when == "zone_mismatch":
        zone_field = spec.zone
        policy_zone = (zone_field.value
                       if zone_field is not None and not zone_field.is_missing else None)
        return bool(policy_zone and claim.zone and policy_zone != claim.zone)
    return True


def _cover_type(spec: PolicySpec) -> str | None:
    field = getattr(spec, "cover_type", None)
    return None if field is None or field.is_missing else field.value


def r2(value: Decimal) -> Decimal:
    """Round to paise, half-up. Insurers do not use banker's rounding."""
    return Decimal(value).quantize(TWO_DP, rounding=ROUND_HALF_UP)


class _Trail:
    """Accumulates deduction steps and the running total."""

    def __init__(self, opening: Decimal) -> None:
        self.total = r2(opening)
        self.steps: list[DeductionStep] = []

    def deduct(
        self,
        rule_id: str,
        label: str,
        amount: Decimal,
        explanation: str,
        clause_id: str | None = None,
        page: int | None = None,
    ) -> None:
        """Record a deduction. Zero-rupee steps are dropped to keep the trail readable."""
        amount = r2(amount)
        if amount == 0:
            return
        self.total = r2(self.total - amount)
        self.steps.append(
            DeductionStep(
                order=len(self.steps) + 1,
                rule_id=rule_id,
                label=label,
                amount=amount,
                running_total=self.total,
                clause_id=clause_id,
                page=page,
                explanation=explanation,
            )
        )


def _first_evidence(sourced) -> tuple[str | None, int | None]:
    """Pull (clause_id, page) off a Sourced field for the audit trail."""
    if sourced is None or not getattr(sourced, "evidence", None):
        return None, None
    ev = sourced.evidence[0]
    return ev.clause_id, ev.page


def check_admissibility(spec: PolicySpec, claim: ClaimInput) -> list[str]:
    """Return repudiation grounds. Empty means the claim passes the gates.

    Accidents are exempt from the 30-day initial waiting period (Excl03) and
    from specified-disease waiting periods (Excl02); that carve-out is why
    ``is_accident`` is a required part of the claim input.

    Waiting periods first, then the exclusions the policy lists. Excl01 to
    Excl03 are decided by ``waiting_periods`` alone; ``find_exclusions`` skips
    them however the spec flags them.
    """
    grounds: list[str] = []
    months = claim.months_since_inception

    for wp in spec.waiting_periods.value:
        if wp.kind == "initial" and months < wp.months and not claim.is_accident:
            grounds.append(
                f"Excl03: admission {months} month(s) after inception, "
                f"within the {wp.months}-month initial waiting period"
            )
        elif wp.kind == "ped" and claim.is_pre_existing and months < wp.months:
            grounds.append(
                f"Excl01: pre-existing condition, {months} of {wp.months} "
                f"months of the PED waiting period elapsed"
            )
        elif wp.kind == "specific_disease" and months < wp.months and not claim.is_accident:
            hit = next((m for cond in wp.applies_to
                        if (m := condition_match(cond, claim.diagnosis, "waiting_period"))), None)
            if hit is not None:
                grounds.append(
                    f"Excl02: '{claim.diagnosis}' is within the "
                    f"{wp.months}-month specified-disease waiting period"
                    + ("" if hit.literal else
                       f" (listed '{hit.word}': {hit.citation})")
                )
        elif wp.kind == "maternity" and months < wp.months:
            diag = (claim.diagnosis or "").lower()
            if any(k in diag for k in ("maternity", "delivery", "caesarean", "childbirth")):
                grounds.append(
                    f"Excl18: maternity within the {wp.months}-month waiting period"
                )
    hits, _ = find_exclusions(spec, claim)
    grounds.extend(hit.ground for hit in hits)
    return grounds


def _sum_insured(spec: PolicySpec) -> Decimal | None:
    """The sum insured, or None when no schedule supplied one.

    None rather than zero, deliberately. Zero is a real cap that deducts
    everything; an unknown sum insured must leave percent-of-SI caps
    unresolved instead.
    """
    if spec.sum_insured is None or spec.sum_insured.is_missing:
        return None
    return spec.sum_insured.value.amount


def _eligible_room_rate(spec: PolicySpec, claim: ClaimInput) -> Decimal | None:
    """Per-day room entitlement in rupees, or None when uncapped."""
    limit_field = spec.room_rent.icu if claim.icu_days > 0 else spec.room_rent.normal_room
    if limit_field is None or limit_field.is_missing:
        return None
    return limit_field.value.resolve(_sum_insured(spec))


def adjudicate(spec: PolicySpec, claim: ClaimInput, *,
               order: str | None = None) -> Adjudication:
    """Compute the payable amount, with a full deduction trail.

    ``order`` is ``"wording"`` or ``"cap_first"``; ``None`` takes the current
    context's (``stage_order``), which is ``"wording"`` unless set.
    """
    order = _check_order(order) if order is not None else current_stage_order()
    gross = r2(claim.gross_amount)
    # Exclusions raised but not applied (not in the policy, or time-bound with
    # no duration) are said out loud on every path, including repudiation.
    warnings: list[str] = list(find_exclusions(spec, claim)[1])

    # ---- 1. admissibility gates -----------------------------------------
    grounds = check_admissibility(spec, claim)
    if grounds:
        return Adjudication(
            claim_id=claim.claim_id,
            outcome=Outcome.REPUDIATED,
            gross_amount=gross,
            admissible_amount=Decimal(0),
            payable_amount=Decimal(0),
            steps=[],
            repudiation_grounds=grounds,
            warnings=warnings,
        )

    trail = _Trail(gross)

    # ---- 2. non-payable items -------------------------------------------
    # Lines removed by one of the policy's own exclusions (Excl14, dietary
    # supplements) get their own step and cite the policy's clause. Everything
    # else non-payable cites the IRDAI circular, as before.
    by_code: dict[str, list] = {}
    for ln in claim.lines:
        code = line_exclusion_code(ln.non_payable_reason) if ln.is_non_payable else None
        if code is None:
            continue
        if clause_of(spec, code) is None:
            warnings.append(
                f"'{ln.description}' is marked non-payable under {code}, which "
                f"the parsed policy does not list; it was deducted as marked. "
                f"Check the wording.")
            continue
        by_code.setdefault(code, []).append(ln)
    for code in sorted(by_code):
        e_clause, e_page = clause_of(spec, code)
        cut = by_code[code]
        trail.deduct(
            f"policy_exclusion:{code}", f"Excluded items ({code})",
            sum((ln.amount for ln in cut), Decimal(0)),
            f"Lines removed under the policy's exclusion {code} ("
            + "; ".join(f"{ln.description}: {ln.amount:,.2f}" for ln in cut[:8])
            + (f"; and {len(cut) - 8} more" if len(cut) > 8 else "") + ")",
            e_clause, e_page,
        )
    cited = {id(ln) for cut in by_code.values() for ln in cut}

    non_payable = sum((ln.amount for ln in claim.lines
                       if ln.is_non_payable and id(ln) not in cited), Decimal(0))
    if non_payable:
        excluded = [ln for ln in claim.lines
                    if ln.is_non_payable and id(ln) not in cited]
        reasons = {ln.non_payable_reason for ln in excluded if ln.non_payable_reason}
        # The authority for these is the IRDAI circular, not a policy clause,
        # so cite the circular. A step with no citation at all would be the
        # one unexplained number in an otherwise fully traceable trail.
        trail.deduct(
            "non_payable_items", "Non-payable items", non_payable,
            "Items disallowed under the IRDAI non-payable list or the policy wording ("
            + "; ".join(f"{ln.description}: {ln.amount:,.2f}" for ln in excluded[:8])
            + (f"; and {len(excluded) - 8} more" if len(excluded) > 8 else "")
            + "). Grounds: "
            + (", ".join(sorted(r for r in reasons if r)) or "unspecified"),
            clause_id=NON_PAYABLE_AUTHORITY,
        )

    # Road ambulance: List I item 67, paid only as the policy's own capped
    # benefit. The allowed part stays on the bill and goes through every later
    # step like any other payable line.
    amb = ambulance_ruling(spec, claim)
    warnings.extend(amb.warnings)
    if amb.cut_by_line:
        trail.deduct(amb.rule_id, amb.label, amb.cut, amb.explanation,
                     amb.clause_id, amb.page)

    payable_lines = [ln for ln in claim.lines if not ln.is_non_payable]
    #: What each payable line contributes after step 2. Only ambulance lines
    #: can differ from their billed amount.
    allowed_amount = {id(claim.lines[i]): amt for i, amt in amb.allowed.items()}

    # ---- 3. room rent cap -------------------------------------------------
    eligible_rate = _eligible_room_rate(spec, claim)
    _room_limit = spec.room_rent.icu if claim.icu_days > 0 else spec.room_rent.normal_room
    if (eligible_rate is None and _sum_insured(spec) is None
            and _room_limit is not None and not _room_limit.is_missing
            and _room_limit.value.basis is LimitBasis.PCT_SUM_INSURED):
        warnings.append(
            "room rent is capped at a percent of the sum insured, but no sum "
            "insured was available; the room cap and any proportionate "
            "deduction were skipped. The payable figure is therefore an upper "
            "bound, not the amount an insurer would pay."
        )
    charged_rate = claim.room_rate_charged
    room_ratio: Decimal | None = None
    clause, page = _first_evidence(
        spec.room_rent.icu if claim.icu_days > 0 else spec.room_rent.normal_room
    )

    if eligible_rate is not None and charged_rate and charged_rate > eligible_rate:
        days = claim.room_days_charged
        room_excess = (charged_rate - eligible_rate) * days
        trail.deduct(
            "room_rent_cap", "Room rent excess", room_excess,
            f"Room charged at {charged_rate:,.2f}/day against an entitlement of "
            f"{eligible_rate:,.2f}/day for {days} day(s)",
            clause, page,
        )
        room_ratio = (eligible_rate / charged_rate).quantize(Decimal("0.000001"))

    # ---- 4. proportionate deduction --------------------------------------
    prop = spec.room_rent.proportionate_deduction_applies
    prop_applies = prop is not None and not prop.is_missing and bool(prop.value)

    if room_ratio is not None and prop_applies:
        exempt_field = spec.room_rent.proportionate_deduction_excluded_heads
        default_heads = exempt_field is None or exempt_field.is_missing
        if default_heads:
            exempt = ChargeHead.default_proportionate_exempt()
        else:
            exempt = set()
            for name in exempt_field.value or []:
                try:
                    exempt.add(ChargeHead(name))
                except ValueError:
                    warnings.append(f"unrecognised exempt charge head in policy: {name!r}")

        # Room and ICU are already capped at step 3, so scaling them again
        # would double-count. Heads the hospital bills at one rate in every
        # room category are not scaled either (``DIFFERENTIAL_BILLING_NORM``).
        flat = set(claim.heads_not_differentially_billed)
        scalable = [
            ln for ln in payable_lines
            if ln.head not in exempt and ln.head not in (ChargeHead.ROOM, ChargeHead.ICU)
            and ln.head not in flat
            and allowed_amount.get(id(ln), ln.amount) > 0
        ]
        base = sum((allowed_amount.get(id(ln), ln.amount) for ln in scalable), Decimal(0))
        prop_cut = r2(base * (Decimal(1) - room_ratio))
        p_clause, p_page = _first_evidence(prop)
        # IRDAI 151/06/2020 clause 7: the ICU charge itself is never scaled
        # (excluded above). Whether an ICU stay above its cap scales the
        # associated heads follows the wording; a silent record keeps the
        # deduction (as every stored key does) and states the other figure.
        icu_rule = _icu_rule(spec) if claim.icu_days > 0 else None
        skipped = (icu_rule is False
                   or claim.hospital_differential_billing is False)
        if default_heads:
            note = ""
            if not skipped and any(ln.head is ChargeHead.INVESTIGATION for ln in scalable):
                cur, alt = _both_readings(
                    spec, claim, "proportionate_deduction_excluded_heads",
                    sorted(h.value for h in exempt),
                    sorted(h.value for h in exempt | {ChargeHead.INVESTIGATION}),
                    "clause 4", IRDAI_151_CLAUSE_4)
                note = (f" With diagnostics spared as well, this claim would pay "
                        f"Rs {alt:,.2f} instead of Rs {cur:,.2f}." if alt != cur else
                        " Sparing diagnostics as well would not change what this "
                        "claim pays, because a later stage absorbs the difference.")
            warnings.append(
                f"The policy record does not say which heads are exempt from "
                f"proportionate deduction, so the engine spared pharmacy, "
                f"consumables, implants and ambulance. IRDAI's June 2020 norm "
                f"says: \"{IRDAI_151_CLAUSE_4}\" ({IRDAI_151}, clause 4, p. 1)."
                f"{note} {IRDAI_151_STATUS} What binds the claim is the "
                f"policy's own definition of associated medical expenses; check "
                f"it, as this is often the disputed point in ombudsman awards.")
        if icu_rule is False:
            if prop_cut > 0:
                _, i_page = _first_evidence(
                    spec.room_rent.proportionate_deduction_on_icu_stay)
                where = f" (p. {i_page})" if i_page else ""
                warnings.append(
                    f"The policy says proportionate deduction does not apply to "
                    f"ICU charges{where}, as IRDAI's norm requires (\""
                    f"{IRDAI_151_CLAUSE_7}\", {IRDAI_151}, clause 7, p. 1), so "
                    f"none was applied to this ICU stay (it would have been "
                    f"Rs {prop_cut:,.2f}); the ICU excess is still deducted.")
        elif claim.hospital_differential_billing is False:
            if prop_cut > 0:
                warnings.append(
                    f"The hospital does not follow differential billing by room "
                    f"category, so no proportionate deduction was applied (it "
                    f"would have been Rs {prop_cut:,.2f}); the room-rent excess "
                    f"is still deducted. {DIFFERENTIAL_BILLING_NORM}")
        else:
            trail.deduct(
                "room_rent_proportionate", "Proportionate deduction", prop_cut,
                f"Associated charges scaled by {room_ratio:.4f} "
                f"(entitled rate / charged rate) across "
                f"{', '.join(sorted({ln.head.value for ln in scalable})) or 'no heads'}; "
                f"exempt: {', '.join(sorted(h.value for h in exempt)) or 'none'}"
                + (f"; billed at one rate in every room, not scaled: "
                   f"{', '.join(sorted(h.value for h in flat))}" if flat else ""),
                p_clause, p_page,
            )
            if claim.hospital_differential_billing is None and prop_cut > 0:
                warnings.append(
                    f"Whether the hospital follows differential billing by room "
                    f"category was not given. If it charges the same for these "
                    f"services in every room category, the Rs {prop_cut:,.2f} "
                    f"proportionate deduction should not apply and the policy "
                    f"would pay up to that much more. {DIFFERENTIAL_BILLING_NORM}")
            if claim.icu_days > 0 and icu_rule is None and prop_cut > 0:
                cur, alt = _both_readings(
                    spec, claim, "proportionate_deduction_on_icu_stay", True, False,
                    "clause 7", IRDAI_151_CLAUSE_7)
                effect = (f"without it this claim would pay Rs {alt:,.2f} instead "
                          f"of Rs {cur:,.2f}" if alt != cur else
                          "without it this claim would pay the same, because a "
                          "later stage absorbs the difference")
                warnings.append(
                    f"This is an ICU stay. IRDAI's June 2020 norm says: \""
                    f"{IRDAI_151_CLAUSE_7}\" ({IRDAI_151}, clause 7, p. 1). The "
                    f"policy record does not say whether its proportionate "
                    f"deduction applies to an ICU stay, so the engine applied it "
                    f"(Rs {prop_cut:,.2f}); {effect}. {IRDAI_151_STATUS} Check "
                    f"your policy's room-rent clause for ICU.")

    # ---- 5. sub-limits ----------------------------------------------------
    si_value = _sum_insured(spec)
    for sub in spec.sub_limits.value:
        hit = condition_match(sub.name, claim.diagnosis, "sub_limit")
        if hit is None:
            continue
        cap = sub.limit.resolve(si_value, trail.total)
        if cap is None and si_value is None and sub.limit.basis is LimitBasis.PCT_SUM_INSURED:
            warnings.append(
                f"the {sub.name} sub-limit is a percent of the sum insured, "
                f"which was not available; the sub-limit was not applied"
            )
        if cap is not None and trail.total > cap:
            trail.deduct(
                f"sub_limit:{sub.name}", f"Sub-limit ({sub.name})", trail.total - cap,
                f"Capped at {cap:,.2f} under the {sub.name} sub-limit"
                + ("" if hit.literal else f" (diagnosis in its disease group: {hit.citation})"),
            )

    admissible = trail.total

    # ---- 6-8. deductible, co-pay, sum insured cap -------------------------
    # The wording order (default): deductible, then co-pay, then the cap, as
    # the wordings that state an assessment order say ("Our liability to make
    # payment shall commence only once the aggregate amount of all eligible
    # claims ... exceeds the Deductible", Niva Bupa Health Recharge, p. 21;
    # Care Ultimate Care, p. 73). ``CAP_FIRST`` (cap, then deductible, then
    # co-pay) reproduces the engine before 28 Nov 2026 for an ordinary policy;
    # a typed top-up keeps the wording order in either mode.
    cover_type = _cover_type(spec)
    topup = cover_type in ("top_up", "super_top_up")
    wording_first = topup or order == WORDING

    available: Decimal | None = None
    bonus_pct = Decimal(0)
    if si_value is not None and si_value > 0:
        bonus_field = spec.cumulative_bonus_pct
        bonus_pct = (
            bonus_field.value
            if bonus_field is not None and not bonus_field.is_missing
            else Decimal(0)
        )
        available = si_value * (Decimal(1) + bonus_pct / Decimal(100)) - claim.sum_insured_already_used
        available = max(r2(available), Decimal(0))

    ded = spec.deductible
    ded_amount = (ded.value.amount
                  if ded is not None and not ded.is_missing and ded.value.amount > 0
                  else Decimal(0))
    ded_left = ded_amount
    if cover_type == "super_top_up":
        ded_left = max(ded_amount - claim.deductible_already_met, Decimal(0))
    copay_on = _co_pay_applies(spec, claim)
    cop = spec.co_pay

    def sum_insured_cap() -> bool:
        if available is None:
            warnings.append("sum insured not extracted; no sum-insured cap applied")
            return False
        if trail.total > available:
            si_clause, si_page = _first_evidence(spec.sum_insured)
            trail.deduct(
                "sum_insured_cap", "Sum insured cap", trail.total - available,
                f"Balance sum insured {available:,.2f} "
                f"(base {si_value:,.2f}, bonus {bonus_pct}%, "
                f"already utilised {claim.sum_insured_already_used:,.2f})",
                si_clause, si_page,
            )
            return True
        return False

    def deductible() -> None:
        if ded_left <= 0:
            return
        cut = min(ded_left, trail.total)
        d_clause, d_page = _first_evidence(ded)
        if cover_type == "super_top_up":
            how = (f"Aggregate deductible of {ded_amount:,.2f} for the policy year, "
                   f"{claim.deductible_already_met:,.2f} already met by earlier "
                   f"claims; the rest is borne by the insured before the sum insured")
        elif cover_type == "top_up":
            how = (f"Deductible of {ded_amount:,.2f} per claim, borne by the insured "
                   f"before the sum insured")
        else:
            how = f"Policy deductible of {ded_amount:,.2f} borne by the insured"
        trail.deduct("deductible", "Deductible", cut, how, d_clause, d_page)

    def co_pay() -> None:
        if not copay_on:
            return
        rule = cop.value
        cut = trail.total * rule.percent / Decimal(100)
        c_clause, c_page = _first_evidence(cop)
        trail.deduct(
            "co_pay", f"Co-pay ({rule.percent}%)", cut,
            f"{rule.percent}% co-payment applied on the balance "
            f"({rule.applies_when})",
            c_clause, c_page,
        )

    def label(ded_on: bool, cop_on: bool) -> str:
        return ("deductible and co-payment" if ded_on and cop_on
                else "deductible" if ded_on else "co-payment")

    if wording_first:
        deductible()
        co_pay()
        sum_insured_cap()
        if (not topup and (ded_amount > 0 or copay_on) and available is not None
                and r2(admissible) > available):
            # The engine's order before 28 Nov 2026 caps first; it can differ
            # only when the admissible amount exceeds the balance sum insured.
            alt = min(r2(admissible), available)
            alt = max(alt - ded_amount, Decimal(0))
            if copay_on:
                alt = r2(alt - r2(alt * cop.value.percent / Decimal(100)))
            if alt != max(trail.total, Decimal(0)):
                warnings.append(
                    f"The {label(ded_amount > 0, copay_on)} "
                    f"{'were' if ded_amount > 0 and copay_on else 'was'} applied "
                    f"before the sum-insured cap, the order that policy wordings "
                    f"stating an assessment order use. If your policy caps the "
                    f"claim at the sum insured first, this claim would pay "
                    f"Rs {alt:,.2f}. Check your policy's claim-assessment clause.")
    else:
        capped = sum_insured_cap()
        deductible()
        co_pay()
        if capped and (ded_amount > 0 or copay_on):
            # Wordings that state an assessment order apply the deductible
            # and co-pay first and deduct the result from the sum insured.
            alt = max(r2(admissible) - ded_amount, Decimal(0))
            if copay_on:
                alt = r2(alt - r2(alt * cop.value.percent / Decimal(100)))
            alt = min(alt, available)
            if alt != max(trail.total, Decimal(0)):
                warnings.append(
                    f"The sum-insured cap was applied before the "
                    f"{label(ded_amount > 0, copay_on)}"
                    f", the engine's fixed order for an ordinary policy. Policy "
                    f"wordings that state an assessment order, and top-up "
                    f"products, apply them first and deduct the result from the "
                    f"sum insured; in that order this claim would pay "
                    f"Rs {alt:,.2f}. Check your policy's claim-assessment clause.")

    payable = max(trail.total, Decimal(0))
    if payable == gross:
        outcome = Outcome.PAYABLE
    elif payable > 0:
        outcome = Outcome.PARTIALLY_PAYABLE
    else:
        outcome = Outcome.REPUDIATED

    return Adjudication(
        claim_id=claim.claim_id,
        outcome=outcome,
        gross_amount=gross,
        admissible_amount=r2(admissible),
        payable_amount=r2(payable),
        steps=trail.steps,
        warnings=warnings,
    )
