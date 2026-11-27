"""The policy explainer's offline path: route a question to tools, fill a template.

This path needs no key and no network, and it is the fallback the model path
drops to when a model reply fails the lock twice. It is deliberately plain:
keyword routing, one sentence per tool result, the clauses shown beneath.

    answer(spec, "What is the room rent limit?")
    answer(spec, "कमरे का किराया कितना मिलेगा?")
    answer(spec, "What does co-payment mean?")

Routing, in order:

1. **Definition** ("what does X mean", "define X", "X का मतलब"): IRDAI's
   standard definition, if X is one of the 46 terms.
2. **Fields**: keywords (English, Hindi, Hinglish) for each catalogue entry.
   A generic "waiting period" question returns every waiting period read.
   A field that was not read falls through to its clause search.
3. **Clause search** on the question's own words. When nothing passes the
   abstention rule, the answer is "the policy does not say".

Scenario questions ("how much will I pay for ...") need a bill, days and a
sum insured. The screen collects them in a form and calls ``run_scenario``
directly; a typed question that looks like one is answered with what is needed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from ..schemas.policy_spec import PolicySpec
from . import fields, tools
from .lock import Facts, verify
from .numwords import normalise

#: Keywords per catalogue entry. Lower case; matched as substrings of the
#: lower-cased question, so Hindi needs no tokeniser.
KEYWORDS: dict[str, tuple[str, ...]] = {
    "room_rent": ("room rent", "room charge", "room limit", "room category", "which room",
                  "room", "कमरे", "कमरा", "किराया", "kamra", "kamre", "kiraya",
                  "रूम"),          # "रूम रेंट", "रूम कैटेगरी" (28 Nov)
    "icu": ("icu", "intensive care", "आईसीयू"),
    "co_pay": ("co-pay", "copay", "co pay", "co-payment", "copayment", "सह-भुगतान",
               "सह भुगतान", "को-पे"),
    "deductible": ("deductible", "कटौती योग्य"),
    "waiting_initial": ("initial waiting", "first 30 days", "30 day", "30-day", "शुरुआती"),
    "waiting_ped": ("pre-existing", "pre existing", "ped", "existing disease",
                    "पहले से मौजूद", "पुरानी बीमारी", "purani bimari"),
    "waiting_specific": ("specific disease", "specified disease", "specific illness",
                         "विशेष बीमारी"),
    "waiting_maternity": ("maternity", "pregnan", "delivery", "childbirth", "मातृत्व",
                          "प्रसव", "गर्भावस्था"),
    "pre_hospitalisation": ("pre-hospitali", "pre hospitali", "before admission",
                            "before hospitali", "भर्ती से पहले", "bharti se pehle"),
    "post_hospitalisation": ("post-hospitali", "post hospitali", "after discharge",
                             "छुट्टी के बाद", "discharge ke baad"),
    "day_care": ("day care", "daycare", "day-care", "डे केयर"),
    "ayush": ("ayush", "ayurved", "homeopath", "unani", "siddha", "आयुष", "आयुर्वेद"),
    "domiciliary": ("domiciliary", "at home", "home treatment", "घर पर"),
    "restoration": ("restoration", "restore", "recharge", "reinstatement", "refill",
                    "बहाली"),
    "cumulative_bonus": ("bonus", "no claim", "ncb", "बोनस"),
    "ambulance": ("ambulance", "एम्बुलेंस"),
    "sub_limits": ("sub-limit", "sublimit", "sub limit", "उप-सीमा"),
    "exclusions": ("exclusion", "excluded", "not covered", "अपवाद", "कवर नहीं"),
    "cashless_preauth": ("cashless", "pre-auth", "preauth", "pre auth", "कैशलेस"),
    "emergency_intimation": ("emergency", "आपात"),
    "planned_intimation": ("planned admission", "planned hospitali", "नियोजित"),
    "document_submission": ("document", "submit", "reimbursement", "दस्तावेज़", "दस्तावेज"),
    "sum_insured": ("sum insured", "cover amount", "how much cover", "बीमा राशि"),
}

WAITING = ("waiting period", "wait period", "waiting time", "प्रतीक्षा अवधि",
           "waiting", "प्रतीक्षा", "intezaar")
WAITING_KEYS = ("waiting_initial", "waiting_ped", "waiting_specific", "waiting_maternity")

_DEFINE = re.compile(
    r"^\s*(?:what\s+(?:does|do)\s+(?P<a>.+?)\s+mean|what\s+is\s+(?:meant\s+by\s+)?"
    r"(?:a\s+|an\s+|the\s+)?(?P<b>.+?)|define\s+(?P<c>.+?)|meaning\s+of\s+(?P<d>.+?)|"
    r"(?P<e>.+?)\s+(?:का|की)\s+(?:मतलब|अर्थ)(?:\s+क्या)?(?:\s+है)?|"
    r"(?P<f>.+?)\s+(?:ka|ki)\s+(?:matlab|arth)(?:\s+kya)?(?:\s+hai)?)\s*[?।]?\s*$",
    re.IGNORECASE)
_SCENARIO = re.compile(
    r"(how much (?:will|would|do|does) (?:i|we|the policy|it) pay|"
    r"कितना (?:देना|भुगतान)|kitna (?:dena|bharna))", re.IGNORECASE)
_HINGLISH = re.compile(r"\b(kya|hai|kitna|kitni|milega|mein|ka|ki|ke|kaise|nahi)\b", re.I)


def language(question: str) -> str:
    if re.search(r"[ऀ-ॿ]", question):
        return "hi"
    if len(_HINGLISH.findall(question)) >= 2:
        return "hi"
    return "en"


@dataclass
class Answer:
    question: str
    lang: str
    route: str
    text: str
    citations: list[dict]
    #: Clauses shown under the answer (search results), with their text.
    clauses: list[dict]
    facts: Facts
    tool_calls: list[dict]
    #: True when the answer is "the policy does not say".
    abstained: bool = False
    needs: list[str] = field(default_factory=list)
    source: str = "template"
    lock: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"question": self.question, "lang": self.lang, "route": self.route,
                "text": self.text, "citations": self.citations, "clauses": self.clauses,
                "facts": self.facts.as_dict(), "tool_calls": self.tool_calls,
                "abstained": self.abstained, "needs": self.needs, "source": self.source,
                "lock": self.lock}


def route_fields(question: str) -> list[str]:
    q = question.lower()
    hits = [k for k, words in KEYWORDS.items() if any(w in q for w in words)]
    if any(w in q for w in WAITING):
        waits = [k for k in hits if k in WAITING_KEYS]
        hits = [k for k in hits if k not in WAITING_KEYS] + (waits or list(WAITING_KEYS))
    # "room" alone also matches "ICU room": prefer the specific entry.
    if "icu" in hits and "room_rent" in hits and "room rent" not in q             and "रूम रेंट" not in q:
        hits.remove("room_rent")
    return hits


def _define_term(question: str) -> tuple[str, bool] | None:
    """(term, exact). "What is X" is exact only: it is also how people ask
    for a policy's figure ("what is the room rent limit")."""
    m = _DEFINE.match(question)
    if not m:
        return None
    return next(g for g in m.groups() if g), bool(m["b"])


_NOT_SAID = {
    "en": "The policy does not say anything we could find about this.",
    "hi": "इस बारे में पॉलिसी में हमें कुछ नहीं मिला।",
}
_CLAUSES_INTRO = {
    "en": "Here is what the policy says about this:",
    "hi": "इस बारे में पॉलिसी यह कहती है:",
}
_SCENARIO_NEEDS = {
    "en": ("To work out what you would pay, we need the expected bill, the number of days, "
           "the room rent per day and your sum insured (from your policy schedule)."),
    "hi": ("आपको कितना देना होगा, यह निकालने के लिए हमें अनुमानित बिल, दिनों की संख्या, "
           "प्रति दिन कमरे का किराया और आपकी बीमा राशि (पॉलिसी शेड्यूल से) चाहिए।"),
}


def answer(spec: PolicySpec, question: str, lang: str | None = None) -> Answer:
    """The template answer. Every figure in ``text`` is in ``facts``.

    Number words are written as digits first (``numwords.normalise``), so
    "sixty four" and "64" route, search and lock the same way. ``question``
    in the answer stays as the user wrote it; the tools see the normalised
    text."""
    asked_as = question
    question = normalise(question)
    lang = lang or language(asked_as)
    calls: list[tools.ToolResult] = []
    sentences: list[str] = []
    clauses: list[dict] = []
    abstained = False
    route = "search"
    # Figures the user typed may be repeated back to them.
    facts = tools.facts_in(question) | tools.facts_in(asked_as)

    asked = _define_term(question)
    if asked:
        r = tools.define(asked[0], exact=asked[1])
        calls.append(r)
        if r.data.get("found"):
            route = "define"
            d = r.data
            if lang == "hi":
                sentences.append(f"IRDAI की मानक परिभाषा ({d['term']}): {d['text']}")
            else:
                sentences.append(f"IRDAI's standard definition of {d['term']}: {d['text']}")

    keys = route_fields(question) if route == "search" else []
    if route == "search" and not keys and _SCENARIO.search(question):
        route = "scenario_needs"
        sentences.append(_SCENARIO_NEEDS[lang])
        return _finish(spec, asked_as, lang, route, sentences, calls, clauses, facts,
                       needs=["procedure_cost", "days", "room_rate", "sum_insured"])

    if route == "search":
        if keys:
            route = "fields"
        for key in keys:
            r = tools.get_field(spec, key)
            calls.append(r)
            if r.data["read"]:
                sentences.append(r.data["hi"] if lang == "hi" else r.data["en"])
                if r.data.get("note"):
                    sentences.append(r.data["note"])
                continue
            s = tools.search_clauses(spec, r.data["search"])
            calls.append(s)
            if s.data.get("found"):
                sentences.append(r.data["hi"] if lang == "hi" else r.data["en"])
                clauses.extend(s.data["clauses"])
            elif r.data.get("note"):
                sentences.append(r.data["note"])
            elif len(keys) == 1:
                sentences.append(_NOT_SAID[lang])
                abstained = True

    if route == "search":
        s = tools.search_clauses(spec, question)
        calls.append(s)
        if s.data.get("found"):
            sentences.append(_CLAUSES_INTRO[lang])
            clauses.extend(s.data["clauses"])
        else:
            sentences.append(_NOT_SAID[lang])
            abstained = True

    return _finish(spec, asked_as, lang, route, sentences, calls, clauses, facts,
                   abstained=abstained)


def _finish(spec, question, lang, route, sentences, calls, clauses, facts, *,
            abstained: bool = False, needs: list[str] | None = None) -> Answer:
    citations: list[dict] = []
    for c in calls:
        facts = facts | c.facts
        for cite in c.citations:
            if cite not in citations:
                citations.append(cite)
    text = " ".join(sentences)
    violations = verify(text, facts)
    return Answer(question=question, lang=lang, route=route, text=text,
                  citations=citations, clauses=_dedupe(clauses), facts=facts,
                  tool_calls=[c.as_dict() for c in calls], abstained=abstained,
                  needs=needs or [], source="template",
                  lock={"passed": not violations,
                        "violations": [v.as_dict() for v in violations]})


def _dedupe(clauses: list[dict]) -> list[dict]:
    seen, out = set(), []
    for c in clauses:
        if c["clause_id"] not in seen:
            seen.add(c["clause_id"])
            out.append(c)
    return out


__all__ = ["Answer", "answer", "language", "route_fields", "fields"]


def scenario_answer(spec: PolicySpec, result: tools.ToolResult, lang: str = "en") -> Answer:
    """The template sentence for a ``run_scenario`` result."""
    from ..personal.estimate import inr
    question = "scenario"
    if not result.ok:
        return _finish(spec, question, lang, "scenario_needs", [result.data["need"]],
                       [result], [], Facts(), needs=[result.data["need"].split(":")[0]])
    opt = result.data["options"][0]
    bill, pays, you = (_rupees(opt[k]) for k in ("bill", "policy_pays", "you_pay"))
    if lang == "hi":
        text = (f"₹{inr(bill)} के बिल पर पॉलिसी ₹{inr(pays)} देगी और आपको "
                f"₹{inr(you)} देने होंगे।")
    else:
        text = (f"On a bill of ₹{inr(bill)}, the policy would pay ₹{inr(pays)} and you "
                f"would pay ₹{inr(you)}.")
    if opt.get("repudiated"):
        text += (" इस दावे को अस्वीकार किया जा सकता है; कारण नीचे हैं।" if lang == "hi"
                 else " The claim could be rejected; the reasons are below.")
    return _finish(spec, question, lang, "scenario", [text], [result], [], Facts())


def _rupees(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("1"))
