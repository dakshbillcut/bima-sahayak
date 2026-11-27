"""C7: two argument faults the fact lock cannot see, checked deterministically.

The fact lock (`factlock`) checks that every figure, date and reference in a
letter is on the fact sheet. The owner's reading of 30 model letters (C7,
`tools/letter_review_answers_daksh.csv`) found two recurring faults with every
figure right:

``copay_unexplained``
    The policyholder's own co-payment on a disputed deduction called
    "unexplained" (8 of 30 letters). If the policy's c% co-payment applies to
    the balance, disputing Rs X recovers only X x (1 - c); the other X x c was
    never owed. A letter asking the insurer to explain or pay it argues for
    money the policy does not give. Caught when a sentence that calls an
    amount unexplained, unaccounted for or a discrepancy (or asks for it to be
    explained) states the sheet's ``copay_share`` and does not mention the
    co-payment.

``engine_as_insurer`` / ``engine_named``
    This product's calculation attributed to the insurer ("the insurer's own
    engine trace", "your engine assessed ...", 6 of 30), or the internal
    engine or trace named at all ("the trace shows ..."), which the reader has
    never seen. Caught by the words "engine" and "trace"; attributed when the
    insurer ("insurer's", "your", "their", "the company's") owns them.

A finding is a `factlock.Violation`, so the drafter treats it like a figure
the sheet does not support: one regeneration with the finding quoted back, then
the template. The templates pass this check by construction (tested).
"""
from __future__ import annotations

import re
from decimal import Decimal

from . import factlock
from .factsheet import FactSheet

#: Words that call an amount unexplained or ask for an explanation.
_UNEXPLAINED = re.compile(
    r"unexplained|unaccounted|\bexplain|explanation|not\s+(?:been\s+)?accounted"
    r"|discrepanc|unreconciled|does\s+not\s+reconcile|remain(?:s|ing|der)?\b"
    r"|balance\s+of", re.IGNORECASE)
_COPAY = re.compile(r"co-?\s?pay", re.IGNORECASE)

_OWNER = (r"(?:the\s+insurer['’]?s?|insurer['’]?s|the\s+insurance\s+company['’]?s"
          r"|the\s+company['’]?s|your|their)")
_ATTRIBUTED = re.compile(
    rf"\b{_OWNER}(?:\s+own)?(?:\s+[\w-]+){{0,2}}?\s+(?:engine|trace)s?\b", re.IGNORECASE)
_NAMED = re.compile(r"\b(?:engine|trace)s?\b", re.IGNORECASE)

#: Sentence boundaries: a full stop, question or exclamation mark followed by
#: space, or a line break. "Rs." and decimals are not boundaries.
_SENTENCE = re.compile(r"(?<!\bRs)(?<!\bNo)[.!?](?=\s)|\n\s*\n|\n(?=\s*[-*\d])")


def _sentences(text: str) -> list[tuple[int, str]]:
    out, start = [], 0
    for m in _SENTENCE.finditer(text):
        out.append((start, text[start:m.end()]))
        start = m.end()
    out.append((start, text[start:]))
    return [(s, t) for s, t in out if t.strip()]


def check(text: str, sheet: FactSheet | None) -> list[factlock.Violation]:
    """Every sentence with one of the two faults (at most one finding per
    fault per sentence). Without a sheet only the engine check runs."""
    found: list[factlock.Violation] = []
    share = sheet.copay_share if sheet is not None else None
    remainder = sheet.unexplained_remainder if sheet is not None else None
    for _, sentence in _sentences(text):
        flat = " ".join(sentence.split())
        if share and _UNEXPLAINED.search(flat) and not _COPAY.search(flat):
            amounts = [Decimal(m.normalised) for m in factlock.extract(sentence)
                       if m.kind == "amount"]
            hit = [a for a in amounts
                   if a.quantize(Decimal("0.01")) == share
                   and not (remainder and a.quantize(Decimal("0.01")) == remainder)]
            if hit:
                found.append(factlock.Violation(
                    kind="copay_unexplained", raw=flat[:160], normalised=str(share),
                    reason=(f"Rs {share:,.2f} is the policyholder's own {sheet.copay_rate}% "
                            f"co-payment on the disputed deductions, which the policy does not "
                            f"pay; it is not unexplained. Say that the shortfall is the disputed "
                            f"deductions after the co-payment, or leave the figure out.")))
        m = _ATTRIBUTED.search(flat)
        if m:
            found.append(factlock.Violation(
                kind="engine_as_insurer", raw=m.group(0), normalised=m.group(0).lower(),
                reason=("the amount payable is this tool's calculation from the policy "
                        "wording; the insurer has never seen it. Do not attribute it to the "
                        "insurer and do not mention an engine or a trace: write 'on the "
                        "terms of the policy the amount payable is ...'.")))
        else:
            n = _NAMED.search(flat)
            if n:
                found.append(factlock.Violation(
                    kind="engine_named", raw=n.group(0), normalised=n.group(0).lower(),
                    reason=("the reader has never seen this tool's engine or trace; state "
                            "the figure as what the policy terms make payable, without "
                            "naming an engine or a trace.")))
    return found


#: The kinds this module adds, for analyses that separate them from the lock's.
KINDS = ("copay_unexplained", "engine_as_insurer", "engine_named")
