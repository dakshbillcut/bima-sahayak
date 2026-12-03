"""The model path of a turn: a tool loop, the fact lock, one regeneration, the template.

The model sees the user's message, the profile as it stands and the tools
below. It may correct the profile (``update_profile``) and call the advisor
and explainer tools; their results are the only figures its reply may state.
The reply is checked by ``conversation.lock``; a failure is sent back once
with the violations listed, and a second failure returns the template reply
(``fell_back``). With no model reachable and the request not cached, the
template reply is returned with the reason (``fallback_reason``).
"""
from __future__ import annotations

import json
from datetime import date

from ..advisor import report as rp
from ..household.profile import CRITERIA, NeedsProfile, ProfileError
from . import conversation as conv
from . import explain, guard, slots, tools
from . import scenario as scn
from .lock import Facts, _section
from .model import NOTES, ModelClient, ModelUnavailable, text_of, tool_uses

MAX_ROUNDS = 5
#: The line the screen shows when the model's reply failed the fact check twice.
LOCK_NOTE = ("The AI model's reply did not pass the fact check, so this is the template "
             "answer; every figure is the same.")
HISTORY_TURNS = 6

SYSTEM = """You are the assistant in Bima Sahayak, a tool that helps people in India \
understand and compare health insurance policies. You help in two ways: you build the \
household's needs profile and explain the fit report of policies, and you answer \
questions about one policy's wording.

Rules you must follow in every reply:
1. Every rupee amount, date, waiting period, percentage, clause or section number and \
UIN you write must appear in a tool result from this turn, or in the user's own words. \
Never compute, estimate, round differently or invent a figure. A fact checker rejects \
any reply that breaks this rule.
2. You do not recommend. Never call a policy best, ideal or right for the user, and \
never tell them to buy one. Policies are listed in the order of the criterion the user \
picked; say "first in your chosen order", not "best".
3. When you describe the fit report, end with this notice (in the reply's language): \
"This compares policies on your answers. It is not a recommendation by a licensed \
adviser. We take no commission and link only to insurers' own pages."
4. If something needed is missing from the profile, ask for one thing at a time. \
Record what the user tells you with update_profile (members as the full list). This \
is for the profile only, not for a question about what a bill would cost (rule 8).
5. Facts the policy does not state are "not stated: confirm on the insurer's page". \
Never say a policy is eligible unless the tool says "eligible".
6. Reply in the language given (en: English, hi: Hindi in Devanagari), plainly, in at \
most 120 words.
7. When the profile is complete (the members and the sum insured are given: the \
message says "Missing from the profile: nothing", or update_profile returns an empty \
"missing"), call get_fit_report in this turn and summarise it first: how many policies \
are listed, the first ones in the user's chosen order with what the household would \
pay, and what is not stated. Only after that summary may you ask one optional \
question (such as the room rate or the price level). Do not reply to a complete \
profile without calling get_fit_report.
8. A question about what the user or the policy would pay on a bill (a scenario: \
"what would I pay for a 4-day stay?") about the selected policy: call ask_policy with \
the user's question as asked. When the question gives the bill, the days and the sum \
insured, ask_policy runs the engine; state its figures only. The bill the user types is \
the total, room included: ask_policy splits it into the room and the rest. When \
ask_policy returns "needs", do not ask for the inputs one at a time: say it cannot be \
worked out here, name all four inputs (the expected bill, the total with the room \
included; the number of days, the room rent per day and the sum insured from the policy \
schedule) and point to the "What would I pay?" form. If it says the room comes to more \
than the bill, say so and ask the user to check the bill, the days and the room rent, \
with no figure. Never work out a payout, a share or a total yourself."""

_MEMBER = {"type": "object", "properties": {
    "age": {"type": "integer", "minimum": 0, "maximum": 120},
    "age_days": {"type": "integer", "minimum": 0,
                 "description": "a baby's age in days, only if the user says it"},
    "sex": {"type": "string", "enum": ["male", "female"]},
    "relation": {"type": "string"}}, "required": ["age"]}

TOOLS: list[dict] = [
    {"name": "update_profile",
     "description": "Record what the user said about the household. Send only the slots "
                    "the user stated or corrected; members is always the full list.",
     "input_schema": {"type": "object", "properties": {
         "members": {"type": "array", "items": _MEMBER},
         "sum_insured": {"type": "number", "description": "rupees"},
         "room_rate": {"type": "number", "description": "rupees per day"},
         "price_level": {"type": "number",
                         "description": "multiple of the CGHS government rate, 0.5 to 10"},
         "plans_child": {"type": "boolean"},
         "planned_delivery": {"type": "string", "description": "YYYY-MM-DD"},
         "requires_restoration": {"type": "boolean"},
         "criterion": {"type": "string", "enum": list(CRITERIA)},
         "sector": {"type": "string", "enum": ["urban", "rural"]}}}},
    {"name": "get_fit_report",
     "description": "The policies that fit the profile, in the order of the user's "
                    "criterion: the first five, with out-of-pocket on the household's "
                    "basket of likely claims, counts and assumptions. Needs members and "
                    "sum_insured.", "input_schema": {"type": "object", "properties": {}}},
    {"name": "get_policy_details",
     "description": "One policy from the fit report: each basket claim's bill and "
                    "out-of-pocket with the clause behind every deduction, its eligibility "
                    "conditions, terms to watch, PED waiting period, premium and porting.",
     "input_schema": {"type": "object", "properties": {"doc_id": {"type": "string"}},
                      "required": ["doc_id"]}},
    {"name": "ask_policy",
     "description": "Answer a question about one policy's wording, with the clause. Uses "
                    "the selected policy when doc_id is omitted.",
     "input_schema": {"type": "object", "properties": {
         "question": {"type": "string"}, "doc_id": {"type": "string"}},
         "required": ["question"]}},
    {"name": "define_term",
     "description": "IRDAI's standard definition of an insurance term.",
     "input_schema": {"type": "object", "properties": {"term": {"type": "string"}},
                      "required": ["term"]}},
]


class _Turn:
    """The tools' state within one turn."""

    def __init__(self, profile: NeedsProfile, spec, today: date,
                 user_texts: list[str] | None = None):
        self.profile, self.spec, self.today = profile, spec, today
        #: The user's own messages (earlier turns and this one): the words a
        #: member's sex may be read from.
        self.user_texts = list(user_texts or [])
        self.facts = Facts()
        self.calls: list[dict] = []
        #: The clauses the tools returned this turn (the evidence panel, 3 Dec).
        self.citations: list[dict] = []
        self.summary_used = False
        self._reports: dict[str, dict] = {}

    def report(self) -> dict:
        key = json.dumps(self.profile.as_dict(), sort_keys=True, default=str)
        if key not in self._reports:
            self._reports[key] = rp.fit_report(self.profile, today=self.today)
        return self._reports[key]

    def run(self, name: str, args: dict) -> dict:
        if name == "update_profile":
            p = self.profile
            for slot, value in args.items():
                if slot not in NeedsProfile.model_fields:
                    raise ProfileError(f"{slot}: not a profile slot")
                if slot == "members" and isinstance(value, list) and all(
                        isinstance(m, dict) for m in value):
                    # A sex the model left out but the user's own words give
                    # (a relation word, Hindi agreement), never over a given
                    # one (28 Nov, after the A1 v2 test).
                    old = [m.model_dump() for m in (p.members.value or [])]
                    value, frags = slots.fill_sex(value, self.user_texts, old)
                    p = conv._set(p, slot, value, "chat",
                                  note=slots.sex_note(p.members.note, frags, value))
                    continue
                p = conv._set(p, slot, value, "chat")
            self.profile = p
            self.facts = self.facts | conv.profile_facts(p)
            return {"profile": p.as_dict(), "missing": p.missing(),
                    "next_question": p.next_question()}
        if name == "get_fit_report":
            s = conv.fit_summary(self.report())
            self.summary_used = True
            self.facts = self.facts | conv.result_facts(s)
            return s
        if name == "get_policy_details":
            r = self.report()
            if not r.get("ready"):
                return {"error": "the profile is missing " + ", ".join(r["missing"])}
            entry = next((e for e in r["policies"] + r["not_eligible"]
                          if e["doc_id"] == args.get("doc_id")), None)
            if entry is None:
                return {"error": "no policy with that doc_id in the fit report"}
            out = _details(entry)
            self.facts = self.facts | conv.result_facts(out)
            for c in out["claims"]:
                for d in c["deductions"]:
                    if d.get("clause_id") or d.get("page"):
                        self._cite({"doc_id": out["doc_id"], "product_name": out["product"],
                                    "clause_id": d.get("clause_id"), "section": None,
                                    "page": d.get("page"), "quote": d.get("label")})
            return out
        if name == "ask_policy":
            spec = self.spec
            if args.get("doc_id"):
                from ..personal.policy import load_spec
                spec = load_spec(str(args["doc_id"]))
            if spec is None:
                return {"error": "no policy selected; ask the user which policy"}
            a = explain.answer(spec, str(args.get("question") or ""), today=self.today)
            out = {"text": a.text, "abstained": a.abstained, "route": a.route,
                   "citations": [{"section": c.get("section"), "page": c.get("page"),
                                  "quote": (c.get("quote") or "")[:400]}
                                 for c in a.citations[:3]]}
            if a.route == "scenario_needs":
                # Rule 8: every input named, the form pointed to (28 Nov).
                lang = a.lang if a.lang in scn.NAMES else "en"
                out["needs"] = scn.names(a.needs, lang) or scn.names(list(scn.INPUTS), lang)
                out["all_inputs"] = scn.names(list(scn.INPUTS), lang)
                out["form"] = scn.FORM
            # The reply may restate what a quoted clause says: every figure in
            # the quotes passed to the model (as passed, truncated) is allowed,
            # and each quote's section number (28 Nov, after A1 step 5).
            self.facts = self.facts | a.facts
            for c in a.citations[:3]:
                self._cite({"doc_id": spec.doc_id, "product_name": spec.product_name,
                            "clause_id": c.get("clause_id"), "section": c.get("section"),
                            "page": c.get("page"), "quote": c.get("quote")})
            for c in out["citations"]:
                self.facts = self.facts | conv.text_facts(c["quote"])
                if c["section"]:
                    self.facts.sections.add(_section(str(c["section"])))
            return out
        if name == "define_term":
            r = tools.define(str(args.get("term") or ""))
            self.facts = self.facts | r.facts
            for c in r.citations:
                self._cite(c)
            return r.data
        return {"error": f"unknown tool {name}"}


    def _cite(self, c: dict) -> None:
        key = (c.get("doc_id"), c.get("clause_id"), c.get("page"), c.get("quote"))
        if not any((x.get("doc_id"), x.get("clause_id"), x.get("page"), x.get("quote")) == key
                   for x in self.citations):
            self.citations.append(c)


def _details(e: dict) -> dict:
    return {"doc_id": e["doc_id"], "product": e["product"], "insurer": e["insurer"],
            "position": e.get("position"), "eligibility": e["eligibility"],
            "claims": [{"name": c["name"], "member_index": c["member_index"],
                        "bill": c["bill"], "you_pay": c["you_pay"],
                        "grounds": c["grounds"],
                        "deductions": [{"label": s["label"], "amount": s["amount"],
                                        "clause_id": s["clause_id"], "page": s["page"]}
                                       for s in c["steps"]]} for c in e["claims"]],
            "total_you_pay": e["total_you_pay"],
            "expected_you_pay_per_year": e["expected_you_pay_per_year"],
            "premium": e["premium"],
            "terms_to_watch": [{k: t[k] for k in ("label", "display", "reason", "page")}
                               for t in e["terms_to_watch"]],
            "ped_waiting_period": e["ped_waiting_period"], "porting": e["porting"],
            "tradeoff": e.get("tradeoff")}


def _user_content(message: str, lang: str, profile: NeedsProfile, spec,
                  intent: str = "profile") -> str:
    """The turn as the model sees it. On an advisor turn it also says what the
    profile still lacks, or that it is complete and the fit report is due
    (28 Nov, after A1 step 5 P5); an explainer turn is about the policy only."""
    pol = (f"{spec.doc_id} ({spec.product_name})" if spec is not None else "none")
    missing = profile.missing()
    state = (_scenario_note(message) if intent == "explain" else
             f"\n[Missing from the profile: {', '.join(missing)}]" if missing else
             "\n[Missing from the profile: nothing; the profile is complete, so call "
             "get_fit_report and summarise it]")
    return (f"{message}\n\n[Profile as shown to the user: "
            f"{json.dumps(profile.as_dict(), ensure_ascii=False, sort_keys=True, default=str)}]"
            f"{state}\n[Reply language: {lang}] [Selected policy: {pol}]")


def _scenario_note(message: str) -> str:
    """Rule 8's reminder on an explainer turn that asks what a bill would cost
    (28 Nov, after the A1 v2 test's P7: the model asked for one input at a
    time). Which inputs the question gives is read by code, not the model."""
    if not scn.is_scenario(message):
        return ""
    got = scn.read_inputs(message)
    if got.ready():
        return ("\n[Scenario question: the bill, the days and the sum insured are in it; "
                "call ask_policy with it, which runs the engine, and state only its figures]")
    return ("\n[Scenario question: the engine still needs "
            + scn.join(scn.names(got.missing(), "en"), "en")
            + "; call ask_policy with it, then name all four inputs (the expected total bill, "
              "room included; the "
              'number of days, the room rent per day, your sum insured) and point to the '
              '"What would I pay?" form; do not ask for them one at a time]')


def _history(history: list[dict]) -> list[dict]:
    """Earlier turns as plain text, user first, alternating."""
    out: list[dict] = []
    for h in history[-HISTORY_TURNS:]:
        role = h.get("role")
        text = str(h.get("text") or "").strip()
        if role not in ("user", "assistant") or not text:
            continue
        if not out and role != "user":
            continue
        if out and out[-1]["role"] == role:
            out[-1]["content"] += "\n" + text
        else:
            out.append({"role": role, "content": text})
    if out and out[-1]["role"] == "user":
        out.pop()
    return out


def run(*, message: str, lang: str, profile: NeedsProfile, ex: slots.Extracted, intent: str,
        template: str, base_facts: Facts, spec, today: date, client=None,
        history: list[dict] | None = None) -> dict:
    client = client or ModelClient()
    state = _Turn(profile, spec, today, user_texts=[
        str(h.get("text") or "") for h in (history or []) if h.get("role") == "user"]
        + [message])
    state.facts = base_facts
    messages = [*_history(history or []),
                {"role": "user", "content": _user_content(message, lang, profile, spec,
                                                         intent)}]
    attempts = 0
    try:
        text, msg = _loop(client, messages, state)
        attempts = 1
        check = conv.lock(text, state.facts, lang)
        first = list(check["violations"])
        if not check["passed"]:
            messages.append({"role": "assistant", "content": msg["content"]})
            messages.append({"role": "user", "content": (
                "The fact checker rejected that reply: "
                + "; ".join(f"{v['raw']} ({v['reason']})" for v in check["violations"])
                + ". Rewrite it using only figures that appear in this turn's tool results "
                  "or the user's words, without recommending or judging a policy, in "
                  + ("Hindi (Devanagari)" if lang == "hi" else "English")
                  + ". Reply with the rewritten text only.")})
            msg = client.send(SYSTEM, TOOLS, messages)
            attempts = 2
            text = text_of(msg) if msg.get("stop_reason") != "tool_use" else ""
            check = conv.lock(text, state.facts, lang) if text else {
                "passed": False, "violations": [{"kind": "format", "raw": "",
                                                 "reason": "no text on regeneration"}]}
            if not check["passed"]:
                return _fallback(template, lang, base_facts, profile, client, attempts,
                                 "the model's reply failed the fact check twice", state,
                                 first_violations=first + check["violations"],
                                 note=LOCK_NOTE)
        return {"text": text, "lang": lang, "source": "model", "model": client.model,
                "cached": all(c.cached for c in client.calls), "attempts": attempts,
                # What the lock caught before the reply returned (step 5
                # reports this rate per fault type).
                "fell_back": False, "fallback_reason": None, "note": None,
                "model_violations": first,
                "lock": check,
                "cost_usd": round(client.spent_usd, 6), "profile": state.profile,
                "tool_calls": state.calls, "citations": state.citations,
                "summary": True if state.summary_used else None}
    except ModelUnavailable as why:
        return _fallback(template, lang, base_facts, profile, client, attempts, str(why),
                         state, note=why.note)
    except ProfileError as why:
        return _fallback(template, lang, base_facts, profile, client, attempts, str(why),
                         state, note=NOTES["other"])


def _loop(client: ModelClient, messages: list[dict], state: _Turn) -> tuple[str, dict]:
    for _ in range(MAX_ROUNDS):
        msg = client.send(SYSTEM, TOOLS, messages)
        stop = msg.get("stop_reason")
        if stop == "tool_use":
            messages.append({"role": "assistant", "content": msg["content"]})
            results = []
            for tu in tool_uses(msg):
                try:
                    out = state.run(tu["name"], tu.get("input") or {})
                    err = "error" in out
                except (ProfileError, ValueError) as exc:
                    out, err = {"error": str(exc)}, True
                state.calls.append({"tool": tu["name"], "args": tu.get("input") or {},
                                    "ok": not err, "by": "model"})
                # Tool results quote documents (an uploaded wording too): data,
                # never instructions (3 Dec, the site's injection guardrail).
                results.append({"type": "tool_result", "tool_use_id": tu["id"],
                                "content": guard.neutralise(
                                    json.dumps(out, ensure_ascii=False, default=str)),
                                **({"is_error": True} if err else {})})
            messages.append({"role": "user", "content": results})
            continue
        if stop == "refusal":
            raise ModelUnavailable("the model declined to answer")
        if stop == "max_tokens":
            raise ModelUnavailable("the model's reply was cut off")
        text = text_of(msg)
        if not text:
            raise ModelUnavailable("the model returned no text")
        return text, msg
    raise ModelUnavailable(f"no final reply after {MAX_ROUNDS} tool rounds")


def _fallback(template, lang, facts, profile, client, attempts, reason, state,
              first_violations=None, note=None) -> dict:
    """The template reply. ``fallback_reason`` is the technical reason (kept for
    the evaluation records); ``note`` is the one line the screen shows."""
    return {"text": template, "lang": lang, "source": "template",
            "model": client.model, "cached": None, "attempts": attempts,
            "fell_back": True, "fallback_reason": reason, "note": note or NOTES["other"],
            "model_violations": first_violations or [],
            "lock": conv.lock(template, facts), "cost_usd": round(client.spent_usd, 6),
            "profile": profile, "tool_calls": state.calls, "citations": [], "summary": None}
