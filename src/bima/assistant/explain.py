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

Scenario questions ("how much will I pay for ...", ``scenario.is_scenario``)
come before the fields (28 Nov, after the A1 v2 test's P7): when the question
gives the bill, the days and the sum insured (``scenario.read_inputs``), the
engine runs (``tools.run_scenario``, as ``/api/assistant/scenario`` does) and
the reply states its figures; otherwise the reply names all four inputs (bill,
days, room rent, sum insured) and points to the "What would I pay?" form. A
question with field keywords and no scenario figure ("how much will I pay for
the room?") still goes to the fields.

The typed bill is the total, room included (owner decision, 28 Nov 2026): the
room is the days times the room rent (the question's, or the rate the estimate
measures at, which the reply says was assumed), the rest is treatment, and the
reply says "₹X total, of which ₹Y room" before the engine's figures. When the
room comes to the whole bill or more, nothing is computed: the reply says so,
names the bill, the days and the room rent to check, and states no figure.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from ..schemas.policy_spec import PolicySpec
from . import fields, tools
from . import scenario as scn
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
#: Kept for callers that search with it; ``scenario.SCENARIO`` is the pattern.
_SCENARIO = scn.SCENARIO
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
    #: The engine's result on the ``scenario`` route (``/api/assistant/scenario``'s
    #: ``result``), else None. Not part of ``as_dict``: the API returns it beside
    #: the answer.
    result: dict | None = None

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
    "en": ("To work out what you would pay, the engine needs four things: the expected bill "
           "(the total, room included), the number of days in hospital, the room rent per day and your sum insured (from "
           "your policy schedule; the wording does not state it)."),
    "hi": ("आपको कितना देना होगा, यह निकालने के लिए चार बातें चाहिए: अनुमानित बिल (कुल बिल, "
           "कमरे समेत), अस्पताल में "
           "दिनों की संख्या, प्रति दिन कमरे का किराया और आपकी बीमा राशि (पॉलिसी शेड्यूल से; "
           "पॉलिसी के शब्दों में यह नहीं होती)।"),
}
_SCENARIO_MISSING = {
    "en": "Your question does not give {missing}, so we cannot work it out here.",
    "hi": "आपके सवाल में {missing} नहीं है, इसलिए यहाँ हिसाब नहीं हो सकता।",
}
#: The room for the days is the whole typed bill or more (28 Nov): asked, not
#: computed. No figure: the user checks their own.
_ROOM_EXCEEDS = {
    "en": ("The room rent for the days you gave comes to the whole bill or more, so we cannot "
           "work it out: the bill here is the total, room included. Please check the total "
           "bill, the number of days in hospital and the room rent per day."),
    "hi": ("आपके बताए दिनों का कमरे का किराया पूरे बिल के बराबर या उससे ज़्यादा बनता है, इसलिए "
           "हिसाब नहीं हो सकता: यहाँ बिल का मतलब कुल बिल है, कमरे समेत। कृपया कुल बिल, अस्पताल में "
           "दिनों की संख्या और प्रति दिन कमरे का किराया जाँच लीजिए।"),
}
_ROOM_EXCEEDS_ASSUMED = {
    "en": ("Your question does not give the room rent, and at the rate we would assume, the "
           "room for those days comes to the whole bill or more, so we cannot work it out: "
           "the bill here is the total, room included. Please give the room rent per day, "
           "and check the total bill and the number of days in hospital."),
    "hi": ("आपके सवाल में कमरे का किराया नहीं है, और मानी हुई दर पर उन दिनों का कमरा पूरे बिल के "
           "बराबर या उससे ज़्यादा बनता है, इसलिए हिसाब नहीं हो सकता: यहाँ बिल का मतलब कुल बिल है, "
           "कमरे समेत। कृपया प्रति दिन कमरे का किराया बताइए, और कुल बिल व अस्पताल में दिनों की "
           "संख्या जाँच लीजिए।"),
}
#: What a room that exceeds the bill asks the user to check (scenario.INPUTS keys).
ROOM_EXCEEDS_NEEDS = ["procedure_cost", "days", "room_rate"]
_SCENARIO_FORM = {
    "en": ('Enter them in the "What would I pay?" form, and the engine shows what the policy '
           "pays and what you pay, step by step, with the clauses."),
    "hi": ('इन्हें "What would I pay?" फ़ॉर्म में भरिए; इंजन हर कदम और क्लॉज़ के साथ दिखाएगा कि '
           "पॉलिसी कितना देगी और आपको कितना देना होगा।"),
}


def answer(spec: PolicySpec, question: str, lang: str | None = None, *,
           today: date | None = None) -> Answer:
    """The template answer. Every figure in ``text`` is in ``facts``.

    Number words are written as digits first (``numwords.normalise``), so
    "sixty four" and "64" route, search and lock the same way. ``question``
    in the answer stays as the user wrote it; the tools see the normalised
    text. ``today`` dates a scenario's admission (default: the clock)."""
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
    if route == "search" and scn.is_scenario(question):
        inputs = scn.read_inputs(asked_as)
        if not keys or inputs.any():
            return _scenario(spec, asked_as, lang, inputs, calls, facts, today)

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


def _scenario(spec, question, lang, inputs: scn.Inputs, calls, facts, today) -> Answer:
    """A typed scenario question: the engine when its inputs are all given,
    otherwise every input named and the form pointed to. Tools decide: the
    figures are the engine's, the inputs the user's."""
    # The args are what was read, not the wording: "नब्बे हज़ार" and "90,000"
    # make the same call.
    calls.append(tools.ToolResult("read_scenario_inputs", inputs.as_dict(), True,
                                  {"missing": inputs.missing(), "ready": inputs.ready()}))
    if inputs.ready():
        # The typed bill is the total, room included (28 Nov).
        result = tools.run_scenario(
            spec, bill_total=inputs.procedure_cost, sum_insured=inputs.sum_insured,
            days=inputs.days, room_rate=inputs.room_rate, admission_date=today)
        calls.append(result)
        if result.ok:
            sentences = [_scenario_text(result, lang), _scenario_used(inputs, result, lang)]
            return _finish(spec, question, lang, "scenario", sentences, calls, [], facts,
                           result=result.data)
        if result.data.get("room_exceeds_bill"):
            return _finish(spec, question, lang, "scenario_needs",
                           _room_exceeds(result, lang), calls, [], facts,
                           needs=list(ROOM_EXCEEDS_NEEDS))
        sentences = [result.data["need"]]
        return _finish(spec, question, lang, "scenario_needs", sentences, calls, [], facts,
                       needs=[result.data["need"].split(":")[0]])
    missing = inputs.missing()
    sentences = [_SCENARIO_NEEDS[lang]]
    if inputs.any():
        sentences.append(_SCENARIO_MISSING[lang].format(
            missing=scn.join(scn.names(missing, lang), lang)))
    sentences.append(_SCENARIO_FORM[lang])
    return _finish(spec, question, lang, "scenario_needs", sentences, calls, [], facts,
                   needs=missing)


def _room_exceeds(result: tools.ToolResult, lang: str) -> list[str]:
    text = (_ROOM_EXCEEDS_ASSUMED if result.data.get("room_rate_assumed") else _ROOM_EXCEEDS)
    return [text[lang], _SCENARIO_FORM[lang]]


_BASIS = {
    "en": {"entitlement": "your policy's room entitlement at this sum insured",
           "assumed": "the rate we assume when a policy states no room limit"},
    "hi": {"entitlement": "जो इस बीमा राशि पर आपकी पॉलिसी की कमरे की पात्रता है",
           "assumed": "जो पॉलिसी में कमरे की कोई सीमा न होने पर मानी जाती है"},
}


def _scenario_used(inputs: scn.Inputs, result: tools.ToolResult, lang: str) -> str:
    """What the engine was given, so the user can check we read the question
    right. The bill is the user's total, room included (28 Nov); the room rate
    is the user's, or the assumed one, said to be assumed."""
    from ..personal.estimate import inr
    split = result.data["bill_split"]
    total, si, days = inr(inputs.procedure_cost), inr(inputs.sum_insured), inputs.days
    rate = inr(_rupees(split["room_rate"]))
    if lang == "hi":
        room = (f"{days} दिन का कमरा ₹{rate} प्रति दिन" if not split["room_rate_assumed"] else
                f"कमरे का किराया सवाल में नहीं था, इसलिए {days} दिन का कमरा मानी हुई दर ₹{rate} "
                f"प्रति दिन पर लिया गया, {_BASIS['hi'][split['room_basis']]}")
        return (f"आपके सवाल से: कुल बिल ₹{total}, कमरे समेत ({room}; बाकी इलाज का खर्च), बीमा "
                f"राशि ₹{si}। \"What would I pay?\" फ़ॉर्म में इन्हें बदलकर हर कदम देख सकते हैं।")
    room = (f"the room is {days} days at ₹{rate} a day" if not split["room_rate_assumed"] else
            f"the room rent was not in your question, so the room is {days} days at an "
            f"assumed ₹{rate} a day, {_BASIS['en'][split['room_basis']]}")
    return (f"From your question: a total bill of ₹{total}, room included ({room}; the rest "
            f"is treatment), and a sum insured of ₹{si}. The \"What would I pay?\" form "
            "shows each step and lets you change them.")


def _finish(spec, question, lang, route, sentences, calls, clauses, facts, *,
            abstained: bool = False, needs: list[str] | None = None,
            result: dict | None = None) -> Answer:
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
                        "violations": [v.as_dict() for v in violations]},
                  result=result)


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
    question = "scenario"
    if not result.ok and result.data.get("room_exceeds_bill"):
        return _finish(spec, question, lang, "scenario_needs", _room_exceeds(result, lang),
                       [result], [], Facts(), needs=list(ROOM_EXCEEDS_NEEDS))
    if not result.ok:
        return _finish(spec, question, lang, "scenario_needs", [result.data["need"]],
                       [result], [], Facts(), needs=[result.data["need"].split(":")[0]])
    return _finish(spec, question, lang, "scenario", [_scenario_text(result, lang)],
                   [result], [], Facts(), result=result.data)


def _scenario_text(result: tools.ToolResult, lang: str) -> str:
    """The engine's figures in one sentence (the scenario form's answer). A
    typed total (``bill_split``, 28 Nov) is said as "₹X total, of which ₹Y room"."""
    from ..personal.estimate import inr
    opt = result.data["options"][0]
    bill, pays, you = (_rupees(opt[k]) for k in ("bill", "policy_pays", "you_pay"))
    split = result.data.get("bill_split")
    if split is not None:
        room = inr(_rupees(split["room_total"]))
        if lang == "hi":
            text = (f"₹{inr(bill)} के कुल बिल पर (जिसमें ₹{room} कमरे का है) पॉलिसी "
                    f"₹{inr(pays)} देगी और आपको ₹{inr(you)} देने होंगे।")
        else:
            text = (f"On a bill of ₹{inr(bill)} total, of which ₹{room} room, the policy "
                    f"would pay ₹{inr(pays)} and you would pay ₹{inr(you)}.")
    elif lang == "hi":
        text = (f"₹{inr(bill)} के बिल पर पॉलिसी ₹{inr(pays)} देगी और आपको "
                f"₹{inr(you)} देने होंगे।")
    else:
        text = (f"On a bill of ₹{inr(bill)}, the policy would pay ₹{inr(pays)} and you "
                f"would pay ₹{inr(you)}.")
    if opt.get("repudiated"):
        text += (" इस दावे को अस्वीकार किया जा सकता है; कारण नीचे हैं।" if lang == "hi"
                 else " The claim could be rejected; the reasons are below.")
    return text


def _rupees(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("1"))
