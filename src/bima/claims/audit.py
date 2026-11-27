"""A4: what the policy should pay on a bill, and which insurer deductions hold.

Two steps, both deterministic.

**1. Adjudicate.** The user's confirmed bill lines and their ``PersonalPolicy``
go through the engine. The result is shown per line where a deduction belongs
to a line (a non-payable item, the room excess, the proportionate cut on each
associated charge) and as claim-level steps where it does not (sub-limit, sum
insured, deductible, co-pay). A co-pay is not "on" any one line, so it is not
spread across lines to make the table look complete.

**2. Compare.** Each deduction the insurer made is put beside the engine's
deduction of the same kind and comes out as exactly one of:

``consistent``     the policy supports at least this much, with the clause;
``not_supported``  the policy supports less, or nothing: the difference and why;
``unclear``        the engine cannot judge it, and which document would settle it.

"Unclear" is used on purpose and often. Deductions for "reasonable and
customary" charges, missing documents or items "not related to the ailment"
turn on a hospital tariff or a medical judgement this code does not have. A
non-payable deduction on a line the IRDAI list matcher did not flag is
"not supported" only when the line is plainly a medical charge (a surgeon's
fee, a theatre charge); on a consumable it is "unclear", because the matcher
is lexical and can miss.

**The amount you may be owed** is the engine's payable less what the insurer
paid, with the gate's interval around it. The sum of the "not supported" rows
is reported next to it and need not be equal: the rows are category by
category, and "unclear" rows sit between the two.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from ..engine.ambulance import ruling as ambulance_ruling
from ..engine.claims import NON_PAYABLE_AUTHORITY, adjudicate
from ..eval.gate import gate
from ..personal import estimate as pe
from ..personal.policy import PersonalPolicy
from ..reference.non_payable import match as match_non_payable
from ..schemas.claim import Adjudication, ChargeHead, ClaimInput, ClaimLine
from ..schemas.policy_spec import PolicySpec
from .settlement import InsurerDeduction, Settlement

HEADS = {h.value: h for h in ChargeHead}

#: Heads no reading of the IRDAI non-payable list covers: charges for the
#: treatment itself. A non-payable deduction on one of these, unmatched by the
#: list, is called "not supported" rather than "unclear".
MEDICAL_HEADS = frozenset({"doctor", "ot", "investigation", "procedure", "implant",
                           "icu", "nursing"})

#: Engine step -> comparison category.
STEP_CATEGORY = {"non_payable_items": "non_payable", "room_rent_cap": "room",
                 # road ambulance beyond the policy's own benefit (List I item 67)
                 "ambulance_list_i": "non_payable", "ambulance_benefit_cap": "non_payable",
                 "room_rent_proportionate": "proportionate",
                 "sum_insured_cap": "sum_insured", "deductible": "deductible",
                 "co_pay": "co_pay"}

NEEDS = {
    "customary": "the hospital's tariff or the agreed package rate the insurer relied on",
    "documents": "the document the insurer says is missing, and proof it was submitted",
    "not_related": "the treating doctor's note on why the item was needed",
    "other": "the insurer's reason in writing, naming the policy clause",
    "non_payable": "the item of IRDAI Annexure I the insurer relied on",
}

TWO = Decimal("0.01")
TOL = Decimal("1")


def r2(x: Decimal) -> Decimal:
    return Decimal(x).quantize(TWO, rounding=ROUND_HALF_UP)


class NeedInput(ValueError):
    """The audit cannot run without this; the caller asks for it."""


@dataclass(frozen=True)
class Bill:
    """The final bill, as the user confirmed it."""

    lines: tuple[dict, ...]
    admission_date: date
    discharge_date: date
    diagnosis: str = "Hospitalisation"
    #: Ward rate per day and the days charged at it. Taken from the room line
    #: when it states quantity and rate; otherwise the user gives them.
    room_rate_per_day: Decimal | None = None
    room_days: int | None = None
    #: ICU rate per day and ICU days. Taken from the ICU lines when they state
    #: quantity and rate; otherwise the user gives them. Never worked out by
    #: dividing an ICU total by days: an ICU total can hold more than the bed.
    icu_rate_per_day: Decimal | None = None
    icu_days: int | None = None
    member_age: int | None = None
    for_declared_condition: bool | None = None
    is_accident: bool = False
    asserted_exclusions: tuple[str, ...] = ()
    exclusion_exceptions: tuple[str, ...] = ()


def _claim_lines(bill: Bill) -> list[ClaimLine]:
    out = []
    for i, row in enumerate(bill.lines):
        try:
            amount = Decimal(str(row.get("amount")))
        except Exception as exc:                                  # noqa: BLE001
            raise NeedInput(f"lines[{i}].amount: not a number") from exc
        if amount <= 0:
            continue
        desc = str(row.get("description") or "").strip()
        if not desc:
            raise NeedInput(f"lines[{i}].description: must not be empty")
        head = HEADS.get(str(row.get("head") or "other"))
        if head is None:
            raise NeedInput(f"lines[{i}].head: not one of {sorted(HEADS)}")
        # Non-payable status comes from the IRDAI table, never from the caller.
        # joined: lines read from a scan may have lost their spaces
        # ("Oxygenmaskadult"); see bima.reference.non_payable.match.
        hit = match_non_payable(desc, joined=True)
        out.append(ClaimLine(
            description=desc, head=head, amount=amount,
            qty=Decimal(str(row["qty"])) if row.get("qty") is not None else None,
            rate=Decimal(str(row["rate"])) if row.get("rate") is not None else None,
            is_non_payable=bool(hit), non_payable_reason=hit.reason if hit else None,
            source_line_item_id=i))
    if not out:
        raise NeedInput("lines: at least one line with an amount is required")
    return out


def _room_facts(bill: Bill, lines: list[ClaimLine]) -> tuple[Decimal | None, int | None, list[str]]:
    """(ward rate per day, ward days, notes)."""
    notes: list[str] = []
    rooms = [ln for ln in lines if ln.head is ChargeHead.ROOM and not ln.is_non_payable]
    rate, days = bill.room_rate_per_day, bill.room_days
    stated = [ln for ln in rooms if ln.qty and ln.rate]
    if rate is None and stated:
        rates = {ln.rate for ln in stated}
        if len(rates) == 1:
            rate = stated[0].rate
            if days is None:
                days = int(sum((ln.qty for ln in stated), Decimal(0)))
        else:
            rate = max(rates)
            notes.append(
                f"The bill has room lines at {len(rates)} different rates "
                f"({', '.join(f'{r:,.0f}' for r in sorted(rates))}). One claim has "
                f"one room rate here, so the highest was used for every room day; "
                f"that can only over-state the room excess. Enter the rate and "
                f"days yourself to correct it.")
    if rooms and rate is None:
        notes.append(
            "The room line does not state a rate per day, so the room rent "
            "limit was not checked. Enter the rate per day to check it.")
    return rate, days, notes


@dataclass(frozen=True)
class Stay:
    """Ward and ICU facts of one bill, before the engine sees them.

    ``kind`` is ``ward`` (room lines only), ``icu`` (ICU lines only),
    ``mixed`` (both) or ``none`` (neither). Only a ward or an ICU-only stay
    is priced against a room limit: the engine has one rate and one limit per
    claim, and no primary-source rule says how a ward ratio and an ICU ratio
    combine on one stay (docs/REGULATORY_FINDINGS.md section 6).
    """

    kind: str
    ward_rate: Decimal | None
    ward_days: int | None
    icu_rate: Decimal | None
    icu_days: int | None
    icu_total: Decimal
    notes: tuple[str, ...]


def _icu_facts(bill: Bill, lines: list[ClaimLine]) -> tuple[Decimal | None, int | None, list[str]]:
    """(ICU rate per day, ICU days, notes), from the ICU lines as printed.

    Same rule as the ward: a line that states quantity and rate gives both;
    several rates give the highest (which can only over-state the excess); a
    user's figure wins. ICU days alone never give a rate.
    """
    notes: list[str] = []
    icus = [ln for ln in lines if ln.head is ChargeHead.ICU and not ln.is_non_payable]
    rate, days = bill.icu_rate_per_day, bill.icu_days
    stated = [ln for ln in icus if ln.qty and ln.rate]
    if rate is None and stated:
        rates = {ln.rate for ln in stated}
        rate = max(rates)
        if days is None:
            days = int(sum((ln.qty for ln in stated), Decimal(0)))
        if len(rates) > 1:
            notes.append(
                f"The bill has ICU lines at {len(rates)} different rates "
                f"({', '.join(f'{r:,.0f}' for r in sorted(rates))}). One claim has "
                f"one ICU rate here, so the highest was used for every ICU day; "
                f"that can only over-state the ICU excess. Enter the ICU rate "
                f"and days yourself to correct it.")
    if icus and rate is None:
        notes.append(
            "The ICU lines do not state an ICU rate per day, so the ICU limit "
            "was not checked. Enter the ICU rate per day and the ICU days to "
            "check it.")
    return rate, days, notes


def stay_facts(bill: Bill, lines: list[ClaimLine]) -> Stay:
    rooms = [ln for ln in lines if ln.head is ChargeHead.ROOM and not ln.is_non_payable]
    icus = [ln for ln in lines if ln.head is ChargeHead.ICU and not ln.is_non_payable]
    w_rate, w_days, notes = _room_facts(bill, lines)
    i_rate, i_days, i_notes = (_icu_facts(bill, lines) if icus else (None, None, []))
    kind = ("mixed" if rooms and icus else "icu" if icus else
            "ward" if rooms or w_rate is not None else "none")
    if kind == "icu" and w_rate is not None:
        # A ward rate typed in with no ward line: the ward is not on the bill.
        kind = "mixed"
    return Stay(kind, w_rate, w_days, i_rate, i_days,
                sum((ln.amount for ln in icus), Decimal(0)),
                tuple(notes + i_notes))


def _icu_notes(spec: PolicySpec, stay: Stay, claim: ClaimInput, adj: Adjudication) -> list[str]:
    """What happened to the ICU charges, in words, with the limit used."""
    if stay.kind not in ("icu", "mixed"):
        return []
    limit = spec.room_rent.icu
    eligible = None
    if limit is not None and not limit.is_missing and limit.value is not None:
        eligible = limit.value.resolve(_si(spec))
    days = f"{stay.icu_days} ICU day(s)" if stay.icu_days else "ICU days not known"
    rate = (f"Rs {_rs(stay.icu_rate)} a day" if stay.icu_rate is not None
            else "no ICU rate per day")
    if stay.kind == "mixed":
        cap = (f"your ICU limit of Rs {_rs(eligible)} a day" if eligible
               else "your policy's ICU limit (none was read from the wording)")
        return [
            f"This stay has both ward and ICU days ({days}, {rate}). The ward "
            f"days were checked against your room limit; the ICU charges "
            f"(Rs {_rs(stay.icu_total)}) were not checked against {cap}. No "
            f"IRDAI document this tool holds says how a proportionate deduction "
            f"works when one stay has a ward rate and an ICU rate, so the two "
            f"are not combined here. Check the ICU charges against your policy "
            f"yourself."]
    if stay.icu_rate is None:
        return []
    if eligible is None:
        return [
            f"ICU-only stay ({days}, {rate}). Your policy as parsed states no "
            f"ICU limit, so the ICU charges are paid as billed; the ward room "
            f"limit is not applied to ICU days."]
    cut = next((s.amount for s in adj.steps if s.rule_id == "room_rent_cap"), None)
    clause, page = (limit.evidence[0].clause_id, limit.evidence[0].page) if limit.evidence else (None, None)
    # The wording parser labels its evidence with the field name ("icu"),
    # not a clause number; only a numbered clause is called a clause.
    if clause and any(ch.isdigit() for ch in clause):
        where = f" (clause {clause}" + (f", page {page})" if page else ")")
    else:
        where = f" (page {page} of the wording)" if page else ""
    if cut is None:
        return [
            f"ICU-only stay ({days}, {rate}), read from the bill's ICU lines: "
            f"within your ICU limit of Rs {_rs(eligible)} a day{where}, so "
            f"nothing is deducted for the ICU rate."]
    out = [
        f"ICU-only stay ({days}, {rate}), read from the bill's ICU lines: "
        f"checked against your ICU limit of Rs {_rs(eligible)} a day{where}. "
        f"The ICU excess is Rs {_rs(cut)}."]
    prop = next((s.amount for s in adj.steps if s.rule_id == "room_rent_proportionate"), None)
    if prop:
        out.append(
            f"Rs {_rs(prop)} of the deduction above is a proportionate cut "
            f"on the associated charges, scaled by your ICU limit over the ICU "
            f"rate, as the standard product's clause scales by the ratio to "
            f"'the actual rate per day of Room Rent/ICU/ICCU charges' "
            f"(IRDAI/HLT/REG/CIR/193/07/2020, Annexure 1, clause 4.1, Note 2, "
            f"p. 121). IRDAI's June 2020 norm on proportionate "
            f"deductions (IRDAI/HLT/REG/CIR/151/06/2020, now listed as "
            f"superseded) did not permit a proportionate deduction for ICU "
            f"charges. If your policy follows that norm, the policy should pay "
            f"up to Rs {_rs(prop)} more than shown. Read your policy's "
            f"proportionate deduction clause.")
    return out


def _rs(x: Decimal) -> str:
    """Rupees with Indian grouping, and paise when there are any."""
    x = r2(Decimal(x))
    whole, paise = divmod(int(x * 100), 100)
    return pe.inr(Decimal(whole)) + (f".{paise:02d}" if paise else "")


def _eligible_icu(spec: PolicySpec) -> float | None:
    icu = spec.room_rent.icu
    if icu is None or icu.is_missing or icu.value is None:
        return None
    v = icu.value.resolve(_si(spec))
    return float(v) if v is not None else None


def _si(spec: PolicySpec) -> Decimal | None:
    if spec.sum_insured is None or spec.sum_insured.is_missing:
        return None
    return spec.sum_insured.value.amount


def _resolve(pp: PersonalPolicy, bill: Bill) -> pe._Resolved:
    try:
        return pe._resolve(pp, _admission(bill))
    except pe.NeedInput as exc:
        raise NeedInput(str(exc)) from exc


def _admission(bill: Bill) -> pe.Admission:
    return pe.Admission(
        admission_date=bill.admission_date, procedure_name=bill.diagnosis,
        lines=tuple(bill.lines),
        days=max((bill.discharge_date - bill.admission_date).days, 1),
        member_age=bill.member_age,
        for_declared_condition=bill.for_declared_condition,
        is_accident=bill.is_accident,
        exclusion_exceptions=bill.exclusion_exceptions)


def build_claim(r: pe._Resolved, bill: Bill) -> tuple[ClaimInput, list[str]]:
    if bill.discharge_date < bill.admission_date:
        raise NeedInput("discharge_date: cannot be before admission_date")
    lines = _claim_lines(bill)
    stay = stay_facts(bill, lines)
    rate, days, icu_days, occupied = stay.ward_rate, stay.ward_days, 0, None
    if stay.kind == "icu" and stay.icu_rate is not None:
        # An ICU-only stay through the engine's ICU branch: the ICU limit
        # replaces the room limit and the ICU rate is the rate charged
        # (tests/test_engine_icu.py). Days unknown: the whole stay.
        rate, days = stay.icu_rate, stay.icu_days
        icu_days = days or max((bill.discharge_date - bill.admission_date).days, 1)
        occupied = "ICU"
    return ClaimInput(
        claim_id="bill", policy_inception=r.inception,
        admission_date=bill.admission_date, discharge_date=bill.discharge_date,
        lines=lines, room_rate_charged=rate, room_days=days,
        icu_days=icu_days, room_category_occupied=occupied,
        insured_age=r.age, diagnosis=bill.diagnosis,
        is_pre_existing=r.is_pre_existing, is_accident=bill.is_accident,
        sum_insured_already_used=r.already_used,
        asserted_exclusions=list(bill.asserted_exclusions),
        exclusion_exceptions=list(bill.exclusion_exceptions)), list(stay.notes)


# ------------------------------------------------------------ per-line view


def _step_category(rule_id: str) -> str:
    if rule_id.startswith("sub_limit:"):
        return "sub_limit"
    if rule_id.startswith("policy_exclusion:"):
        return "non_payable"
    return STEP_CATEGORY.get(rule_id, "other")


def line_view(spec: PolicySpec, claim: ClaimInput, adj: Adjudication) -> tuple[list[dict], list[dict]]:
    """(per-line rows, claim-level steps).

    A line's row holds only deductions that belong to that line. The rows are
    checked against the engine's own steps; if the room or proportionate
    amounts cannot be attributed to the cent, they are left at claim level
    rather than approximated.
    """
    steps = {s.rule_id: s for s in adj.steps}
    rows = [{"description": ln.description, "head": ln.head.value,
             "billed": float(ln.amount), "deducted": 0.0, "payable_before_claim_level": float(ln.amount),
             "reasons": []} for ln in claim.lines]

    def take(i: int, amount: Decimal, label: str, clause: str | None, page: int | None) -> None:
        rows[i]["deducted"] = float(r2(Decimal(str(rows[i]["deducted"])) + amount))
        rows[i]["payable_before_claim_level"] = float(
            r2(claim.lines[i].amount - Decimal(str(rows[i]["deducted"]))))
        rows[i]["reasons"].append({"label": label, "amount": float(amount),
                                   "clause_id": clause, "page": page})

    attributed: set[str] = set()
    for i, ln in enumerate(claim.lines):
        if ln.is_non_payable:
            take(i, ln.amount, ln.non_payable_reason or "Non-payable item",
                 NON_PAYABLE_AUTHORITY, None)
    attributed |= {k for k in steps if k == "non_payable_items"
                   or k.startswith("policy_exclusion:")}

    amb = ambulance_ruling(spec, claim)
    if amb.cut_by_line and amb.rule_id in steps:
        st = steps[amb.rule_id]
        for i, cut in amb.cut_by_line.items():
            take(i, r2(cut), st.label, st.clause_id, st.page)
        attributed.add(amb.rule_id)

    room = steps.get("room_rent_cap")
    if room is not None:
        # On an ICU stay the excess is the ICU rate's, so it sits on ICU lines.
        capped = ChargeHead.ICU if claim.icu_days > 0 else ChargeHead.ROOM
        idx = [i for i, ln in enumerate(claim.lines)
               if ln.head is capped and not ln.is_non_payable]
        total = sum((claim.lines[i].amount for i in idx), Decimal(0))
        if idx and total >= room.amount:
            left = room.amount
            for n, i in enumerate(idx):
                share = left if n == len(idx) - 1 else r2(
                    room.amount * claim.lines[i].amount / total)
                left -= share
                take(i, share, room.label, room.clause_id, room.page)
            attributed.add("room_rent_cap")

    prop = steps.get("room_rent_proportionate")
    if prop is not None:
        exempt_field = spec.room_rent.proportionate_deduction_excluded_heads
        if exempt_field is None or exempt_field.is_missing:
            exempt = ChargeHead.default_proportionate_exempt()
        else:
            exempt = {HEADS[h] for h in (exempt_field.value or []) if h in HEADS}
        # An ambulance line is scaled on what the policy allows of it, as in
        # the engine; every other line on its billed amount.
        amount = {i: amb.allowed.get(i, ln.amount) for i, ln in enumerate(claim.lines)}
        idx = [i for i, ln in enumerate(claim.lines)
               if not ln.is_non_payable and ln.head not in exempt
               and ln.head not in (ChargeHead.ROOM, ChargeHead.ICU) and amount[i] > 0]
        base = sum((amount[i] for i in idx), Decimal(0))
        if idx and base > 0:
            left = prop.amount
            for n, i in enumerate(idx):
                share = left if n == len(idx) - 1 else r2(
                    prop.amount * amount[i] / base)
                left -= share
                take(i, share, prop.label, prop.clause_id, prop.page)
            attributed.add("room_rent_proportionate")

    claim_level = [{"label": s.label, "amount": float(s.amount),
                    "running_total": float(s.running_total),
                    "clause_id": s.clause_id, "page": s.page, "rule": s.rule_id,
                    "because": s.explanation}
                   for s in adj.steps if s.rule_id not in attributed]
    return rows, claim_level


# ------------------------------------------------------------- comparison


def _engine_by_category(adj: Adjudication) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for s in adj.steps:
        cat = _step_category(s.rule_id)
        slot = out.setdefault(cat, {"amount": Decimal(0), "clause_id": s.clause_id,
                                    "page": s.page, "because": s.explanation})
        slot["amount"] += s.amount
    return out


def _tokens(text: str) -> set[str]:
    # Two letters and up: "OT" and "CT" are whole descriptions on real bills.
    return {t for t in re.findall(r"[a-z]{2,}", text.lower())
            if t not in {"charges", "charge", "fees", "fee", "and", "the", "for",
                         "non", "payable", "not", "item", "items", "deduction",
                         "deducted", "disallowed", "amount", "of", "on", "in",
                         "as", "per", "to", "by", "rs"}}


def _match_line(d: InsurerDeduction, claim: ClaimInput, used: set[int]) -> int | None:
    """The bill line an insurer deduction names, or None.

    A match needs the words to overlap *and* the deduction to be no larger
    than the line. Amount alone is not enough: two lines often share one.
    """
    want = _tokens(d.description)
    if not want:
        return None
    best, best_score = None, 0.0
    for i, ln in enumerate(claim.lines):
        if i in used or d.amount > ln.amount + TOL:
            continue
        have = _tokens(ln.description)
        if not have:
            continue
        score = len(want & have) / len(want | have)
        if score > best_score:
            best, best_score = i, score
    return best if best_score >= 0.5 else None


def _why_nothing(category: str, spec: PolicySpec, claim: ClaimInput) -> str:
    """Why the engine deducts nothing of this kind on this claim."""
    if category == "room" and claim.icu_days > 0:
        icu = spec.room_rent.icu
        eligible = (icu.value.resolve(_si(spec))
                    if icu is not None and not icu.is_missing and icu.value is not None else None)
        if eligible is None:
            return "the policy as parsed states no ICU limit"
        return (f"the ICU was charged at Rs {pe.inr(claim.room_rate_charged)} a "
                f"day, within your ICU limit of Rs {pe.inr(eligible)} a day")
    if category == "room":
        eligible = pe._eligible_rate(spec)
        if eligible is None:
            return "the policy as parsed states no room rent limit"
        if claim.room_rate_charged is None:
            return ("the room rate per day is not known, so the limit could "
                    "not be checked")
        return (f"the room was charged at Rs {pe.inr(claim.room_rate_charged)} a "
                f"day, within your limit of Rs {pe.inr(eligible)} a day")
    if category == "proportionate":
        applies = spec.room_rent.proportionate_deduction_applies
        if applies is None or applies.is_missing or not applies.value:
            return ("the policy as parsed has no clause allowing a "
                    "proportionate deduction")
        return ("the room was within your limit, so there is nothing to "
                "apply a proportion to")
    if category == "co_pay":
        if spec.co_pay.is_missing:
            return "neither your schedule nor the wording as parsed has a co-pay"
        return (f"the co-pay ({spec.co_pay.value.percent}%, "
                f"{spec.co_pay.value.applies_when.replace('_', ' ')}) does not "
                f"apply to this claim")
    if category == "deductible":
        return "neither your schedule nor the wording as parsed has a deductible"
    if category == "sum_insured":
        return "the claim is within the sum insured you have left this year"
    if category == "sub_limit":
        return "the policy as parsed has no sub-limit that applies to this diagnosis"
    return "the engine makes no deduction of this kind on this claim"


def _ambulance_row(row, d: InsurerDeduction, i: int, ln: ClaimLine, amb) -> dict:
    """An insurer's cut on a road-ambulance line, against List I item 67."""
    cut = amb.cut_by_line.get(i, Decimal(0))
    rule = ("your policy as parsed states no ambulance benefit"
            if amb.rule_id == "ambulance_list_i"
            else "your policy pays road ambulance only up to its own ambulance benefit")
    if cut > 0 and d.amount <= cut + TOL:
        return row(d, "consistent", d.amount,
                   f"'{ln.description}' is road ambulance, item 67 of List I of "
                   f"the IRDAI non-payable list, and {rule}; Rs {pe.inr(cut)} of "
                   f"this line is not payable", amb.clause_id, amb.page, line=i)
    return row(d, "not_supported", cut,
               f"'{ln.description}' is road ambulance, and your policy's "
               f"ambulance benefit covers Rs {pe.inr(amb.allowed.get(i, Decimal(0)))} "
               f"of it; Rs {pe.inr(cut)} is not payable, not Rs {pe.inr(d.amount)}",
               amb.clause_id, amb.page, line=i)


def compare(spec: PolicySpec, claim: ClaimInput, adj: Adjudication,
            settlement: Settlement) -> dict:
    """Each insurer deduction: consistent, not_supported or unclear."""
    engine = _engine_by_category(adj)
    items: list[dict] = []
    used_lines: set[int] = set()

    def row(d: InsurerDeduction, verdict: str, supported: Decimal, why: str,
            clause: str | None = None, page: int | None = None,
            needs: str | None = None, line: int | None = None) -> dict:
        return {"description": d.description, "insurer_reason": d.reason,
                "letter_index": d.source_line,
                "amount": float(d.amount), "category": d.category,
                "verdict": verdict, "supported_amount": float(r2(supported)),
                "unsupported_amount": float(r2(d.amount - supported))
                if verdict == "not_supported" else 0.0,
                "why": why, "clause_id": clause, "page": page,
                "needs_document": needs,
                "bill_line": claim.lines[line].description if line is not None else None}

    # ---- item-level: non-payable deductions that name a bill line --------
    amb = ambulance_ruling(spec, claim)
    pending: dict[str, list[InsurerDeduction]] = {}
    for d in settlement.deductions:
        if d.category == "non_payable":
            i = _match_line(d, claim, used_lines)
            if i is not None:
                used_lines.add(i)
                ln = claim.lines[i]
                if ln.is_non_payable:
                    items.append(row(
                        d, "consistent", d.amount,
                        f"'{ln.description}' is on the IRDAI list of non-payable "
                        f"items ({ln.non_payable_reason})",
                        NON_PAYABLE_AUTHORITY, None, line=i))
                elif i in amb.allowed:
                    items.append(_ambulance_row(row, d, i, ln, amb))
                elif ln.head.value in MEDICAL_HEADS:
                    items.append(row(
                        d, "not_supported", Decimal(0),
                        f"'{ln.description}' is a {ln.head.value} charge for the "
                        f"treatment itself, and no item of the IRDAI non-payable "
                        f"list matches it", line=i))
                else:
                    items.append(row(
                        d, "unclear", Decimal(0),
                        f"'{ln.description}' did not match the IRDAI non-payable "
                        f"list as this tool reads it, but the match is by "
                        f"wording and can miss", needs=NEEDS["non_payable"], line=i))
                continue
        pending.setdefault(d.category, []).append(d)

    # ---- category-level ---------------------------------------------------
    already_consistent_np = sum(
        (Decimal(str(i["amount"])) for i in items
         if i["category"] == "non_payable" and i["verdict"] == "consistent"), Decimal(0))
    for category, ds in pending.items():
        if category in NEEDS and category != "non_payable":
            for d in ds:
                items.append(row(
                    d, "unclear", Decimal(0),
                    "this turns on something outside the policy wording, which "
                    "this tool cannot check", needs=NEEDS[category]))
            continue
        e = engine.get(category)
        allowed = e["amount"] if e else Decimal(0)
        if category == "non_payable":
            allowed = max(allowed - already_consistent_np, Decimal(0))
        total = sum((d.amount for d in ds), Decimal(0))
        clause = e["clause_id"] if e else None
        page = e["page"] if e else None
        if total <= allowed + TOL:
            for d in ds:
                less = (f" The policy would allow Rs {pe.inr(allowed)} here; the "
                        f"insurer deducted less." if allowed - total > TOL else "")
                items.append(row(d, "consistent", d.amount,
                                 (e["because"] if e else "") + less, clause, page))
            continue
        if category == "non_payable":
            for d in ds:
                items.append(row(
                    d, "unclear", Decimal(0),
                    f"the bill lines this tool matched to the IRDAI non-payable "
                    f"list come to Rs {pe.inr(allowed)}, less than this "
                    f"deduction, and the insurer did not name the items",
                    needs=NEEDS["non_payable"]))
            continue
        # Over-deducted: the policy supports `allowed` of `total`.
        left = allowed
        for d in ds:
            supported = min(d.amount, left)
            left -= supported
            if allowed <= TOL:
                why = _why_nothing(category, spec, claim)
            else:
                why = (f"the policy supports Rs {pe.inr(allowed)} for this "
                       f"({e['because']}); the insurer deducted Rs {pe.inr(total)}")
            if d.amount - supported <= TOL:
                items.append(row(d, "consistent", d.amount, e["because"], clause, page))
            else:
                items.append(row(d, "not_supported", supported, why, clause, page))

    paid = settlement.paid
    should = adj.payable_amount
    g = gate(spec, claim, should)
    owed = (should - paid) if paid is not None else None
    not_supported = sum((Decimal(str(i["unsupported_amount"])) for i in items), Decimal(0))
    unclear = sum((Decimal(str(i["amount"])) for i in items if i["verdict"] == "unclear"),
                  Decimal(0))
    return {
        "items": items,
        "counts": {v: sum(1 for i in items if i["verdict"] == v)
                   for v in ("consistent", "not_supported", "unclear")},
        "insurer_paid": float(paid) if paid is not None else None,
        "policy_should_pay": float(should),
        "amount_you_may_be_owed": float(max(owed, Decimal(0))) if owed is not None else None,
        "owed_range": ({"low": float(max(g.p_lo - paid, Decimal(0))),
                        "high": float(max(g.p_hi - paid, Decimal(0)))}
                       if paid is not None and g.p_lo is not None and g.p_hi is not None
                       else None),
        "insurer_paid_more_than_policy": bool(owed is not None and owed < -TOL),
        "not_supported_total": float(not_supported),
        "unclear_total": float(unclear),
        "letter_reconciliation": settlement.reconciliation(),
        "explanation": (
            "The amount you may be owed is what the policy should pay on your "
            "confirmed bill, less what the insurer paid. The 'not supported' "
            "rows are compared deduction by deduction and need not add up to "
            "it; 'unclear' rows are neither conceded nor claimed until the "
            "document named is seen."),
    }


def _repudiation(spec: PolicySpec, adj: Adjudication, settlement: Settlement) -> dict | None:
    """An insurer's outright rejection, set beside the engine's own view."""
    if not settlement.repudiated:
        return None
    text = settlement.repudiation_text
    if adj.repudiation_grounds:
        return {"verdict": "consistent", "insurer_said": text,
                "why": "The policy as parsed also does not pay this claim: "
                       + "; ".join(adj.repudiation_grounds), "needs_document": None}
    low = text.lower()
    if re.search(r"non[\s\-]?disclos|misrepresent|suppress|conceal|not\s+disclosed", low):
        return {"verdict": "unclear", "insurer_said": text,
                "why": "Non-disclosure turns on what the proposal form asked and "
                       "what was answered, which this tool has not seen.",
                "needs_document": "your proposal form, and the record the insurer "
                                  "says shows the condition existed before"}
    if re.search(r"waiting\s+period|pre[\s\-]?existing|\bped\b|excl\s?0?[123]\b|"
                 r"30\s+days|specified\s+disease", low):
        return {"verdict": "not_supported", "insurer_said": text,
                "why": "On the dates and declarations you gave, no waiting period "
                       "in the policy as parsed bars this claim. If a waiting "
                       "period's list or length could not be read from the "
                       "wording, a flag above says so: check that first.",
                "needs_document": None}
    return {"verdict": "unclear", "insurer_said": text,
            "why": "The engine finds this claim payable, but cannot test the "
                   "reason the insurer gave.",
            "needs_document": NEEDS["other"]}


def _diagnostics_note(spec: PolicySpec, rows: list[dict]) -> list[str]:
    """Say so when the engine's default scaled investigation charges.

    Where a wording has a proportionate clause and does not list the exempt
    heads, the engine uses a default of pharmacy, consumables, implants and
    ambulance. IRDAI's 2020 norm also kept diagnostics out of "associated
    medical expenses". The engine's default is settlement logic and is not
    changed here; the amount it puts at stake is stated instead.
    """
    exempt = spec.room_rent.proportionate_deduction_excluded_heads
    if exempt is not None and not exempt.is_missing:
        return []
    at_stake = sum(
        (Decimal(str(reason["amount"])) for row in rows if row["head"] == "investigation"
         for reason in row["reasons"] if "roportionate" in reason["label"]), Decimal(0))
    if at_stake <= 0:
        return []
    return [
        f"Rs {pe.inr(at_stake)} of the proportionate deduction above falls on "
        f"your investigation (diagnostic) charges. Your policy as parsed does "
        f"not say which heads are exempt, and this tool's default does not "
        f"exempt investigations. IRDAI's 2020 norm on proportionate deductions "
        f"(IRDAI/HLT/REG/CIR/151/06/2020) did not allow the cost of diagnostics "
        f"to be scaled. If your policy's definition of associated medical "
        f"expenses follows that norm, the policy should pay Rs "
        f"{pe.inr(at_stake)} more than shown here. Read that definition in "
        f"your wording."]


def _regulatory_notes(settlement: Settlement | None) -> list[dict]:
    """What the regulator has said about a kind of deduction the insurer made.

    Shown beside the comparison, never used to decide it: the engine applies
    the policy as parsed, and the circular quoted is listed as superseded.
    """
    if settlement is None or not any(d.category == "proportionate"
                                     for d in settlement.deductions):
        return []
    from .writer import SOURCES
    src = SOURCES["proportionate_deduction"]
    return [{
        "about": "proportionate deduction",
        "text": ("When this norm was issued, IRDAI did not allow pharmacy and "
                 "consumables, implants and medical devices, or diagnostics to "
                 "be part of the 'associated medical expenses' a proportionate "
                 "deduction is taken from, and did not permit one on ICU "
                 "charges. Check which heads your insurer scaled."),
        "quote": src["quote"], "quote_icu": src["quote_icu"],
        "document": src["document"], "reference": src["reference"],
        "dated": src["dated"], "url": src["url"], "retrieved": src["retrieved"],
        "status": src["cautions"][0],
    }]


# ------------------------------------------------------------------ entry


def _should_pay(pp: PersonalPolicy, bill: Bill) -> tuple[pe._Resolved, ClaimInput, Adjudication, list[str]]:
    r = _resolve(pp, bill)
    claim, notes = build_claim(r, bill)
    return r, claim, adjudicate(r.spec, claim), notes


def audit(pp: PersonalPolicy, bill: Bill, settlement: Settlement | None = None) -> dict:
    """The whole claim view: per line, claim level, flags, and the comparison."""
    r, claim, adj, notes = _should_pay(pp, bill)
    g = gate(r.spec, claim, adj.payable_amount)
    rows, claim_level = line_view(r.spec, claim, adj)

    assumptions = []
    adm = _admission(bill)
    for name, assumed, alternative, pp2, adm2 in pe._alternatives(pp, r, adm):
        bill2 = replace(bill, member_age=adm2.member_age,
                        for_declared_condition=adm2.for_declared_condition)
        _, _, other, _ = _should_pay(pp2, bill2)
        assumptions.append({
            "field": name, "question": pe.QUESTIONS[name], "assumed": assumed,
            "alternative": alternative, "alternative_is_illustration": True,
            "policy_pays_assumed": float(adj.payable_amount),
            "policy_pays_alternative": float(other.payable_amount),
            "moves_by": float(other.payable_amount - adj.payable_amount)})

    stay = stay_facts(bill, claim.lines)
    notes = notes + _diagnostics_note(r.spec, rows) + _icu_notes(r.spec, stay, claim, adj)

    comparison = None
    disputed: list[dict] = []
    if settlement is not None:
        if adj.repudiation_grounds or settlement.repudiated:
            rep = _repudiation(r.spec, adj, settlement)
            paid = settlement.paid or Decimal(0)
            comparison = {
                "items": [], "counts": {"consistent": 0, "not_supported": 0, "unclear": 0},
                "insurer_paid": float(paid), "policy_should_pay": float(adj.payable_amount),
                "amount_you_may_be_owed": float(max(adj.payable_amount - paid, Decimal(0))),
                "owed_range": ({"low": float(max(g.p_lo - paid, Decimal(0))),
                                "high": float(max(g.p_hi - paid, Decimal(0)))}
                               if g.p_lo is not None and g.p_hi is not None else None),
                "insurer_paid_more_than_policy": adj.payable_amount < paid - TOL,
                "not_supported_total": 0.0, "unclear_total": 0.0,
                "letter_reconciliation": settlement.reconciliation(),
                "repudiation": rep,
                "explanation": (
                    "The policy as parsed does not pay this claim, so the "
                    "insurer's deductions were not compared one by one."
                    if adj.repudiation_grounds else
                    "The insurer rejected the whole claim; the engine finds it "
                    "payable. See the rejection row."),
            }
            if rep and rep["verdict"] == "not_supported":
                disputed.append({"label": "Rejection of the whole claim",
                                 "amount": float(adj.payable_amount),
                                 "clause_id": None, "because": rep["why"],
                                 "classification": "not_supported"})
        else:
            comparison = compare(r.spec, claim, adj, settlement)
            comparison["repudiation"] = None
            disputed = [{"label": i["description"], "amount": i["unsupported_amount"],
                         "clause_id": i["clause_id"], "because": i["why"],
                         "classification": "not_supported"}
                        for i in comparison["items"] if i["verdict"] == "not_supported"]

    return {
        "policy": {"insurer": r.spec.insurer, "product_name": r.spec.product_name,
                   "uin": r.spec.uin, "doc_id": r.spec.doc_id},
        "bill": {"gross": float(adj.gross_amount), "lines": rows,
                 "room_rate_per_day": (None if claim.icu_days else
                                       float(claim.room_rate_charged)
                                       if claim.room_rate_charged is not None else None),
                 "room_days": None if claim.icu_days else claim.room_days_charged,
                 "eligible_room_per_day": (float(pe._eligible_rate(r.spec))
                                           if pe._eligible_rate(r.spec) else None),
                 # ward | icu | mixed | none; only "icu" is priced against
                 # the ICU limit (a mixed stay is a recorded limitation)
                 "stay": stay.kind,
                 "icu_rate_per_day": (float(stay.icu_rate)
                                      if stay.icu_rate is not None else None),
                 "icu_days": stay.icu_days,
                 "icu_checked": bool(claim.icu_days),
                 "eligible_icu_per_day": _eligible_icu(r.spec)},
        "claim_level": claim_level,
        "policy_should_pay": float(adj.payable_amount),
        "you_bear": float(adj.gross_amount - adj.payable_amount),
        "outcome": adj.outcome.value,
        "repudiated": bool(adj.repudiation_grounds),
        "grounds": list(adj.repudiation_grounds),
        "gate": {"flagged": g.flagged, "violations": list(g.violations),
                 "p_lo": float(g.p_lo) if g.p_lo is not None else None,
                 "p_hi": float(g.p_hi) if g.p_hi is not None else None,
                 "relative_width": g.relative_width},
        "flags": pe._flags(pp, r, adm),
        "notes": notes + list(adj.warnings),
        "fields": pp.field_table(),
        "assumptions": assumptions,
        "still_to_ask": [{"field": n, "question": pe.QUESTIONS[n]} for n in r.assumed],
        "comparison": comparison,
        "regulatory_notes": _regulatory_notes(settlement),
        "disputed_items": disputed,
        "offer_appeal": bool(disputed),
        "disclaimer": (
            "This applies your policy's clauses, as parsed, to the bill you "
            "confirmed. It is a basis for a question to your insurer, not a "
            "finding that the insurer is wrong."),
    }
