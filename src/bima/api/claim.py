"""A4: the claim understander and writer, from the hospital bill.

    POST /api/claim/bill         read the final bill into lines to confirm
    POST /api/claim/settlement   read the insurer's letter into deductions to confirm
    POST /api/claim/audit        what the policy should pay, and which deductions hold
    POST /api/claim/pack         the claim form, checklist and cover letter
                                 (the form's source and its cautions are in
                                 ``bima.claims.writer``)

**Confirmation is enforced, not suggested.** ``/audit`` and ``/pack`` refuse a
bill unless the request says ``bill.confirmed: true``, and a settlement unless
``settlement.confirmed: true``. The reading endpoints return drafts; the user
checks and edits them; only then does the engine see them (November plan,
section 1.2 rule 4).

Nothing uploaded is stored. Every response says ``stored: false``.
"""
from __future__ import annotations

import base64
import binascii
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from ..bills.lines import BillLine, BillParse, parse_bill_text
from ..bills.reader import read_document
from ..claims import audit as claim_audit
from ..claims import writer as claim_writer
from ..claims.settlement import (
    ClaimNumber,
    InsurerDeduction,
    Settlement,
    categorise,
    parse_settlement_text,
)
from .adjudication import BadRequest
from .mypolicy import MAX_UPLOAD_BYTES, NOT_STORED, build_personal

SYNTHETIC_ONLY = (
    "Bill reading has been measured on synthetic bills only. A real bill has "
    "layouts, stamps and handwriting it has not seen: check every line.")


def _read(payload: dict, what: str, purpose: str):
    data = None
    raw = payload.get("file_base64") or payload.get("pdf_base64")
    if raw:
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequest("file_base64: not valid base64") from exc
        if len(data) > MAX_UPLOAD_BYTES:
            raise BadRequest("file_base64: the file is larger than 15 MB")
    text = payload.get("text") if isinstance(payload.get("text"), str) else None
    reading = read_document(text=text, data=data, purpose=purpose,
                            local_only=bool(payload.get("local_only")))
    if not reading.ok:
        why = (f" (the image reader was not used: {reading.fallback_reason})"
               if reading.fallback_reason else "")
        raise BadRequest(f"{what}: {reading.reason}{why}")
    return reading


def bill(payload: dict) -> dict:
    """The final bill as draft lines, with reconciliation.

    An image goes to the default image reader when it can; ``reading.reader``
    says which reader was used and ``reading.fallback_reason`` why not the
    default. ``local_only: true`` keeps the image on this machine.
    """
    reading = _read(payload, "bill", "bill")
    if reading.lines is not None:
        parsed = BillParse(
            lines=[BillLine(ln["description"], ln["head"], Decimal(str(ln["amount"])),
                            source_line=i + 1) for i, ln in enumerate(reading.lines)],
            printed_total=reading.printed_total)
    else:
        parsed = parse_bill_text(reading.text.replace("\f", "\n"))
    if not parsed.lines:
        raise BadRequest("bill: no line ending in an amount was found")
    return {**parsed.as_dict(), "reading": reading.as_dict(),
            "confirmed": False, "stored": False, "privacy": NOT_STORED,
            "check": SYNTHETIC_ONLY}


def settlement(payload: dict) -> dict:
    """The insurer's settlement letter or deduction sheet as draft deductions."""
    reading = _read(payload, "settlement", "letter")
    parsed = parse_settlement_text(reading.text.replace("\f", "\n"))
    if not parsed.deductions and parsed.paid is None and not parsed.repudiated:
        raise BadRequest("settlement: no deduction, paid amount or rejection "
                         "was found in the text")
    return {**parsed.as_dict(), "reading": reading.as_dict(),
            "confirmed": False, "stored": False, "privacy": NOT_STORED}


def _decimal(value, field: str) -> Decimal:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: {value!r} is not a number") from exc
    if not d.is_finite() or d < 0:
        raise BadRequest(f"{field}: must be zero or more")
    return d


def _date(value, field: str) -> date:
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError) as exc:
        raise BadRequest(f"{field}: expected YYYY-MM-DD, got {value!r}") from exc


def build_bill(b: dict) -> claim_audit.Bill:
    if not isinstance(b, dict) or not b:
        raise BadRequest("bill: the confirmed bill is required")
    if b.get("confirmed") is not True:
        raise BadRequest(
            "bill.confirmed: check the lines that were read against the paper "
            "bill, correct them, and send confirmed: true. Nothing is computed "
            "on unconfirmed lines.")
    lines = b.get("lines")
    if not isinstance(lines, list) or not all(isinstance(x, dict) for x in lines):
        raise BadRequest("bill.lines: expected a list of lines")
    age = b.get("member_age")
    days = b.get("room_days")
    icu_days = b.get("icu_days")
    if icu_days not in (None, "") and (not isinstance(icu_days, int) or isinstance(icu_days, bool)
                                       or not 1 <= icu_days <= 365):
        raise BadRequest("bill.icu_days: a whole number of ICU days, 1 or more")
    return claim_audit.Bill(
        lines=tuple(lines),
        admission_date=_date(b.get("admission_date"), "bill.admission_date"),
        discharge_date=_date(b.get("discharge_date"), "bill.discharge_date"),
        diagnosis=str(b.get("diagnosis") or "Hospitalisation").strip(),
        room_rate_per_day=(_decimal(b["room_rate_per_day"], "bill.room_rate_per_day")
                           if b.get("room_rate_per_day") not in (None, "") else None),
        room_days=int(days) if isinstance(days, int) and not isinstance(days, bool) else None,
        icu_rate_per_day=(_decimal(b["icu_rate_per_day"], "bill.icu_rate_per_day")
                          if b.get("icu_rate_per_day") not in (None, "") else None),
        icu_days=icu_days if icu_days not in (None, "") else None,
        member_age=int(age) if isinstance(age, int) and not isinstance(age, bool) else None,
        for_declared_condition=(b.get("for_declared_condition")
                                if isinstance(b.get("for_declared_condition"), bool)
                                else None),
        is_accident=bool(b.get("is_accident")),
        asserted_exclusions=tuple(str(x) for x in b.get("asserted_exclusions") or ()),
        exclusion_exceptions=tuple(str(x) for x in b.get("exclusion_exceptions") or ()))


#: What a claim number may contain once the user has confirmed or typed it.
_CLAIM_NO_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/\-_. ]{0,39}$")


def _claim_number(raw) -> ClaimNumber:
    """The confirmed claim number: the reader's dict sent back, or a string
    the user typed. Absent or blank is "not found", and the letter leaves a
    blank for it; nothing is ever made up."""
    value = raw.get("value") if isinstance(raw, dict) else raw
    if value in (None, ""):
        return ClaimNumber("not_found")
    value = str(value).strip()
    if not _CLAIM_NO_OK.match(value):
        raise BadRequest(
            "settlement.claim_number: up to 40 letters, digits, spaces and "
            f"/ - _ . (as printed on the letter), got {value!r}")
    return ClaimNumber("given", value, None, (value,))


def build_settlement(s: dict | None) -> Settlement | None:
    if not s:
        return None
    if not isinstance(s, dict):
        raise BadRequest("settlement: expected an object")
    if s.get("confirmed") is not True:
        raise BadRequest(
            "settlement.confirmed: check the deductions that were read against "
            "the insurer's letter and send confirmed: true.")
    out = Settlement(
        claimed=_decimal(s["claimed"], "settlement.claimed")
        if s.get("claimed") not in (None, "") else None,
        paid=_decimal(s["paid"], "settlement.paid")
        if s.get("paid") not in (None, "") else None,
        total_deducted=_decimal(s["total_deducted"], "settlement.total_deducted")
        if s.get("total_deducted") not in (None, "") else None,
        repudiated=bool(s.get("repudiated")),
        repudiation_text=str(s.get("repudiation_text") or ""),
        claim_number=_claim_number(s.get("claim_number")))
    for i, d in enumerate(s.get("deductions") or []):
        if not isinstance(d, dict):
            raise BadRequest(f"settlement.deductions[{i}]: expected an object")
        desc = str(d.get("description") or "").strip()
        if not desc:
            raise BadRequest(f"settlement.deductions[{i}].description: must not be empty")
        reason = str(d.get("reason") or "")
        # The category is always worked out here from the words, never taken
        # from the request: it decides what the deduction is compared with.
        out.deductions.append(InsurerDeduction(
            desc, _decimal(d.get("amount"), f"settlement.deductions[{i}].amount"),
            categorise(f"{desc} {reason}"), reason, i))
    if out.repudiated and out.paid is None:
        out.paid = Decimal(0)
    if out.paid is None and not out.repudiated:
        raise BadRequest("settlement.paid: the amount the insurer paid is required")
    return out


def audit(payload: dict) -> dict:
    """What the policy should pay, line by line, and the insurer compared."""
    pp, schedule_info = build_personal(payload)
    the_bill = build_bill(payload.get("bill") or {})
    the_settlement = build_settlement(payload.get("settlement"))
    try:
        body = claim_audit.audit(pp, the_bill, the_settlement)
    except claim_audit.NeedInput as exc:
        raise BadRequest(str(exc)) from exc
    return {**body, "schedule": schedule_info, "stored": False,
            "privacy": NOT_STORED, "check": SYNTHETIC_ONLY}


def pack(payload: dict) -> dict:
    """The reimbursement claim form (IRDAI Part A), a checklist and a cover letter.

    Same request as ``/api/claim/audit``, plus ``who`` (policyholder, patient
    and hospital details the user chooses to give) and ``documents_held``.
    Nothing is guessed: a field with no source is returned blank and marked.
    """
    pp, _ = build_personal(payload)
    the_bill = build_bill(payload.get("bill") or {})
    the_settlement = build_settlement(payload.get("settlement"))
    who = payload.get("who") or {}
    if not isinstance(who, dict):
        raise BadRequest("who: expected an object")
    for key in ("pre_hospitalisation", "post_hospitalisation"):
        if who.get(key) not in (None, ""):
            who[key] = float(_decimal(who[key], f"who.{key}"))
        else:
            who[key] = None
    held = payload.get("documents_held") or []
    if not isinstance(held, list):
        raise BadRequest("documents_held: expected a list of document names")
    today = (_date(payload["today"], "today") if payload.get("today")
             else date.today())
    try:
        body = claim_audit.audit(pp, the_bill, the_settlement)
    except claim_audit.NeedInput as exc:
        raise BadRequest(str(exc)) from exc
    return {**claim_writer.build_pack(pp, the_bill, body, who,
                                      [str(h) for h in held], today),
            "stored": False, "privacy": NOT_STORED}
