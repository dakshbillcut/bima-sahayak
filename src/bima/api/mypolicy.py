"""A2: "My policy" and the personalised pre-hospitalisation estimate.

Four endpoints. None of them stores anything: an uploaded schedule, wording or
hospital estimate is read in memory and the response says ``stored: false``
(November plan, section 1.2 rule 4). The browser holds the state between
calls and sends it back.

    POST /api/mypolicy/library             find a parsed policy by UIN or name
    POST /api/mypolicy/schedule            read a schedule into personal fields
    POST /api/mypolicy/hospital-estimate   read a written estimate into lines
    POST /api/mypolicy/estimate            the estimate, on the user's own policy
"""
from __future__ import annotations

import base64
import binascii
from datetime import date
from decimal import Decimal, InvalidOperation

from ..bills.lines import parse_bill_text
from ..personal import estimate as personal_estimate
from ..personal.policy import (
    Member,
    PersonalPolicy,
    Provided,
    from_user,
    load_spec,
    search_library,
)
from ..personal.schedule import pages_from_pdf, parse_schedule, to_personal
from ..schemas.policy_spec import PolicySpec
from .adjudication import BadRequest

MAX_UPLOAD_BYTES = 15 * 1024 * 1024

NOT_STORED = ("Read in memory for this request only. Nothing you uploaded or "
              "typed is saved on the server.")

MONEY_FIELDS = ("sum_insured", "cumulative_bonus", "deductible", "co_pay_pct",
                "room_limit_per_day", "claims_paid_this_year")
DATE_FIELDS = ("policy_start", "policy_end", "continuous_since")


def library(payload: dict) -> dict:
    query = str(payload.get("query") or "").strip()
    if len(query) < 2:
        raise BadRequest("query: at least two characters of a UIN, insurer or product name")
    hits = search_library(query, int(payload.get("limit") or 20))
    return {"results": hits, "count": len(hits),
            "note": ("These are the policy wordings parsed so far, not every "
                     "product on the market. If yours is missing, the "
                     "estimate cannot be made for it yet.")}


def _pages(payload: dict, what: str) -> list[str]:
    text = payload.get("text")
    if isinstance(text, str) and text.strip():
        return text.split("\f")
    raw = payload.get("pdf_base64")
    if raw:
        try:
            data = base64.b64decode(raw, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise BadRequest("pdf_base64: not valid base64") from exc
        if len(data) > MAX_UPLOAD_BYTES:
            raise BadRequest("pdf_base64: the file is larger than 15 MB")
        pages, reason = pages_from_pdf(data)
        if pages is None:
            raise BadRequest(f"pdf_base64: {reason}")
        return pages
    raise BadRequest(f"text: paste the {what}'s text, or send pdf_base64")


def schedule(payload: dict) -> dict:
    """What a schedule, renewal notice or e-card states, field by field."""
    res = parse_schedule(_pages(payload, "schedule"))
    fields = []
    for name, readings in res.readings.items():
        for r in readings:
            fields.append({"field": name, "value": _plain(r.value), "page": r.page,
                           "quote": r.quote, "conflict": name in res.conflicts})
    return {"fields": fields, "conflicts": {k: [_plain(v) for v in vs]
                                            for k, vs in res.conflicts.items()},
            "notes": res.notes, "stored": False, "privacy": NOT_STORED,
            "check": ("Read by pattern matching, not by a person. Check each "
                      "value against the line it was read from before using it.")}


def hospital_estimate(payload: dict) -> dict:
    """The hospital's written estimate as lines for the user to confirm."""
    pages = _pages(payload, "hospital estimate")
    body = parse_bill_text("\n".join(pages)).as_dict()
    if not body["lines"]:
        raise BadRequest("text: no line ending in an amount was found")
    return {**body, "stored": False, "privacy": NOT_STORED}


def _plain(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return [x.model_dump() if hasattr(x, "model_dump") else _plain(x) for x in v]
    return v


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


def _spec(policy: dict) -> PolicySpec:
    if policy.get("spec"):
        try:
            return PolicySpec.model_validate(policy["spec"])
        except ValueError as exc:
            raise BadRequest(f"policy.spec: not a valid PolicySpec ({exc})") from exc
    key = str(policy.get("doc_id") or policy.get("uin") or "").strip()
    if not key:
        raise BadRequest("policy: send doc_id or uin of a policy in the library")
    spec = load_spec(key)
    if spec is None:
        raise BadRequest(f"policy: {key!r} is not in the parsed library; "
                         f"search with /api/mypolicy/library")
    return spec


def build_personal(payload: dict) -> tuple[PersonalPolicy, dict]:
    """The PersonalPolicy for a request: schedule first, then what the user
    typed, which wins because the user has seen the schedule reading."""
    spec = _spec(payload.get("policy") or {})
    schedule_info = {"conflicts": {}, "notes": []}
    if payload.get("schedule_text") or payload.get("schedule_pdf_base64"):
        res = parse_schedule(_pages(
            {"text": payload.get("schedule_text"),
             "pdf_base64": payload.get("schedule_pdf_base64")}, "schedule"))
        pp = to_personal(spec, res)
        schedule_info = {"conflicts": {k: [_plain(v) for v in vs]
                                       for k, vs in res.conflicts.items()},
                         "notes": res.notes}
    else:
        pp = PersonalPolicy(spec=spec)

    told = payload.get("personal") or {}
    if not isinstance(told, dict):
        raise BadRequest("personal: expected an object")
    for name in MONEY_FIELDS:
        if told.get(name) not in (None, ""):
            setattr(pp, name, from_user(_decimal(told[name], f"personal.{name}")))
    if pp.co_pay_pct.given and pp.co_pay_pct.value > 100:
        raise BadRequest("personal.co_pay_pct: a co-pay above 100% is not a policy")
    for name in DATE_FIELDS:
        if told.get(name) not in (None, ""):
            setattr(pp, name, from_user(_date(told[name], f"personal.{name}")))
    if "declared_conditions" in told and told["declared_conditions"] is not None:
        conditions = told["declared_conditions"]
        if not isinstance(conditions, list):
            raise BadRequest("personal.declared_conditions: expected a list")
        pp.declared_conditions = from_user([str(c).strip() for c in conditions
                                            if str(c).strip()])
    if isinstance(told.get("members"), list):
        try:
            pp.members = from_user([Member(**m) for m in told["members"]])
        except (TypeError, ValueError) as exc:
            raise BadRequest(f"personal.members: {exc}") from exc
    if told.get("maternity_benefit") is not None:
        pp.maternity_benefit = Provided(value=bool(told["maternity_benefit"]),
                                        source="user")
    for name in ("policy_number", "room_category"):
        if told.get(name):
            setattr(pp, name, from_user(str(told[name]).strip()))
    return pp, schedule_info


def build_admission(a: dict, pp: PersonalPolicy) -> personal_estimate.Admission:
    if not isinstance(a, dict) or not a.get("date"):
        raise BadRequest("admission.date: the planned admission date is required")
    days = a.get("days", 4)
    if not isinstance(days, int) or isinstance(days, bool):
        raise BadRequest("admission.days: a whole number between 1 and 60")
    lines = a.get("lines")
    if lines is not None and (not isinstance(lines, list)
                              or not all(isinstance(x, dict) for x in lines)):
        raise BadRequest("admission.lines: expected a list of confirmed lines")
    rates = None
    if a.get("room_rates"):
        try:
            rates = tuple((str(r["label"]), _decimal(r["rate"], "admission.room_rates.rate"))
                          for r in a["room_rates"])
        except (KeyError, TypeError) as exc:
            raise BadRequest("admission.room_rates: each needs label and rate") from exc
    age = a.get("member_age")
    picked = None
    if a.get("procedure_source") or a.get("procedure_code"):
        from .estimate import find_procedure
        picked = find_procedure(a.get("procedure_source"), a.get("procedure_code"),
                                a.get("procedure_name"))
        if picked is None:
            raise BadRequest("admission.procedure_source: that procedure is not in "
                             "the published schedules; search with /api/procedures")
    cost = (_decimal(a["procedure_cost"], "admission.procedure_cost")
            if a.get("procedure_cost") not in (None, "") else
            picked.cost if picked is not None else None)
    exceptions = ["Excl18"] if (pp.maternity_benefit.given
                                and pp.maternity_benefit.value) else []
    return personal_estimate.Admission(
        admission_date=_date(a["date"], "admission.date"),
        procedure_name=str(a.get("procedure_name") or "Planned procedure").strip(),
        procedure_cost=cost, procedure=picked,
        lines=tuple(lines) if lines else None,
        city_tier=str(a.get("city_tier") or "tier1").lower(),
        days=days, room_rates=rates,
        network=a.get("network") if isinstance(a.get("network"), bool) else None,
        member_age=int(age) if isinstance(age, int) and not isinstance(age, bool) else None,
        for_declared_condition=(a.get("for_declared_condition")
                                if isinstance(a.get("for_declared_condition"), bool)
                                else None),
        is_accident=bool(a.get("is_accident")),
        exclusion_exceptions=tuple(exceptions))


def estimate(payload: dict) -> dict:
    """The estimate on the user's own policy, with sources and assumptions."""
    pp, schedule_info = build_personal(payload)
    adm = build_admission(payload.get("admission") or {}, pp)
    try:
        body = personal_estimate.estimate(pp, adm)
    except personal_estimate.NeedInput as exc:
        raise BadRequest(str(exc)) from exc
    return {**body, "schedule": schedule_info, "stored": False,
            "privacy": NOT_STORED}


def _step(option: dict, rule: str) -> float:
    return next((s["amount"] for s in option["steps"] if s["rule"] == rule), 0.0)


def _clause(option: dict, rule: str) -> str | None:
    return next((s["clause_id"] for s in option["steps"] if s["rule"] == rule), None)


def wording(payload: dict) -> dict:
    """Parse the user's own policy wording, in memory, with Track B's parser.

    For a policy that is not in the library. The parsed spec is returned to
    the browser, which sends it back as ``policy.spec``; the server keeps
    nothing. Needs ``pymupdf``; without it the response says so and the user
    picks from the library instead.
    """
    raw = payload.get("pdf_base64")
    if not raw:
        raise BadRequest("pdf_base64: the policy wording as a PDF is required")
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequest("pdf_base64: not valid base64") from exc
    if len(data) > MAX_UPLOAD_BYTES:
        raise BadRequest("pdf_base64: the file is larger than 15 MB")
    try:
        import pymupdf
    except ImportError:
        return {"available": False, "stored": False,
                "reason": ("reading a policy wording needs the pymupdf package, "
                           "which is not installed on this machine. Pick your "
                           "policy from the library by UIN or name instead.")}
    import hashlib
    from pathlib import Path

    from ..parsing.wording_spec import Document, build_spec
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
        pages = [doc[i].get_text("text") for i in range(min(doc.page_count, 150))]
        doc.close()
    except Exception as exc:                                      # noqa: BLE001
        raise BadRequest(
            f"pdf_base64: could not be read as a PDF ({type(exc).__name__})") from exc
    if not any(p.strip() for p in pages):
        raise BadRequest("pdf_base64: the PDF has no text layer (it is a scan)")
    document = Document(path=Path("uploaded-wording.pdf"),
                        doc_id=hashlib.sha256(data).hexdigest()[:16], pages=pages)
    result = build_spec(document,
                        insurer=str(payload.get("insurer") or "your insurer"),
                        product_name=payload.get("product_name") or None)
    if result.spec is None:
        return {"available": False, "stored": False, "privacy": NOT_STORED,
                "reason": result.failure or "the document could not be parsed"}
    return {"available": True, "stored": False, "privacy": NOT_STORED,
            "spec": result.spec.model_dump(mode="json"),
            "fields_found": result.fields_found, "notes": result.notes,
            "check": ("Parsed by rules, at a measured field precision of 0.92 "
                      "[0.81, 0.97] on the library's wordings "
                      "(reports/V1_step1_parse.md). Check what was found.")}


def preauth(payload: dict) -> dict:
    """W2's pre-authorisation pack, on the user's own policy (A2 hand-off).

    Same form, checklist and Part D note as ``/api/preauth``. The expected
    amount and the flags come from the personalised estimate at the room the
    user intends to take, so this pack and the "My policy" screen cannot
    disagree.
    """
    from .preauth import Flag, Pack, build_checklist, build_form

    pp, schedule_info = build_personal(payload)
    a = dict(payload.get("admission") or {})
    rate = a.get("room_rate_per_day")
    if rate in (None, ""):
        raise BadRequest("admission.room_rate_per_day is required")
    room_type = str(a.get("room_type") or "Room as chosen")
    a["room_rates"] = [{"label": room_type, "rate": rate}]
    adm = build_admission(a, pp)
    try:
        est = personal_estimate.estimate(pp, adm)
    except personal_estimate.NeedInput as exc:
        raise BadRequest(str(exc)) from exc
    option = est["options"][0]

    policy_for_form = {
        "insurer": pp.spec.insurer,
        "policy_number": pp.policy_number.value if pp.policy_number.given else "",
        "policy_inception": pp.inception.isoformat() if pp.inception else None,
    }
    patient = payload.get("patient") or {}
    flags = [Flag(f["severity"], f["title"], f["detail"], f["clause_id"])
             for f in est["flags"]]
    eligible = est["eligible_room_per_day"]
    if eligible and option["room_rate_per_day"] > eligible:
        flags.insert(0, Flag(
            "stop",
            f"The room you have chosen is above your entitlement by "
            f"Rs {option['room_rate_per_day'] - eligible:,.0f} per day",
            (f"Your policy entitles you to Rs {eligible:,.0f} per day. "
             + (f"The room excess is Rs {_step(option, 'room_rent_cap'):,.0f}, "
                f"and the proportionate deduction clause removes a further "
                f"Rs {_step(option, 'room_rent_proportionate'):,.0f} from the "
                f"associated charges. "
                if _step(option, "room_rent_proportionate") else
                f"The room excess of Rs {_step(option, 'room_rent_cap'):,.0f} "
                f"is yours to pay. ")
             + "Ask the desk for a room at or below your entitlement."),
            _clause(option, "room_rent_cap")))
    if adm.for_declared_condition:
        flags.append(Flag(
            "stop", "Declare the pre-existing condition on the form",
            ("Part C has a mandatory past-history section. Non-disclosure is "
             "the commonest ground of repudiation in the Ombudsman awards we "
             "have. Declaring a condition may get the claim reduced; hiding "
             "one gets it repudiated and can void the policy."), "Excl01"))
    flags.append(Flag(
        "info", "Ask for your copy of the authorisation letter (Part D)",
        ("The same IRDAI circular requires the insurer or TPA to notify the "
         "hospital of the authorised amount in Part D, and to copy it to you "
         "at the same time. Most people are never given it. Ask.")))

    pack = Pack(
        fields=build_form(policy_for_form, patient,
                          {**a, "days": adm.days, "room_type": room_type}),
        flags=flags,
        checklist=build_checklist(policy_for_form, a),
        expected={
            "bill": option["bill"], "policy_pays": option["policy_pays"],
            "you_pay": option["you_pay"], "steps": option["steps"],
            "room_rate_per_day": option["room_rate_per_day"],
            "eligible_room_per_day": eligible, "days": adm.days,
            "assumptions": [
                f"{r['question']} Not given, so we used: {r['assumed']}. "
                f"If instead {r['alternative']}, you would pay "
                f"Rs {r['you_pay_alternative']:,.0f} rather than "
                f"Rs {r['you_pay_assumed']:,.0f}."
                for r in est["assumptions"]],
            "disclaimer": (
                "An estimate of what your policy's clauses would allow, not an "
                "authorisation. Only the insurer or TPA can authorise a "
                "cashless amount, and they will state it in Part D."),
        })
    return {**pack.as_dict(), "personal_fields": est["fields"],
            "procedure": est["admission"]["procedure"],
            "bill_source": est["admission"]["bill_source"],
            "sum_insured": est["sum_insured"], "gate": option["gate"],
            "schedule": schedule_info, "stored": False, "privacy": NOT_STORED}
