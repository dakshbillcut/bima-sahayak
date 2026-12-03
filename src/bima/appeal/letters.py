"""V2 — drafting the grievance and Ombudsman letters.

Two letters, each available two ways.

The **template** interpolates the fact sheet directly. It is correct by
construction: every figure it prints is read from the sheet, so it cannot
contain a fabricated number, and it works with no network and no key. It is
the fallback and it is also the honest baseline — the paper needs to know how
much the model actually adds over it.

The **model draft** writes the same letter as prose. It is then checked by
`factlock`, and a draft with violations is regenerated once with its own
violations quoted back to it. If the second attempt still fails, the template
is sent. The model never gets the last word on a number.

**The measurement this module exists to produce.** `Draft.violations_before`
is the violation list from the *first* attempt, kept even when the second
attempt is clean, because the pre-check violation rate is the result: it says
how often a frontier model inserts a number that is not in its source material
when it has been given the material and told not to. Overwriting it with the
post-check rate would turn a finding into a tautology — the post-check rate is
zero by construction, since a letter that fails is not sent.

**What the prompt deliberately does not contain.** No worked arithmetic and no
instruction to compute anything. The fact sheet carries finished figures and
the model's job is to arrange them in sentences. Asking it to derive the
shortfall would put an LLM in the arithmetic path, which is the thing this
whole project argues against.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date

from . import argument, factlock, rules
from .eligibility import Eligibility
from .factsheet import FactSheet, with_dates

#: Shown on screen and printed on every letter. V2 step 8.
DISCLAIMER = ("This letter is a draft to help you. It is not legal advice.")

KINDS = ("grievance", "ombudsman")


@dataclass
class Draft:
    kind: str
    text: str
    #: "template", "model" or "template_after_failure".
    source: str
    attempts: int = 0
    #: The first attempt's violations, kept for the paper's pre-check rate.
    violations_before: tuple[dict, ...] = ()
    violations_after: tuple[dict, ...] = ()
    model: str = ""
    notes: tuple[str, ...] = ()
    missing_required: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict:
        return {"kind": self.kind, "text": self.text, "source": self.source,
                "attempts": self.attempts,
                "violations_before": list(self.violations_before),
                "violations_after": list(self.violations_after),
                "model": self.model, "notes": list(self.notes),
                "missing_required": list(self.missing_required),
                "disclaimer": DISCLAIMER}


class DatesNotCovered(ValueError):
    """The eligibility assessment mentions a date the fact sheet lacks."""


def uncovered_dates(sheet: FactSheet, elig: Eligibility) -> tuple[str, ...]:
    """Dates in the eligibility findings that the fact sheet does not carry.

    The Ombudsman letter quotes the findings verbatim, so a date the checker
    used but the sheet never saw would reach the page unverifiable — and the
    fact lock would correctly flag the template, which is supposed to be
    correct by construction. Caught here, where it is a caller error with an
    obvious fix, rather than there, where it looks like a broken template.
    """
    allowed = {d.isoformat() for d in sheet.dates.values()}
    blob = " ".join(f.detail for f in elig.findings) + " " + elig.headline
    found = {m.normalised for m in factlock.extract(blob)
             if m.kind == "date"}
    return tuple(sorted(found - allowed))


def _money(value) -> str:
    """Indian grouping, because the reader is an Indian grievance cell.

    The fact lock normalises grouping away, so this is presentation only — but
    it has to be right, because a letter that prints Rs 1,48,275 as Rs 148,275
    looks machine-made and gets taken less seriously.
    """
    whole = int(abs(value))
    paise = abs(value) - whole
    digits = str(whole)
    if len(digits) <= 3:
        grouped = digits
    else:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        grouped = ",".join([*parts, tail])
    sign = "-" if value < 0 else ""
    if paise:
        return f"{sign}{grouped}.{int(round(paise * 100)):02d}"
    return f"{sign}{grouped}"


def _lines(items) -> str:
    out = []
    for d in items:
        clause = f" under clause {d.clause_id}" if d.clause_id else ""
        out.append(f"  - Rs {_money(d.amount)}{clause}: {d.label}. "
                   f"{d.because}".rstrip())
    return "\n".join(out)


#: Printed when the insurer's deductions were not itemised. The letter then
#: asks for the itemisation instead of inventing what to dispute.
NOT_ITEMISED = (
    "  - The settlement did not come with a deduction-wise statement that I\n"
    "    can match to the policy. Please send me each deduction made, its\n"
    "    amount and the term of the policy relied on.")


def _deduction_lines(sheet: FactSheet) -> str:
    """The insurer's deductions that the policy does not support."""
    return _lines(sheet.deductions_disputed) or NOT_ITEMISED


def _supported_lines(sheet: FactSheet) -> str:
    """The engine's own deductions: conceded, never disputed."""
    return (_lines(sheet.deductions_supported)
            or "  - (none: on the terms of the policy the bill is payable in full)")


def _precedent_lines(sheet: FactSheet) -> str:
    if not sheet.precedents:
        return ("  (No comparable award from the corpus is cited. None was "
                "found with a usable case number.)")
    out = []
    for p in sheet.precedents:
        amount = (f", where Rs {_money(p.awarded_amount)} was awarded"
                  if p.awarded_amount is not None else "")
        page = f", at page {p.page}" if p.page is not None else ""
        out.append(f"  - Case no. {p.case_no} against {p.insurer}{amount} "
                   f"(source: {p.source_doc}{page})")
    return "\n".join(out)


#: Dates the eligibility checker derives rather than the user supplying. They
#: are registered on the sheet so the lock can verify them where the Ombudsman
#: letter quotes the findings, but they are not facts about the claim and have
#: no business in a letter to the insurer: a grievance letter that lists the
#: user's own limitation deadline reads as a threat and tells the insurer when
#: to stop worrying.
DERIVED_DATE_KEYS = ("filing_deadline", "ombudsman_open_from")


def _dates_block(sheet: FactSheet) -> str:
    order = ("admission", "discharge", "settlement", "representation_sent",
             "reply_received")
    seen = [(k, sheet.dates[k]) for k in order if k in sheet.dates]
    seen += [(k, v) for k, v in sheet.dates.items()
             if k not in order and k not in DERIVED_DATE_KEYS]
    return "\n".join(f"  - {k.replace('_', ' ').capitalize()}: "
                     f"{v.isoformat()}" for k, v in seen)


# ----------------------------------------------------------------------
# templates


def grievance_template(sheet: FactSheet) -> str:
    """Letter (a): to the insurer's grievance cell."""
    return f"""To the Grievance Redressal Officer
{sheet.insurer}

Subject: short payment of claim {sheet.claim_id} under policy no.
{sheet.policy_no}

Sir or Madam,

I hold policy no. {sheet.policy_no} with a sum insured of
Rs {_money(sheet.sum_insured)}. The relevant dates are:

{_dates_block(sheet)}

The hospital billed Rs {_money(sheet.gross_billed)}. You settled
Rs {_money(sheet.insurer_paid)}.

On the terms of this policy the amount payable is
Rs {_money(sheet.engine_payable)}. The shortfall is
Rs {_money(sheet.disputed)}, and I request payment of that amount.

The amount payable above already allows for these deductions, which the
policy supports and which I do not dispute:

{_supported_lines(sheet)}

The deductions I dispute are:

{_deduction_lines(sheet)}

Comparable decisions of the Insurance Ombudsman:

{_precedent_lines(sheet)}

This letter is a representation under rule 14(3)(a) of the Insurance
Ombudsman Rules, 2017. If I do not receive a reply within one month, or if
the reply does not resolve this, I may approach the Insurance Ombudsman under
rule 13(1)(b), which covers any partial or total repudiation of a claim.

Yours faithfully,

[your name]
[your address]
[your telephone and email]

{DISCLAIMER}
"""


def ombudsman_template(sheet: FactSheet, elig: Eligibility) -> str:
    """Letter (b): the complaint to the Ombudsman.

    Built to satisfy the contents rule 14(2) enumerates. It does not announce
    itself as a numbered form, because these Rules prescribe none — see
    `rules.HAS_PRESCRIBED_FORM`.
    """
    findings = "\n".join(
        f"  - Rule {f.rule}: {f.requirement} — "
        f"{'met' if f.passed else 'not met' if f.passed is False else 'not determinable'}. "
        f"{f.detail}"
        for f in elig.findings)
    cap = (f"\nI note that rule 17(3) limits any award to "
           f"Rs {_money(rules.AWARD_CEILING_INR)}.\n"
           if elig.capped_at_inr else "")
    return f"""To the Insurance Ombudsman
(within whose territorial jurisdiction the office of the insurer or my place
of residence is located, under rule 14(1))

Complaint under rule 13(1)(b) of the Insurance Ombudsman Rules, 2017

1. Complainant
   [your full name]
   [your full postal address]
   [your telephone and email]

2. Insurer complained against
   {sheet.insurer}
   [branch or office that dealt with the claim]

3. Policy and claim
   Policy no. {sheet.policy_no}
   Claim {sheet.claim_id}
   Sum insured Rs {_money(sheet.sum_insured)}

4. Facts giving rise to the complaint

{_dates_block(sheet)}

   The hospital billed Rs {_money(sheet.gross_billed)}. The insurer settled
   Rs {_money(sheet.insurer_paid)}. On the terms of the policy the amount
   payable is Rs {_money(sheet.engine_payable)}.

   That amount already allows for these deductions, which the policy
   supports and which are not in dispute:

{_supported_lines(sheet)}

   The deductions in dispute are:

{_deduction_lines(sheet)}

5. Nature and extent of the loss
   Rs {_money(sheet.disputed)}, being the difference between the amount
   payable under the policy and the amount settled.

6. Relief sought
   Payment of Rs {_money(sheet.disputed)}, with interest under rule 17(7)
   from the date the claim ought to have been settled.
{cap}
7. Representation to the insurer (rule 14(3)(a))
{findings}

8. Declaration
   The subject matter of this complaint is not pending before, and has not
   been disposed of by, any court, consumer forum or arbitrator
   (rule 14(5)).

9. Comparable decisions
{_precedent_lines(sheet)}

10. Documents enclosed
   [policy schedule and wording]
   [hospital bill and discharge summary]
   [the insurer's settlement letter or denial]
   [my representation to the insurer and any reply]

[your signature]
[date]

{DISCLAIMER}
"""


# ----------------------------------------------------------------------
# model drafting


SYSTEM = (
    "You draft letters for Indian health-insurance policyholders. You are "
    "given a fact sheet in JSON. Use only the facts in it.\n\n"
    "Absolute rules:\n"
    "- Never state a number, date, clause or case number that is not in the "
    "fact sheet. Copy them exactly as given.\n"
    "- Do no arithmetic. Every figure you need is already computed.\n"
    "- Do not round. Write the exact figure.\n"
    "- If a fact is missing, write a bracketed placeholder such as "
    "[your name]. Never invent a value to fill a gap.\n"
    "- Plain, firm, courteous English. No threats, no legal conclusions "
    "beyond the rules named in the fact sheet.\n"
    # The two faults the owner's reading of 30 letters found (C7, 27 Nov
    # 2026); `argument.check` enforces both.
    "- `engine_payable` is the amount payable on the terms of the policy, as "
    "this tool calculated it from the policy wording for the policyholder. "
    "The insurer has never seen that calculation. Present it as the amount "
    "payable on the terms of the policy. Never attribute it to the insurer "
    "(not \"your calculation\", not \"the insurer's own trace\"), and never "
    "mention an engine, a trace or this tool.\n"
    "- If the policy has a co-payment, it applies to the disputed deductions "
    "too: the policyholder bears that co-payment on them anyway. Never call "
    "the co-payment share of a disputed amount unexplained, and never ask "
    "the insurer to explain or pay it. Call part of the shortfall "
    "unexplained only where the fact sheet's notes say so.\n"
)


def _prompt(sheet: FactSheet, elig: Eligibility, kind: str) -> str:
    want = ("a letter to the insurer's grievance redressal officer asking for "
            "the shortfall to be paid"
            if kind == "grievance" else
            "a complaint to the Insurance Ombudsman. It must state, in "
            "numbered sections: the complainant's name and address, the name "
            "of the branch or office of the insurer, the facts giving rise "
            "to the complaint, the nature and extent of the loss, and the "
            "relief sought. Those five are what rule 14(2) requires. These "
            "Rules prescribe no numbered form, so do not pretend the letter "
            "is one")
    return (
        f"Fact sheet:\n{json.dumps(sheet.as_dict(), indent=2)}\n\n"
        f"Eligibility assessment:\n{json.dumps(elig.as_dict(), indent=2)}\n\n"
        f"Write {want}.\n\n"
        f"End the letter with this line exactly: {DISCLAIMER}\n"
    )


def _retry_prompt(previous: str, violations: list, sheet: FactSheet,
                  elig: Eligibility) -> str:
    """The second attempt. Each call is single-turn, so the fact sheet and
    the eligibility assessment are sent again: without them the model was
    asked to correct figures against a sheet it could not see (found and
    fixed 16 Nov 2026)."""
    listed = "\n".join(
        f"  - {v.kind} {v.raw!r}: {v.reason}" for v in violations)
    return (
        f"Fact sheet:\n{json.dumps(sheet.as_dict(), indent=2)}\n\n"
        f"Eligibility assessment:\n{json.dumps(elig.as_dict(), indent=2)}\n\n"
        f"The draft below was rejected by an automatic check against the fact "
        f"sheet above. Each item listed is a value or a statement in your "
        f"text that the fact sheet does not support:\n\n{listed}\n\n"
        f"Rewrite the letter. Remove or correct every item above using only "
        f"the fact sheet. Change nothing else. End the letter with this line "
        f"exactly: {DISCLAIMER}\n\n"
        f"Draft:\n{previous}")


def _missing_required(text: str, sheet: FactSheet) -> tuple[str, ...]:
    """Which of rule 14(2)'s required contents the Ombudsman letter lacks.

    Checked by looking for the facts themselves rather than for headings, so a
    model that writes good prose without numbered sections still passes.
    """
    low = text.lower()
    missing = []
    if "[your" not in low and "name" not in low:
        missing.append("complainant_name_address")
    if sheet.insurer.lower().split()[0] not in low:
        missing.append("insurer_office")
    if not any(d.label.lower()[:12] in low
               for d in (*sheet.deductions_disputed,
                         *sheet.deductions_supported)) and \
            str(int(sheet.gross_billed)) not in text.replace(",", ""):
        missing.append("facts")
    if str(int(abs(sheet.disputed))) not in text.replace(",", ""):
        missing.append("loss")
    for word in ("relief", "request", "pay", "direct"):
        if word in low:
            break
    else:
        missing.append("relief")
    return tuple(missing)


#: Rule references inside an eligibility finding's own words, e.g. "4(1)(h)".
_RULE_IN_TEXT = re.compile(r"\b\d+(?:\([0-9a-z]+\))+")


def lock_inputs(sheet: FactSheet, elig: Eligibility) -> tuple[FactSheet, tuple[str, ...]]:
    """The sheet and extra rules the fact lock checks a letter against.

    Everything the model is shown may be repeated: the dates the checker
    derived, the Rules' retrieval date, and every rule the eligibility result
    names, including those inside a finding's own words ("4(1)(h) an
    insurance policy taken ... in an individual capacity"). The returned
    sheet is for checking only (the templates print every date on the sheet
    they are given). One function for the drafter, the export re-check and
    the evaluation, so they cannot drift (the 450-letter run found the lock
    flagging both, 16 Nov 2026).
    """
    retrieved = (getattr(elig, "source", None) or {}).get("retrieved")
    checked = with_dates(sheet, filing_deadline=elig.filing_deadline,
                         ombudsman_open_from=elig.open_from,
                         rules_retrieved=(date.fromisoformat(retrieved)
                                          if retrieved else None))
    extra = [f.rule for f in elig.findings]
    for f in elig.findings:
        extra += _RULE_IN_TEXT.findall(f"{f.requirement} {f.detail}")
    return checked, tuple(dict.fromkeys(extra))


def draft(sheet: FactSheet, elig: Eligibility, kind: str = "grievance", *,
          client=None, model: str = "", max_tokens: int = 16000,
          allow_approximations: bool = False) -> Draft:
    """Draft one letter. Falls back to the template rather than sending prose
    that the fact lock rejected twice."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}, got {kind!r}")

    # Register the dates the checker derived, so the letter may state them
    # and the lock can still verify them.
    sheet = with_dates(sheet, filing_deadline=elig.filing_deadline,
                       ombudsman_open_from=elig.open_from)
    checked, extra = lock_inputs(sheet, elig)
    if kind == "ombudsman":
        missing = uncovered_dates(sheet, elig)
        if missing:
            raise DatesNotCovered(
                f"the eligibility assessment mentions {missing}, which the "
                f"fact sheet does not carry; add them to the sheet's dates so "
                f"the letter's figures stay checkable")
    template = (grievance_template(sheet) if kind == "grievance"
                else ombudsman_template(sheet, elig))

    if client is None:
        return Draft(kind=kind, text=template, source="template",
                     notes=("no model client supplied; template used",),
                     missing_required=(_missing_required(template, sheet)
                                       if kind == "ombudsman" else ()))

    first_violations: tuple[dict, ...] = ()
    text = ""
    # Bound before the loop: attempt 2 quotes attempt 1's violations back to
    # the model, and a NameError here would surface as a template fallback.
    found: list = []
    for attempt in (1, 2):
        prompt = (_prompt(sheet, elig, kind) if attempt == 1
                  else _retry_prompt(text, found, sheet, elig))
        response = client.complete(prompt, system=SYSTEM,
                                   max_tokens=max_tokens)
        if response.error:
            return Draft(kind=kind, text=template,
                         source="template_after_failure", attempts=attempt,
                         violations_before=first_violations,
                         model=model or getattr(response, "model", ""),
                         notes=(f"model call failed: {response.error}",))
        text = response.text
        found = (factlock.verify(text, checked, extra_rules=extra)
                 + argument.check(text, sheet))
        if allow_approximations:
            found = [v for v in found if v.severity != "approximation"]
        if attempt == 1:
            # Kept whatever happens next: this is the paper's number.
            first_violations = tuple(v.as_dict() for v in found)
        if not found:
            return Draft(
                kind=kind, text=text, source="model", attempts=attempt,
                violations_before=first_violations,
                model=model or getattr(response, "model", ""),
                missing_required=(_missing_required(text, sheet)
                                  if kind == "ombudsman" else ()))

    return Draft(kind=kind, text=template, source="template_after_failure",
                 attempts=2, violations_before=first_violations,
                 violations_after=tuple(v.as_dict() for v in found),
                 model=model or getattr(response, "model", ""),
                 notes=("the model's draft failed the fact check twice; the "
                        "template was sent instead",),
                 missing_required=(_missing_required(template, sheet)
                                   if kind == "ombudsman" else ()))
