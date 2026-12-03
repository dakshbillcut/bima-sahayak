"""A1 — the policy explainer: POST /api/assistant/ask and /api/assistant/scenario.

``ask``: ``{"policy": {"doc_id" | "uin" | "spec"}, "question": str, "lang"?: "en"|"hi",
"today"?: YYYY-MM-DD}``. The reply is ``{"policy", "answer", "result", "disclaimer"}``. ``answer.text`` is the
reply. Every figure in it is in ``answer.facts`` and came from a tool in this
turn. ``answer.citations`` are clauses whose quoted words the document
contains, and ``answer.clauses`` are search results shown beneath. When
``answer.abstained`` is true, the policy says nothing we could find. A typed
scenario question that gives the bill, the days and the sum insured runs the
engine as ``scenario`` does (``answer.route`` "scenario", ``result`` the
engine's); one that does not is answered with every input named and the
"What would I pay?" form pointed to (``scenario_needs``). ``result`` is null
on every other route.

``scenario``: the same policy plus ``bill_total``, ``sum_insured``,
``days`` and an optional ``room_rate`` and ``today`` (the admission date,
YYYY-MM-DD; default the clock). It runs the engine through A2's estimate, at
the sum insured the user states. ``bill_total`` is the expected total bill,
room included (owner decision, 28 Nov 2026): the room is ``days`` x
``room_rate`` (or the assumed rate, which the answer names), the rest is
treatment, and the engine's bill is the total. A room of the whole bill or
more is not computed (``answer.route`` "scenario_needs", ``result`` null).
The older ``procedure_cost`` (treatment only, the room added on top, with an
optional ``city_tier``) is still accepted in place of ``bill_total``; send one.

Offline, the answer is the template (``source: "template"``). The model path
(``source: "model"``) is added in A1 step 3 and falls back to this.
"""
from __future__ import annotations

from ..assistant import explain, tools
from .adjudication import BadRequest, _dec
from .mypolicy import _date, _spec

MAX_QUESTION = 2_000

DISCLAIMER = ("Answers come from this policy's text as we parsed it, with the clause "
              "shown. Read the clause: the policy document and your schedule decide. "
              "This is not a recommendation by a licensed adviser.")


def _policy_info(spec) -> dict:
    return {"doc_id": spec.doc_id, "insurer": spec.insurer,
            "product_name": spec.product_name, "uin": spec.uin}


def _lang(payload: dict) -> str | None:
    lang = payload.get("lang")
    if lang in (None, "", "auto"):
        return None
    if lang not in ("en", "hi"):
        raise BadRequest("lang: 'en', 'hi' or 'auto'")
    return lang


def ask(payload: dict) -> dict:
    question = str(payload.get("question") or "").strip()
    if not question:
        raise BadRequest("question: type or say a question about the policy")
    if len(question) > MAX_QUESTION:
        raise BadRequest("question: keep it under 2,000 characters")
    if not payload.get("policy"):
        raise BadRequest("policy: send doc_id or uin of a policy in the library")
    spec = _spec(payload["policy"])
    today = _date(payload["today"], "today") if payload.get("today") else None
    a = explain.answer(spec, question, _lang(payload), today=today)
    return {"policy": _policy_info(spec), "answer": a.as_dict(), "result": a.result,
            "disclaimer": DISCLAIMER}


def scenario(payload: dict) -> dict:
    if not payload.get("policy"):
        raise BadRequest("policy: send doc_id or uin of a policy in the library")
    spec = _spec(payload["policy"])
    if payload.get("sum_insured") in (None, ""):
        raise BadRequest("sum_insured: your sum insured, from your policy schedule; "
                         "the policy wording does not state it")
    total, cost = payload.get("bill_total"), payload.get("procedure_cost")
    if total not in (None, "") and cost not in (None, ""):
        raise BadRequest("bill_total: send the total bill (room included) or the older "
                         "procedure_cost (treatment only), not both")
    if total in (None, "") and cost in (None, ""):
        raise BadRequest("bill_total: the expected total bill, room included, in rupees")
    try:
        days = int(payload.get("days", 4))
    except (TypeError, ValueError) as exc:
        raise BadRequest("days: a whole number between 1 and 60") from exc
    if not 1 <= days <= 60:
        raise BadRequest("days: a whole number between 1 and 60")
    room = payload.get("room_rate")
    # `today` dates the admission (default: the clock), as the advisor routes
    # take it; the fixtures pass it so a re-run does not rewrite them.
    today = _date(payload["today"], "today") if payload.get("today") else None
    bill = ({"bill_total": _dec(total, "bill_total")} if total not in (None, "") else
            {"procedure_cost": _dec(cost, "procedure_cost"),
             "city_tier": str(payload.get("city_tier") or "tier1")})
    result = tools.run_scenario(
        spec, sum_insured=_dec(payload["sum_insured"], "sum_insured"), days=days,
        room_rate=None if room in (None, "") else _dec(room, "room_rate"),
        admission_date=today, **bill)
    a = explain.scenario_answer(spec, result, _lang(payload) or "en")
    return {"policy": _policy_info(spec), "answer": a.as_dict(), "result": a.result,
            "disclaimer": DISCLAIMER}
