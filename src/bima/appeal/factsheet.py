"""V2 — the fact sheet: every fact a letter is allowed to contain.

The letter is drafted by a model. The facts are not. This module builds one
JSON object from the engine's trace and the user's own inputs, and that object
is the *only* authority for any amount, date, clause or case number that may
appear in the finished letter. `factlock` then checks the drafted text against
it, token by token.

Two decisions worth stating, because both are places where a letter could go
wrong in a way nobody would notice:

**The allow-list is built here, not inferred there.** `allowed_amounts` and the
other allow-lists are computed from the trace while the trace is in hand, with
a label saying where each value came from. A checker that re-derived them from
the letter would be checking the letter against itself.

**A precedent must be citable, not merely real.** The corpus's `award_id` is a
sixteen-character content hash this project computed; it means nothing to an
insurer's grievance cell and citing it would look like a fabrication. The
citable reference is `case_no`, the Ombudsman's own complaint number, with the
source document and page so the insurer can find it. A precedent whose
`case_no` is missing is dropped rather than cited by hash, and the count of
dropped precedents is reported in the sheet so a thin precedent section is
visible rather than silently thin.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal


class FactSheetError(ValueError):
    """A fact sheet that cannot be built honestly from the inputs given."""


@dataclass(frozen=True)
class Precedent:
    """One Ombudsman award from the corpus, as it may be cited.

    `source_doc` and `page` travel with it so the citation can be checked.
    """

    case_no: str
    insurer: str
    source_doc: str
    page: int | None
    awarded_amount: Decimal | None
    denial_grounds: tuple[str, ...] = ()

    def as_dict(self) -> dict:
        return {"case_no": self.case_no, "insurer": self.insurer,
                "source_doc": self.source_doc, "page": self.page,
                "awarded_amount": (float(self.awarded_amount)
                                   if self.awarded_amount is not None
                                   else None),
                "denial_grounds": list(self.denial_grounds)}


@dataclass(frozen=True)
class Deduction:
    """One deduction: the engine's own, or one the insurer made.

    Which of the two it is depends on the list it sits in
    (`FactSheet.deductions_supported` or `FactSheet.deductions_disputed`).
    """

    label: str
    amount: Decimal
    clause_id: str | None
    rule: str | None
    because: str

    def as_dict(self) -> dict:
        return {"label": self.label, "amount": float(self.amount),
                "clause_id": self.clause_id, "rule": self.rule,
                "because": self.because}


@dataclass
class FactSheet:
    """The letter's whole permitted world."""

    insurer: str
    policy_no: str
    claim_id: str
    sum_insured: Decimal
    gross_billed: Decimal
    engine_payable: Decimal
    insurer_paid: Decimal
    disputed: Decimal
    #: Deductions the *insurer* made that the policy does not support. These
    #: are what the letter disputes. They come from the claim understander
    #: (A4) or from the user reading their settlement letter; empty when the
    #: insurer's deductions were not itemised.
    deductions_disputed: tuple[Deduction, ...]
    precedents: tuple[Precedent, ...]
    dates: dict[str, date]
    clauses_cited: tuple[str, ...]
    rules_cited: tuple[str, ...]
    precedents_dropped: int = 0
    notes: tuple[str, ...] = ()
    #: Deductions the *engine* applied: the ones the policy supports. The
    #: letter concedes these; it must never list them as disputed.
    deductions_supported: tuple[Deduction, ...] = ()
    #: Amounts the letter may state, each with where it came from. Keyed by the
    #: Decimal so the lock can look a value up; the label is for the violation
    #: message, which is far more useful when it can say what the number was.
    allowed_amounts: dict[Decimal, str] = field(default_factory=dict)
    #: The policy's co-payment percentage, when the engine applied one to the
    #: balance and the disputed items can be reconciled through it (see
    #: `_copay_reconciliation`); else None.
    copay_rate: Decimal | None = None
    #: The co-payment the policyholder bears on the disputed items anyway
    #: (itemised total x rate); None when `copay_rate` is None.
    copay_share: Decimal | None = None
    #: The part of the shortfall no itemised deduction explains (after the
    #: co-payment when `copay_rate` is set); 0 when the items explain it all;
    #: None when nothing was itemised or there is no shortfall.
    unexplained_remainder: Decimal | None = None

    def as_dict(self) -> dict:
        return {
            "insurer": self.insurer,
            "policy_no": self.policy_no,
            "claim_id": self.claim_id,
            "sum_insured": float(self.sum_insured),
            "gross_billed": float(self.gross_billed),
            "engine_payable": float(self.engine_payable),
            "insurer_paid": float(self.insurer_paid),
            "disputed": float(self.disputed),
            "deductions_disputed": [d.as_dict()
                                    for d in self.deductions_disputed],
            "deductions_supported": [d.as_dict()
                                     for d in self.deductions_supported],
            "precedents": [p.as_dict() for p in self.precedents],
            "precedents_dropped": self.precedents_dropped,
            "dates": {k: v.isoformat() for k, v in self.dates.items()},
            "clauses_cited": list(self.clauses_cited),
            "rules_cited": list(self.rules_cited),
            "notes": list(self.notes),
            "allowed_amounts": {str(k): v
                                for k, v in sorted(self.allowed_amounts.items())},
        }


def with_dates(sheet: FactSheet, **extra: date | None) -> FactSheet:
    """A copy of the sheet carrying additional dates.

    Used to register the dates the eligibility checker *derives* — the
    limitation deadline under rule 14(3)(b), the date the door opens under
    14(3)(a)(ii) — which are facts the letter should be able to state but
    which no one typed in. Amounts are untouched: a date is not money.
    """
    merged = {**sheet.dates, **{k: v for k, v in extra.items() if v}}
    return replace(sheet, dates=merged)


_PCT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_COPAY_WORD = re.compile(r"co-?\s?pay", re.IGNORECASE)
_CENT = Decimal("0.01")
#: A remainder this small is rounding in the insurer's or A4's figures.
_RUPEE = Decimal("1.00")


def _copay_reconciliation(trace: dict, disputed_items: tuple[Deduction, ...]
                          ) -> tuple[Decimal, Decimal, Decimal] | None:
    """(rate %, co-payment share of the items, items after co-payment), or None.

    When the policy's co-payment applies to the balance, a deduction of Rs X
    the insurer should not have made costs the policyholder X x (1 - c): the
    insurer would have kept its c% co-payment on that X anyway. The shortfall
    is then the itemised total less that share, and the share is not an
    unexplained remainder. Eight of the 30 letters the owner read (C7) asked
    the insurer to explain exactly that share, because the sheet's note called
    the gap "not explained by an itemised deduction".

    Only where the reconciliation is plain arithmetic: one co-payment step
    with a stated percentage, no sum-insured cap (which can absorb part of a
    deduction), and no disputed item that is itself about the co-payment (a
    co-payment dispute is not co-paid; S20 and S26 in C7, where the owner
    confirmed the plain difference is genuinely unexplained).
    """
    steps = trace.get("steps", [])
    copay = [s for s in steps if s.get("rule") == "co_pay" and s.get("amount")]
    if len(copay) != 1 or not disputed_items:
        return None
    if any(s.get("rule") == "sum_insured_cap" and s.get("amount") for s in steps):
        return None
    if any(d.rule == "co_pay" or _COPAY_WORD.search(d.label) for d in disputed_items):
        return None
    m = _PCT.search(f"{copay[0].get('label', '')} {copay[0].get('because', '')}")
    if not m:
        return None
    rate = Decimal(m.group(1))
    if rate == rate.to_integral_value():
        rate = rate.quantize(Decimal(1))
    if not Decimal(0) < rate < Decimal(100):
        return None
    itemised = sum((d.amount for d in disputed_items), Decimal(0))
    share = (itemised * rate / 100).quantize(_CENT, rounding=ROUND_HALF_UP)
    return rate, share, itemised - share


def _dec(value, label: str) -> Decimal:
    try:
        return Decimal(str(value))
    except Exception as exc:                                     # noqa: BLE001
        raise FactSheetError(f"{label} is not a number: {value!r}") from exc


def build(trace: dict, *, insurer: str, policy_no: str, sum_insured,
          insurer_paid, dates: dict[str, date],
          precedents: list[dict] | None = None,
          rules_cited: tuple[str, ...] = (),
          disputed_items: list[dict] | None = None) -> FactSheet:
    """Build the sheet from an `/api/adjudicate` trace plus the user's facts.

    `disputed_items` are the insurer's deductions that the policy does not
    support, each `{"label", "amount", "clause_id" (optional), "because"}`.
    The claim understander (A4) produces them by comparing the insurer's
    settlement letter with the engine's trace; a user can also type them in.
    Like `insurer_paid`, they are facts about what the insurer did, which the
    engine cannot know.

    The engine's own deductions go to `deductions_supported`. Until November
    2026 they were stored as `deductions_disputed` and the letters printed
    them under "The deductions I dispute are", which had the user disputing
    exactly the deductions the policy supports, in a letter whose "amount
    payable" already had them taken off.

    `insurer_paid` is the user's own figure for what the insurer actually
    settled, which is the one number here the engine cannot supply. The
    disputed amount is the difference, and it is computed rather than asked
    for: a user who has to subtract two numbers themselves will sometimes get
    it wrong, and the letter would then carry their arithmetic as a fact.
    """
    if not isinstance(trace, dict) or "payable" not in trace:
        raise FactSheetError(
            "trace must be an adjudication response containing 'payable'")

    payable = _dec(trace["payable"], "payable")
    paid = _dec(insurer_paid, "insurer_paid")
    if paid < 0:
        raise FactSheetError("insurer_paid cannot be negative")
    disputed = payable - paid

    deductions = tuple(
        Deduction(label=s["label"], amount=_dec(s["amount"], "step amount"),
                  clause_id=s.get("clause_id"), rule=s.get("rule"),
                  because=s.get("because", ""))
        for s in trace.get("steps", [])
        if _dec(s["amount"], "step amount") != 0)

    kept, dropped = [], 0
    for p in (precedents or []):
        case_no = (p.get("case_no") or "").strip()
        if not case_no:
            # Citing the internal hash instead would read as a fabricated
            # reference, which is worse than citing nothing.
            dropped += 1
            continue
        awarded = p.get("awarded_amount")
        kept.append(Precedent(
            case_no=case_no,
            insurer=(p.get("insurer_normalised") or p.get("insurer") or
                     "").strip(),
            source_doc=(p.get("source_doc") or "").strip(),
            page=p.get("source_page_start"),
            awarded_amount=(_dec(awarded, "awarded_amount")
                            if awarded is not None else None),
            denial_grounds=tuple(p.get("denial_grounds") or ())))

    disputed_list = []
    for i, item in enumerate(disputed_items or []):
        if not isinstance(item, dict):
            raise FactSheetError(f"disputed_items[{i}]: expected an object")
        label = str(item.get("label") or "").strip()
        if not label:
            raise FactSheetError(f"disputed_items[{i}].label is required")
        amount = _dec(item.get("amount"), f"disputed_items[{i}].amount")
        if amount <= 0:
            raise FactSheetError(
                f"disputed_items[{i}].amount must be more than zero")
        disputed_list.append(Deduction(
            label=label, amount=amount,
            clause_id=(str(item["clause_id"]).strip()
                       if item.get("clause_id") else None),
            rule=item.get("rule"),
            because=str(item.get("because") or "").strip()))
    disputed_tuple = tuple(disputed_list)

    clauses = tuple(sorted(
        {s["clause_id"] for s in trace.get("steps", []) if s.get("clause_id")}
        | {d.clause_id for d in disputed_tuple if d.clause_id}))

    sheet = FactSheet(
        insurer=insurer, policy_no=policy_no,
        claim_id=str(trace.get("claim_id", "")),
        # Not in the trace: the adjudication response does not echo the sum
        # insured, so it comes from the policy the caller already holds.
        sum_insured=_dec(sum_insured, "sum_insured"),
        gross_billed=_dec(trace.get("gross", 0), "gross"),
        engine_payable=payable, insurer_paid=paid, disputed=disputed,
        deductions_disputed=disputed_tuple, precedents=tuple(kept),
        dates=dict(dates), clauses_cited=clauses, rules_cited=rules_cited,
        precedents_dropped=dropped, deductions_supported=deductions)

    # The co-payment on the disputed items is the policyholder's own share,
    # not an unexplained remainder (C7: 8 of 30 letters said otherwise).
    reco = (_copay_reconciliation(trace, disputed_tuple)
            if disputed_tuple and disputed > 0 else None)
    remainder: Decimal | None = None
    if reco is not None:
        remainder = disputed - reco[2]
        if remainder < -_RUPEE:
            reco = None             # the items cost more than the shortfall: no reconciliation
        elif abs(remainder) <= _RUPEE:
            remainder = Decimal(0)
    if reco is None and disputed_tuple and disputed > 0:
        remainder = abs(disputed - sum((d.amount for d in disputed_tuple), Decimal(0)))
    if reco is not None:
        sheet.copay_rate, sheet.copay_share = reco[0], reco[1]
    sheet.unexplained_remainder = remainder

    # The allow-list. Every entry is labelled, because "148275 is not in the
    # fact sheet" is a far less useful violation message than "148275 is not
    # the payable amount (147,900) nor any other permitted figure".
    allowed: dict[Decimal, str] = {
        # Not "per the engine trace": the model repeated the label and called the
        # product's calculation "the insurer's own engine trace" (C7, 6 of 30).
        payable: "the amount payable on the terms of the policy",
        paid: "the amount the insurer settled",
        disputed: "the disputed difference",
        _dec(trace.get("gross", 0), "gross"): "the gross amount billed",
        _dec(trace.get("admissible", 0), "admissible"):
            "the admissible amount",
        _dec(trace.get("total_deducted", 0), "total_deducted"):
            "the total of the deductions the policy supports (not what the insurer deducted)",
    }
    for d in deductions:
        allowed.setdefault(d.amount, f"deduction: {d.label}")
    for d in disputed_tuple:
        allowed.setdefault(d.amount, f"insurer's deduction: {d.label}")
    if disputed_tuple:
        itemised_total = sum((d.amount for d in disputed_tuple), Decimal(0))
        allowed.setdefault(itemised_total,
                           "the total of the insurer's disputed deductions")
        # The sheet's own note prints this gap when the itemisation does not
        # explain the shortfall; a letter repeating the sheet must pass
        # (found by the A5 pilot, 16 Nov 2026).
        if reco is not None:
            rate, share, after = reco
            allowed.setdefault(share, f"your {rate}% co-payment on the disputed deductions")
            allowed.setdefault(after, f"the disputed deductions after your {rate}% co-payment")
            if remainder:
                allowed.setdefault(remainder, "the part of the shortfall no itemised "
                                              "deduction explains, after the co-payment")
        elif disputed > 0 and itemised_total != disputed:
            allowed.setdefault(abs(disputed - itemised_total),
                               "the shortfall not explained by an itemised "
                               "deduction")
    for p in kept:
        if p.awarded_amount is not None:
            allowed.setdefault(p.awarded_amount,
                               f"amount awarded in {p.case_no}")
    allowed.setdefault(_dec(sum_insured, "sum_insured"), "the sum insured")
    for key in ("eligible_room_per_day", "room_charged_per_day"):
        if trace.get(key) is not None:
            allowed.setdefault(_dec(trace[key], key), key.replace("_", " "))
    if trace.get("length_of_stay_days") is not None:
        allowed.setdefault(_dec(trace["length_of_stay_days"], "stay"),
                           "length of stay in days")
    # Figures inside the engine's own explanations. The template quotes
    # `because` verbatim ("charged 1900.00 against an eligible 1050.00"), so
    # those numbers reach the page and must be permitted.
    #
    # This is not a loosening of the check. The lock exists to stop a *model*
    # inventing a figure; a number produced by the deterministic engine and
    # printed unaltered is exactly the kind of fact the sheet is for. Leaving
    # them out made the lock flag every real template letter.
    for d in (*deductions, *disputed_tuple):
        for raw in re.findall(r"\d[\d,]*(?:\.\d+)?", d.because or ""):
            value = _dec(raw.replace(",", ""), "explanation figure")
            allowed.setdefault(
                value, f"figure in the explanation of {d.label}")

    # Zero is not a fact worth protecting and matches far too much prose.
    allowed.pop(Decimal("0"), None)
    sheet.allowed_amounts = allowed

    notes = []
    if dropped:
        notes.append(
            f"{dropped} precedent(s) had no case number in the corpus and "
            f"were dropped rather than cited by internal hash.")
    if reco is not None:
        rate, share, after = reco
        itemised = sum((d.amount for d in disputed_tuple), Decimal(0))
        head = (f"The itemised deductions in dispute add up to Rs {itemised:,.2f}. The "
                f"policy's {rate}% co-payment applies to them too, so they cost you "
                f"Rs {after:,.2f} (Rs {itemised:,.2f} less your co-payment of "
                f"Rs {share:,.2f}).")
        if remainder == 0:
            notes.append(
                f"{head} That is the shortfall of Rs {disputed:,.2f}"
                f"{'' if after == disputed else ' to within Re 1'}: nothing in the "
                f"shortfall is unexplained. The Rs {share:,.2f} is your own co-payment, "
                f"not an unexplained deduction; do not ask the insurer to explain it.")
        else:
            notes.append(
                f"{head} The shortfall is Rs {disputed:,.2f}, so Rs {remainder:,.2f} of "
                f"it is not explained by an itemised deduction.")
    elif disputed_tuple and disputed > 0:
        itemised = sum((d.amount for d in disputed_tuple), Decimal(0))
        if itemised != disputed:
            notes.append(
                f"The itemised deductions in dispute add up to Rs "
                f"{itemised:,.2f}; the shortfall is Rs {disputed:,.2f}. The "
                f"difference of Rs {abs(disputed - itemised):,.2f} is not "
                f"explained by an itemised deduction.")
    if disputed <= 0:
        notes.append(
            f"The insurer paid {paid}, which is not less than the "
            f"{payable} this policy makes payable. There is no short payment "
            f"to appeal on these figures.")
    sheet.notes = tuple(notes)
    return sheet
