"""A1 step 3: one conversation turn (``POST /api/assistant/turn``).

The turn is stateless. The screen sends the message, the profile as shown
(and possibly edited), the slot the last reply asked about, and optionally a
policy for explainer questions. The turn returns the updated profile, what it
understood, the reply and the tool results behind it.

**Two paths, one lock.**

* *Template* (always available, offline): the deterministic slot parser
  (``slots.extract``), a keyword intent, the tools (``fit_report``, the
  explainer), and a template reply.
* *Model* (``use_model`` true and a model reachable or cached): an
  Anthropic model in a tool loop picks tools and phrases what they return.

Every reply passes the **fact lock**: each amount, date, period, percentage,
section and UIN in it must have come from a tool in this turn, the user's
message or the profile. A model reply that also recommends ("the best
policy", "you should buy") fails as advice. A failed model reply is
regenerated once with the violations listed; if it fails again the template
reply is used. The template reply is itself locked (tested on every route).
"""
from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..advisor import candidates as cand
from ..advisor import report as rp
from ..household.profile import (
    NeedsProfile,
    ProfileError,
    Slot,
    from_payload,
)
from . import explain, slots, tools
from .lock import Facts, verify
from .numwords import normalise

MAX_MESSAGE = 2_000
TOP = 5

#: Words a reply may not use about a policy: the advisor does not judge.
ADVICE = re.compile(
    r"\b(?:best|ideal|perfect|top[- ]rated)\s+(?:policy|plan|option|choice|for you)\b|"
    r"\bi\s+(?:would\s+)?(?:recommend|suggest)\b|\byou\s+should\s+(?:buy|choose|take|go\s+for)\b|"
    r"\bwe\s+recommend\b|सबसे\s+अच्छी|सबसे\s+बढ़िया|मेरी\s+सलाह", re.IGNORECASE)
#: Words that ask the advisor to choose among policies. With a policy
#: selected they still go to the advisor; the weaker advisor words ("buy",
#: "look at") do not, when the message is a question about the policy.
CHOOSE_WORDS = re.compile(
    r"which\s+(?:health\s+)?(?:policy|plan|insurance)|recommend|suggest|compare|"
    r"best\s+policy|कौन\s+सी|कौनसी|kaun\s*si|konsi|सुझा|policy\s+chahiye|पॉलिसी\s+ठीक", re.I)
#: A message that asks something (English, Hindi, Hinglish).
QUESTION = re.compile(
    r"\?|^\s*(?:what|how|when|where|is|are|does|do|can|will|after|within|kya|kitna|kitni|"
    r"kab)\b|क्या|कितन|कब|कैसे", re.I)
ADVISOR_WORDS = re.compile(
    r"which\s+(?:health\s+)?(?:policy|plan|insurance)|recommend|suggest|compare|best\s+policy|"
    r"look\s+at|buy|कौन\s+सी|कौनसी|kaun\s*si|konsi|सुझा|policy\s+chahiye|पॉलिसी\s+ठीक", re.I)

QUESTIONS = {
    "members": {
        "en": "Who should the policy cover? Tell me each person's age, for example: "
              "me 34, wife 32, son 5.",
        "hi": "पॉलिसी में कौन-कौन रहेगा? हर व्यक्ति की उम्र बताइए, जैसे: मैं 34, पत्नी 32, बेटा 5।"},
    "sum_insured": {
        "en": "What sum insured should we compare at? For example 5 lakh or 10 lakh.",
        "hi": "किस बीमा राशि पर तुलना करें? जैसे 5 लाख या 10 लाख।"},
    "plans_child": {
        "en": "Are you planning a child in the next few years? Yes or no.",
        "hi": "क्या अगले कुछ सालों में बच्चे की योजना है? हाँ या नहीं।"},
    "room_rate": {
        "en": "What does a room cost per day at the hospital you would use? If you do not "
              "know, say skip and a stated assumption is used.",
        "hi": "जिस अस्पताल में आप जाएंगे, वहाँ कमरे का एक दिन का किराया कितना है? पता न हो "
              "तो 'skip' कहिए, तब एक बताई गई मान्यता ली जाएगी।"},
    "price_level": {
        "en": "Private hospitals charge more than government (CGHS) package rates. About how "
              "many times more at yours: 1, 2 or 3? Or say skip and all three are shown.",
        "hi": "प्राइवेट अस्पताल सरकारी (CGHS) दरों से ज़्यादा लेते हैं। आपके अस्पताल में लगभग "
              "कितने गुना: 1, 2 या 3? या 'skip' कहिए, तब तीनों दिखाए जाएंगे।"},
    "criterion": {
        "en": "How should the list be ordered: lowest out-of-pocket on your claims (the "
              "default), lowest premium, or lowest expected cost a year?",
        "hi": "सूची किस क्रम में हो: आपके दावों पर सबसे कम अपनी जेब से खर्च (डिफ़ॉल्ट), सबसे "
              "कम प्रीमियम, या साल का सबसे कम अनुमानित खर्च?"},
}


def question_facts(slot: str, lang: str) -> Facts:
    """The example figures in a fixed question ("5 lakh or 10 lakh"). They are
    constants of the template, not statements about any policy."""
    return text_facts(QUESTIONS[slot][lang])


# ------------------------------------------------------------- the profile

def apply(profile: NeedsProfile, ex: slots.Extracted, asking: str | None) -> NeedsProfile:
    """Write what the message said into the profile, marked ``chat``."""
    data = profile.model_copy(deep=True)
    for name, value in ex.slots.items():
        if name == "members":
            old = [m.model_dump() for m in (data.members.value or [])]
            value = slots.merge_members(old, value)
            data = _set(data, name, value, "chat",
                        note=slots.sex_note(data.members.note, ex.sex_from, value))
            continue
        data = _set(data, name, value, "chat")
    if ex.self_sex and data.members.value:
        # "गाँव में रहता हूँ" after the age was given: the speaker's sex, only
        # where none is recorded (28 Nov, after the A1 v2 test).
        sex, words = ex.self_sex
        members = [m.model_dump() for m in data.members.value]
        me = next((m for m in members if m.get("relation") == "self"), None)
        if me is not None and me.get("sex") is None:
            me["sex"] = sex
            data = _set(data, "members", members, "chat", note=slots.sex_note(
                data.members.note, [slots.sex_fragment("self", words, sex)], members))
    if ex.skipped and asking and asking not in NeedsProfile.REQUIRED:
        data = _set(data, asking, None, "assumed", note="skipped: the stated default is used")
    return data


def _set(profile: NeedsProfile, name: str, value, source: str, note: str | None = None
         ) -> NeedsProfile:
    payload = profile.as_dict()
    payload[name] = {"value": _jsonable(value), "source": source, "note": note}
    return from_payload(payload)


def _jsonable(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    return v


def profile_facts(profile: NeedsProfile) -> Facts:
    """The user's own figures, which a reply may repeat back."""
    f = Facts()
    for name in ("sum_insured", "room_rate"):
        s: Slot = getattr(profile, name)
        if s.value is not None:
            f.amounts |= {Decimal(s.value), Decimal(s.value).quantize(Decimal(1))}
    if profile.premiums.value:
        f.amounts |= {Decimal(v) for v in profile.premiums.value.values()}
    # Ages are the user's own figures: "64 वर्ष" / "64 years old" is not a
    # waiting period a tool must have produced.
    for m in profile.members.value or []:
        f.periods.add((Decimal(m.age), "year"))
    for name in ("planned_delivery", "start_date"):
        s = getattr(profile, name)
        if s.value is not None:
            f.dates.add(s.value.isoformat())
    return f


# ---------------------------------------------------------- tool results

#: Keys whose numbers are rupees in the advisor's results.
MONEY = frozenset({"total_you_pay", "total_bill", "you_pay", "bill", "policy_pays",
                   "expected_you_pay_per_year", "amount", "difference_you_pay",
                   "difference_premium", "room_rate_per_day", "package_rate", "next_you_pay",
                   "sum_insured", "rate"})
MONTHS = frozenset({"months", "new_policy_months", "served_months", "remaining_months",
                    "remaining_on_increase_months"})
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def result_facts(obj, key: str | None = None) -> Facts:
    """Every figure an advisor result states: rupees under money keys (exact,
    rounded and, for differences, unsigned), ISO dates, waiting months, and the
    figures inside its text (reasons, quotes)."""
    f = Facts()
    if isinstance(obj, dict):
        for k, v in obj.items():
            f = f | result_facts(v, k)
    elif isinstance(obj, list | tuple):
        for v in obj:
            f = f | result_facts(v, key)
    elif isinstance(obj, bool) or obj is None:
        pass
    elif isinstance(obj, int | float | Decimal):
        d = Decimal(str(obj))
        if key in MONEY:
            f.amounts |= {d, d.quantize(Decimal(1)), abs(d), abs(d).quantize(Decimal(1))}
        elif key in MONTHS:
            f.periods.add((d, "month"))
    elif isinstance(obj, str):
        if _ISO.match(obj):
            f.dates.add(obj)
        else:
            f = f | tools.facts_in(obj)
    return f


def fit_summary(report: dict, top: int = TOP) -> dict:
    """What a reply needs from the fit report: the first ``top`` listed
    policies, the counts, the basket and the sensitivity. The full report is
    ``POST /api/advisor/fit``."""
    if not report.get("ready"):
        return {"ready": False, "missing": report["missing"], "notice": report["notice"]}
    rows = []
    for e in report["policies"][:top]:
        rows.append({
            "position": e["position"], "doc_id": e["doc_id"], "product": e["product"],
            "insurer": e["insurer"], "uin": e["uin"],
            "total_you_pay": e["total_you_pay"],
            "expected_you_pay_per_year": e["expected_you_pay_per_year"],
            "premium": {k: e["premium"][k] for k in ("known", "amount", "source")},
            "eligibility": e["eligibility"]["status"],
            "not_stated": [c["condition"] for c in e["eligibility"]["conditions"]
                           if c["status"] == "not_stated"],
            "terms_to_watch": [f"{t['label']}: {t['display']}" for t in e["terms_to_watch"]],
            "tied_with_next": bool(e["tradeoff"] and e["tradeoff"]["tied_on_criterion"]),
            "tradeoff": e["tradeoff"]})
    return {"ready": True, "criterion": report["criterion"],
            "criterion_label": report["criterion_label"], "counts": report["counts"],
            "basket": {"claims": len(report["basket"]["claims"]),
                       "total_bill": report["basket"]["total_bill"],
                       "price_level": report["price_level"],
                       "room_rate_per_day": report["room_rate_per_day"],
                       "notes": report["basket"]["notes"]},
            "top": rows, "assumptions": report["assumptions"],
            "sensitivity": [{"price_level": v["price_level"],
                             "room_rate_per_day": v["room_rate_per_day"],
                             "positions_changed": v["positions_changed"]}
                            for v in report["sensitivity"]["variants"]],
            "notice": report["notice"]}


# ------------------------------------------------------------- templates

def inr(x: float | Decimal) -> str:
    from ..personal.estimate import inr as _inr
    return _inr(Decimal(str(x)).quantize(Decimal(1)))


def _fit_text(s: dict, lang: str) -> str:
    c, b = s["counts"], s["basket"]
    lvl = f"{b['price_level']:g}"
    hi = lang == "hi"
    if not s["top"]:
        return ("आपकी शर्तें पूरी करने वाली कोई पॉलिसी नहीं मिली। " if hi else
                "No policy meets the conditions you asked about. ") + (
            rp.NOTICE_HI if hi else rp.NOTICE)
    if hi:
        parts = [f"{c['candidates']} में से {c['listed']} पॉलिसियाँ सूची में हैं, "
                 f"क्रम: {_criterion_hi(s['criterion'])}। {c['not_eligible']} बाहर हैं क्योंकि "
                 f"आपकी कोई शर्त पूरी नहीं होती।",
                 f"आपके {b['claims']} संभावित दावों का कुल बिल ₹{inr(b['total_bill'])} है "
                 f"(CGHS दर का {lvl} गुना, कमरा ₹{inr(b['room_rate_per_day'])} प्रति दिन)।"]
        for e in s["top"][:3]:
            parts.append(f"{e['position']}. {e['product']}: आपकी जेब से "
                         f"₹{inr(e['total_you_pay'])}।")
    else:
        parts = [f"{c['listed']} of the {c['candidates']} policies are listed, ordered by "
                 f"{s['criterion_label']}. {c['not_eligible']} are left out because a "
                 f"condition you asked about is not met.",
                 f"Your basket of {b['claims']} likely claims comes to bills of "
                 f"₹{inr(b['total_bill'])} ({lvl}x CGHS rates, room "
                 f"₹{inr(b['room_rate_per_day'])} a day)."]
        for e in s["top"][:3]:
            parts.append(f"{e['position']}. {e['product']}: you would pay "
                         f"₹{inr(e['total_you_pay'])}"
                         f"{' (tied with the next; ties are in name order)' if e['tied_with_next'] else ''}.")
    if c["eligible"] == 0:
        parts.append("कोई भी पॉलिसी पक्की तौर पर योग्य नहीं: प्रवेश आयु जैसी कुछ बातें हमारे पढ़े गए "
                     "दस्तावेज़ में नहीं हैं, बीमा कंपनी के पेज पर जाँच लें।" if hi else
                     "None is confirmed eligible: some conditions, such as entry age, are not "
                     "stated in the policies as we parsed them, so confirm them on the "
                     "insurer's page.")
    elif c["eligible"] < c["listed"]:
        parts.append(f"इनमें से {c['eligible']} आपकी हर शर्त पूरी करती हैं; बाकी में प्रवेश आयु जैसी "
                     "कुछ बातें हमारे पढ़े गए दस्तावेज़ में नहीं हैं, बीमा कंपनी के पेज पर जाँच लें।"
                     if hi else
                     f"{c['eligible']} of them {'meets' if c['eligible'] == 1 else 'meet'} "
                     "every condition you asked about; for the "
                     "rest some conditions, such as entry age, are not stated in the policies "
                     "as we parsed them, so confirm them on the insurer's page.")
    moved = [v for v in s["sensitivity"] if v["positions_changed"]]
    if moved:
        parts.append("दूसरी मान्यताओं पर क्रम बदलता है; नीचे देखें।" if hi else
                     "The order changes under the other assumptions; see the report.")
    parts.append(rp.NOTICE_HI if hi else rp.NOTICE)
    return " ".join(parts)


def _criterion_hi(c: str) -> str:
    return {"lowest_out_of_pocket": "आपके दावों पर सबसे कम अपनी जेब से खर्च",
            "lowest_premium": "सबसे कम प्रीमियम (जहाँ प्रीमियम पता है)",
            "lowest_expected_out_of_pocket": "साल का सबसे कम अनुमानित खर्च"}[c]


def _noted(ex: slots.Extracted, lang: str) -> str:
    if not ex.slots and not ex.skipped:
        return ""
    if ex.skipped:
        return "ठीक है, इसे छोड़ते हैं।" if lang == "hi" else "Fine, skipped."
    return ("नोट किया; ऊपर प्रोफ़ाइल में जाँच लें।" if lang == "hi" else
            "Noted; check it in the profile above.")


# ------------------------------------------------------------------ turn

def policy_question(message: str, policy_spec) -> bool:
    """With a policy selected, a question about one of its fields or a "how
    much would I pay" question is for the explainer, even when it has an
    advisor word ("after I buy") or a slot word ("pregnancy", "sum insured of
    ₹3,00,000") in it (28 Nov, after A1 step 5). Asking to choose or compare
    still goes to the advisor."""
    if policy_spec is None or CHOOSE_WORDS.search(message) or not QUESTION.search(message):
        return False
    q = normalise(message)
    return bool(explain.route_fields(q) or explain.scn.is_scenario(q))


def _intent(message: str, ex: slots.Extracted, policy_spec) -> str:
    if policy_question(message, policy_spec):
        return "explain"
    if ex.slots or ex.skipped:
        return "profile"
    if CHOOSE_WORDS.search(message):
        return "profile"
    # A weak advisor word ("buy") in a question about the selected policy is
    # not a request to compare ("How long after I buy can I claim?").
    if ADVISOR_WORDS.search(message) and not (policy_spec is not None
                                              and QUESTION.search(message)):
        return "profile"
    if policy_spec is not None:
        return "explain"
    return "profile"


def turn(payload: dict, *, today: date | None = None, client=None) -> dict:
    """One turn. Raises ``ValueError`` (``ProfileError``) on a bad payload."""
    message = str(payload.get("message") or "").strip()
    if not message:
        raise ValueError("message: type or say something")
    if len(message) > MAX_MESSAGE:
        raise ValueError("message: keep it under 2,000 characters")
    today = today or date.today()
    profile = from_payload(payload.get("profile"))
    asking = payload.get("asking")
    if asking is not None and asking not in NeedsProfile.model_fields:
        raise ProfileError(f"asking: not a profile slot ({asking!r})")
    lang = payload.get("lang") if payload.get("lang") in ("en", "hi") else \
        explain.language(message)
    spec = payload.get("_spec")                # resolved by the API layer

    ex = slots.extract(message, asking=asking, today=today)
    profile = apply(profile, ex, asking)
    intent = _intent(message, ex, spec)
    if payload.get("_force_explain") and spec is not None:
        # "Ask about a policy" on the live site: every message is about the
        # selected policy (3 Dec 2026).
        intent = "explain"
    calls: list[dict] = []
    facts = text_facts(message) | profile_facts(profile)
    answer = summary = None

    if intent == "explain":
        a = explain.answer(spec, message, lang, today=today)
        answer = a.as_dict()
        facts = facts | a.facts
        calls.extend(a.tool_calls)
        template = a.text
    else:
        nxt = profile.next_question()
        if profile.missing():
            template = " ".join(x for x in (_noted(ex, lang), QUESTIONS[nxt][lang]) if x)
            facts = facts | question_facts(nxt, lang)
        else:
            report = rp.fit_report(profile, today=today)
            summary = fit_summary(report)
            facts = facts | result_facts(summary)
            calls.append({"tool": "fit_report", "args": {"criterion": report["criterion"]},
                          "ok": True})
            ask_more = QUESTIONS[nxt][lang] if nxt else ""
            if nxt:
                facts = facts | question_facts(nxt, lang)
            template = " ".join(x for x in (_noted(ex, lang), _fit_text(summary, lang),
                                            ask_more) if x)

    reply = {"text": template, "lang": lang, "source": "template", "model": None,
             "cached": None, "attempts": 0, "fell_back": False, "fallback_reason": None,
             "note": None, "citations": list(answer["citations"]) if answer else [],
             "model_violations": [], "cost_usd": 0.0, "lock": _lock(template, facts)}
    if payload.get("use_model"):
        from .orchestrator import run as run_model
        reply = run_model(message=message, lang=lang, profile=profile, ex=ex, intent=intent,
                          template=template, base_facts=facts, spec=spec, today=today,
                          client=client, history=payload.get("history") or [])
        profile = reply.pop("profile", profile)
        calls.extend(reply.pop("tool_calls", []))
        if reply.pop("summary", None) is not None and summary is None:
            summary = fit_summary(rp.fit_report(profile, today=today))

    nxt = profile.next_question()
    return {
        "reply": reply, "intent": intent,
        "understood": ex.understood,
        "profile": profile.as_dict(), "profile_table": profile.table(),
        "missing": profile.missing(), "next_question": nxt,
        "fit": summary, "answer": answer, "tool_calls": calls,
        "candidates": cand.provenance()["n"],
        "notice": rp.NOTICE, "notice_hi": rp.NOTICE_HI,
    }


def text_facts(text: str) -> Facts:
    """Every figure a piece of text states, number words included."""
    return (tools.facts_in(text) | tools.facts_in(normalise(text))
            | tools.facts_in(normalise(text, mark_amounts=True)))


def _lock(text: str, facts: Facts) -> dict:
    """The fact lock on the text with its number words as digits, so "दस लाख"
    and "₹10 लाख" are both checked as ₹10,00,000 (the normalised text holds
    every figure the original does)."""
    violations = [v.as_dict() for v in verify(normalise(text, mark_amounts=True), facts)]
    for m in ADVICE.finditer(text):
        violations.append({"kind": "advice", "raw": m.group(0), "normalised": m.group(0),
                           "reason": "the advisor does not recommend or judge a policy"})
    return {"passed": not violations, "violations": violations}


#: A model reply must be in the language asked for. Product names are Latin
#: in a Hindi reply, so Hindi needs only this share of Devanagari letters.
MIN_DEVANAGARI_HI, MAX_DEVANAGARI_EN = 0.4, 0.2


def devanagari_share(text: str) -> float:
    """Devanagari code points (vowel signs included: they are not ``isalpha``)
    over Devanagari plus Latin letters."""
    dev = sum("ऀ" <= c <= "ॿ" and c not in "।॥" for c in text)
    latin = sum(c.isascii() and c.isalpha() for c in text)
    return dev / (dev + latin) if dev + latin else 0.0


def lock(text: str, facts: Facts, lang: str | None = None) -> dict:
    """The fact lock, plus, for a model reply (``lang`` given), the language
    asked for. Template replies are in their language by construction."""
    out = _lock(text, facts)
    if lang is not None:
        share = devanagari_share(text)
        if (lang == "hi" and share < MIN_DEVANAGARI_HI) or (
                lang == "en" and share > MAX_DEVANAGARI_EN):
            out["violations"].append({
                "kind": "language", "raw": text[:40], "normalised": f"{share:.2f}",
                "reason": f"the reply must be in {'Hindi' if lang == 'hi' else 'English'}"})
            out["passed"] = False
    return out

