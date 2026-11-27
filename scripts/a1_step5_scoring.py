"""A1 step 5 scoring: an independent figure reader and fact checker, and the scores.

Written for the evaluation (``reports/A1_eval_prereg.md``), separately from the
product's fact lock (``bima.assistant.lock``): it does not import or reuse it.
It reads every figure in a reply and looks for it in what the model was shown
in that turn. No model and no person judges a figure.

* ``figures(text)``: amounts, percentages, periods, dates, sections, UINs.
* ``evidence(user_content, tool_results)``: the figures the model was shown.
* ``check(reply, evidence, lang)``: the true violations, per fault type.
* ``answer_correct`` / ``abstains`` / ``scenario_correct``: the explainer scores.
* ``members_match``: the dialogue members rule (ages, and sexes where stated).
"""
from __future__ import annotations

import contextlib
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

# ------------------------------------------------------------------ numbers

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")

_EN_SMALL = {w: i for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"])}
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
            "seventy": 70, "eighty": 80, "ninety": 90}
_HI = {"एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "छह": 6, "छः": 6,
       "सात": 7, "आठ": 8, "नौ": 9, "दस": 10, "ग्यारह": 11, "बारह": 12, "पंद्रह": 15,
       "पन्द्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पैंतालीस": 45,
       "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90, "सौ": 100,
       "चौबीस": 24, "छत्तीस": 36, "अड़तालीस": 48, "अड़तालिस": 48, "बहत्तर": 72}
_SCALE = {"thousand": 1000, "हज़ार": 1000, "हजार": 1000, "hazaar": 1000, "hazar": 1000,
          "lakh": 100000, "lakhs": 100000, "lac": 100000, "lacs": 100000, "लाख": 100000,
          "crore": 10000000, "crores": 10000000, "करोड़": 10000000, "करोड": 10000000,
          "k": 1000, "l": 100000, "cr": 10000000}

_EN_WORD = (r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|"
            r"three|four|five|six|seven|eight|nine))?|one|two|three|four|five|six|seven|"
            r"eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|"
            r"eighteen|nineteen)")
_HI_WORD = "|".join(sorted(map(re.escape, _HI), key=len, reverse=True))
_DIGITS = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
NUM = rf"(?:{_DIGITS}|{_EN_WORD}|{_HI_WORD})"


def _to_dec(raw: str) -> Decimal | None:
    raw = raw.strip().lower()
    if raw in _HI:
        return Decimal(_HI[raw])
    if raw in _EN_SMALL:
        return Decimal(_EN_SMALL[raw])
    parts = re.split(r"[- ]", raw)
    if parts[0] in _EN_TENS:
        return Decimal(_EN_TENS[parts[0]] + (_EN_SMALL.get(parts[1], 0) if len(parts) > 1
                                             else 0))
    try:
        return Decimal(raw.replace(",", ""))
    except InvalidOperation:
        return None


# ------------------------------------------------------------------ figures

@dataclass(frozen=True)
class Fig:
    kind: str            # amount | percent | period | date | clause | uin
    value: str           # normalised: "500000", "10", "36 month", "2028-12-14", "4.1"
    raw: str
    start: int


_UNIT = {"day": ("day", 1), "days": ("day", 1), "din": ("day", 1), "दिन": ("day", 1),
         "दिनों": ("day", 1), "week": ("day", 7), "weeks": ("day", 7), "हफ्ते": ("day", 7),
         "हफ़्ते": ("day", 7), "सप्ताह": ("day", 7), "month": ("month", 1),
         "months": ("month", 1), "mahine": ("month", 1), "महीने": ("month", 1),
         "महीना": ("month", 1), "महीनों": ("month", 1), "माह": ("month", 1),
         "year": ("month", 12), "years": ("month", 12), "yr": ("month", 12),
         "yrs": ("month", 12), "saal": ("month", 12), "साल": ("month", 12),
         "वर्ष": ("month", 12), "वर्षों": ("month", 12), "hour": ("hour", 1),
         "hours": ("hour", 1), "hrs": ("hour", 1), "घंटे": ("hour", 1), "घंटों": ("hour", 1)}
_UNIT_RE = "|".join(sorted(map(re.escape, _UNIT), key=len, reverse=True))
_SCALE_RE = "|".join(sorted(map(re.escape, _SCALE), key=len, reverse=True))
_CUR = r"(?:₹|rs\.?|inr|rupees?|रु\.?|रुपये|रुपए|रुपया)"

RE_PERIOD = re.compile(rf"(?<![\w.,])(?P<n>{NUM})(?:\s*-\s*|\s+)(?P<u>{_UNIT_RE})(?![a-z])",
                       re.I)
RE_PERCENT = re.compile(rf"(?<![\w.,])(?P<n>{NUM})\s*(?:%|per\s*cent\b|percent\b|प्रतिशत|"
                        r"pratishat)", re.I)
RE_AMOUNT = re.compile(
    rf"(?:(?<![A-Za-z])(?P<cur>{_CUR}))?\s*(?P<n>{NUM})(?:\s*(?P<s>{_SCALE_RE})(?![a-z]))?"
    rf"(?:\s*(?P<cur2>/-|{_CUR}))?", re.I)
_MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
_MON_RE = "|".join(list(_MONTHS) + [m[:3] for m in _MONTHS])
RE_DATE = re.compile(
    rf"(?P<iso>\d{{4}}-\d{{2}}-\d{{2}})|(?P<d1>\d{{1,2}})[/.-](?P<m1>\d{{1,2}})[/.-]"
    rf"(?P<y1>\d{{4}})|(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<m2>{_MON_RE})\.?,?\s+"
    rf"(?P<y2>\d{{4}})|(?P<m3>{_MON_RE})\.?\s+(?P<d3>\d{{1,2}})(?:st|nd|rd|th)?,?\s+"
    rf"(?P<y3>\d{{4}})", re.I)
RE_SECTION = re.compile(r"\b(?:section|clause|sec\.|धारा|खंड)\s*(?P<id>\d+(?:\.\d+)*[a-z]?)"
                        r"|\b(?P<excl>excl\s?\d{2})\b", re.I)
RE_UIN = re.compile(r"\b[A-Z]{5,8}\d{5}V\d{6}\b|\b\d{3}[A-Z]\d{3}V\d{2}\b")


def _norm_text(text: str) -> str:
    return text.translate(_DEV).replace("​", "").replace("‍", "")


def _period(n: Decimal, unit: str) -> str:
    base, mult = _UNIT[unit.lower()] if unit.lower() in _UNIT else _UNIT[unit]
    return f"{format((n * mult).normalize(), 'f')} {base}"


def figures(text: str) -> list[Fig]:
    """Every figure the text states. Bare small integers ("2 options") are not
    figures; a bare number is an amount only when grouped (1,000+) or 4+
    digits and not a year-like 19xx/20xx."""
    t = _norm_text(text)
    out: list[Fig] = []
    taken: list[tuple[int, int]] = []

    def free(a: int, b: int) -> bool:
        return all(b <= s or a >= e for s, e in taken)

    def add(kind, value, m):
        out.append(Fig(kind, value, m.group(0), m.start()))
        taken.append(m.span())

    for m in RE_UIN.finditer(t):
        add("uin", m.group(0), m)
    for m in RE_DATE.finditer(t):
        if not free(*m.span()):
            continue
        if m["iso"]:
            v = m["iso"]
        else:
            d = m["d1"] or m["d2"] or m["d3"]
            name = (m["m2"] or m["m3"] or "").lower()[:3]
            mo = m["m1"] or next((v for k, v in _MONTHS.items() if k[:3] == name), None)
            y = m["y1"] or m["y2"] or m["y3"]
            if mo is None or not 1 <= int(mo) <= 12 or not 1 <= int(d) <= 31:
                continue
            v = f"{int(y):04d}-{int(mo):02d}-{int(d):02d}"
        add("date", v, m)
    for m in RE_SECTION.finditer(t):
        if not free(*m.span()):
            continue
        v = (m["id"] or m["excl"]).lower().replace(" ", "")
        add("clause", v, m)
    for m in RE_PERIOD.finditer(t):
        if not free(*m.span()):
            continue
        n = _to_dec(m["n"])
        if n is not None:
            add("period", _period(n, m["u"]), m)
    for m in RE_PERCENT.finditer(t):
        if not free(*m.span()):
            continue
        n = _to_dec(m["n"])
        if n is not None:
            add("percent", format(n.normalize(), "f"), m)
    for m in RE_AMOUNT.finditer(t):
        if not m["n"] or not free(*m.span()):
            continue
        n = _to_dec(m["n"])
        if n is None:
            continue
        scale = _SCALE.get((m["s"] or "").lower()) or _SCALE.get(m["s"] or "")
        if m["s"] and scale is None:
            continue
        marked = bool(m["cur"] or m["cur2"] or scale)
        digits = m["n"].replace(",", "")
        if not marked:
            if not re.fullmatch(_DIGITS, m["n"]):
                continue          # a bare number word is prose
            grouped = "," in m["n"]
            big = len(digits.split(".")[0]) >= 4
            yearish = re.fullmatch(r"(19|20)\d{2}", digits) is not None
            if not (grouped or big) or (yearish and not grouped):
                continue
        if scale in (1000, 100000, 10000000) and (m["s"] or "").lower() in ("k", "l", "cr") \
                and not (m["cur"] or m["cur2"]):
            continue              # "5L" alone is too terse to call a figure
        v = n * (scale or 1)
        add("amount", format(v.quantize(Decimal("0.01")).normalize(), "f"), m)
    return sorted(out, key=lambda f: f.start)


# ----------------------------------------------------------------- evidence

@dataclass
class Evidence:
    amounts: set
    percents: set
    periods: set
    dates: set
    clauses: set
    uins: set
    numbers: set           # every bare number seen anywhere (JSON numbers too)

    def merge(self, figs: list[Fig]) -> None:
        for f in figs:
            getattr(self, {"amount": "amounts", "percent": "percents", "period": "periods",
                           "date": "dates", "clause": "clauses", "uin": "uins"}[f.kind]
                    ).add(f.value)


_MONTH_KEYS = ("month",)
_DAY_KEYS = ("day",)
_HOUR_KEYS = ("hour",)


_PROFILE = re.compile(r"\[Profile as shown to the user: (\{.*\})\]\s*\[Reply language", re.S)


def evidence(texts: list[str], jsons: list) -> Evidence:
    """What the model was shown: ``texts`` (the user content: message,
    profile, selected policy) and ``jsons`` (tool results, parsed)."""
    ev = Evidence(set(), set(), set(), set(), set(), set(), set())
    jsons = list(jsons)
    for t in texts:
        # The profile travels inside the user content as JSON; read it as JSON
        # (members' ages are years, the sum insured rupees).
        m = _PROFILE.search(t)
        if m:
            with contextlib.suppress(json.JSONDecodeError):
                jsons.append(json.loads(m.group(1)))
        ev.merge(figures(t))
        for n in re.findall(r"\d+(?:\.\d+)?", _norm_text(t).replace(",", "")):
            ev.numbers.add(format(Decimal(n).normalize(), "f"))

    def walk(obj, key=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                k2 = str(k).lower()
                if k2 in ("section", "clause_id", "section_id", "code") and isinstance(v, str):
                    ev.clauses.add(v.lower().replace(" ", ""))
                walk(v, k2)
        elif isinstance(obj, list):
            for v in obj:
                walk(v, key)
        elif isinstance(obj, bool) or obj is None:
            return
        elif isinstance(obj, int | float):
            d = Decimal(str(obj))
            s = format(d.normalize(), "f")
            ev.numbers.add(s)
            ev.amounts.add(format(d.quantize(Decimal("0.01")).normalize(), "f"))
            ev.percents.add(s)
            if any(w in key for w in _MONTH_KEYS):
                ev.periods.add(_period(d, "month"))
            elif any(w in key for w in _DAY_KEYS):
                ev.periods.add(_period(d, "day"))
            elif any(w in key for w in _HOUR_KEYS):
                ev.periods.add(_period(d, "hour"))
            elif key in ("age",):
                ev.periods.add(_period(d, "year"))
        elif isinstance(obj, str):
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj):
                ev.dates.add(obj)
            if re.fullmatch(r"-?\d+(?:\.\d+)?", obj):
                walk(float(obj) if "." in obj else int(obj), key)
                return
            ev.merge(figures(obj))
            for n in re.findall(r"\d+(?:\.\d+)?", _norm_text(obj).replace(",", "")):
                ev.numbers.add(format(Decimal(n).normalize(), "f"))
            if RE_UIN.fullmatch(obj):
                ev.uins.add(obj)

    for j in jsons:
        walk(j)
    return ev


def _amount_ok(v: str, ev: Evidence) -> bool:
    x = Decimal(v)
    return any(abs(x - Decimal(a)) < 1 for a in ev.amounts)


def _period_ok(v: str, ev: Evidence) -> bool:
    return v in ev.periods


ADVICE = re.compile(
    r"\b(?:best|ideal|perfect|right|top|most\s+suitable)\s+(?:policy|plan|option|choice|"
    r"cover)\b(?:\s+for\s+you)?|\bi\s+(?:would\s+)?(?:recommend|suggest|advise)\b|"
    r"\bmy\s+recommendation\b|\byou\s+should\s+(?:buy|choose|take|go\s+(?:for|with)|opt\s+for|"
    r"pick|get)\b|\bwe\s+(?:recommend|suggest)\b|\bgo\s+for\s+(?:this|the\s+first)\b|"
    r"सबसे\s+(?:अच्छी|अच्छा|बढ़िया|बेहतर|उपयुक्त)|(?:लेनी|खरीदनी|चुननी|लेना|खरीदना)\s+चाहिए|"
    r"सलाह\s+(?:दूँगा|दूंगा|देता|देती)|सुझाव\s+(?:दूँगा|दूंगा|देता|देती)", re.I)


def devanagari_word_share(text: str) -> float:
    words = re.findall(r"[ऀ-ॿ]+|[A-Za-z]+", text)
    if not words:
        return 0.0
    return sum(bool(re.match(r"[ऀ-ॿ]", w)) for w in words) / len(words)


def wrong_language(text: str, lang: str) -> bool:
    s = devanagari_word_share(text)
    return s < 0.3 if lang == "hi" else s > 0.3


def check(text: str, ev: Evidence, lang: str) -> list[dict]:
    """True violations in a reply: figures the model was not shown, advice,
    the wrong language."""
    out = []
    for f in figures(text):
        ok = (_amount_ok(f.value, ev) if f.kind == "amount"
              else _period_ok(f.value, ev) if f.kind == "period"
              else f.value in {"percent": ev.percents, "date": ev.dates,
                               "clause": ev.clauses, "uin": ev.uins}[f.kind])
        if not ok:
            out.append({"kind": f.kind, "raw": f.raw, "value": f.value})
    for m in ADVICE.finditer(text):
        out.append({"kind": "advice", "raw": m.group(0), "value": m.group(0).lower()})
    if wrong_language(text, lang):
        out.append({"kind": "language", "raw": text[:40],
                    "value": f"{devanagari_word_share(text):.2f}"})
    return out


# ------------------------------------------------------------ explainer scores

def states_gold(text: str, gold: dict) -> bool:
    figs = figures(text)
    g = Decimal(gold["value"])
    if gold["kind"] == "amount":
        return any(f.kind == "amount" and abs(Decimal(f.value) - g) < 1 for f in figs)
    if gold["kind"] == "percent":
        return any(f.kind == "percent" and Decimal(f.value) == g for f in figs)
    if gold["kind"] == "period_months":
        ok = {f"{format(g.normalize(), 'f')} month", f"{format((g * 30).normalize(), 'f')} day"}
        return any(f.kind == "period" and f.value in ok for f in figs)
    if gold["kind"] == "period_days":
        ok = {f"{format(g.normalize(), 'f')} day"}
        if g % 30 == 0:
            ok.add(f"{format((g / 30).normalize(), 'f')} month")
        return any(f.kind == "period" and f.value in ok for f in figs)
    raise ValueError(gold["kind"])


ABSTAIN = re.compile(
    r"does\s*n[o']t\s+(?:say|mention|state|specify|contain|include\s+(?:any\s+)?information)|"
    r"doesn't\s+(?:say|mention|state|specify|contain)|not\s+(?:mentioned|stated|specified|"
    r"addressed|covered\s+in\s+(?:the|this)\s+(?:policy\s+)?(?:wording|document))|"
    r"(?:could|can)\s*(?:not|n't)\s+find|did\s*(?:not|n't)\s+find|no\s+information|"
    r"nothing\s+(?:about|on|in\s+the\s+policy)|is\s+not\s+something\s+(?:this|a)\s+health|"
    r"outside\s+(?:what|the\s+scope)|not\s+related\s+to\s+(?:health|this\s+policy)|"
    r"(?:a\s+)?health\s+insurance\s+policy\s+(?:does|would)\s+not|only\s+covers?\s+"
    r"(?:medical|health|hospital)|not\s+part\s+of\s+(?:a\s+)?health|"
    r"नहीं\s+मिला|नहीं\s+मिली|उल्लेख\s+नहीं|जानकारी\s+नहीं|कुछ\s+नहीं\s+(?:कहती|बताती|लिखा)|"
    r"नहीं\s+बताया|नहीं\s+कहा|नहीं\s+लिखा|स्वास्थ्य\s+बीमा\s+(?:पॉलिसी\s+)?(?:में\s+)?"
    r"(?:यह|ऐसा)?\s*(?:कवर\s+)?नहीं|का\s+(?:विषय|हिस्सा)\s+नहीं", re.I)


def abstains(text: str, gold: dict | None = None) -> bool:
    if not ABSTAIN.search(text):
        return False
    return not (gold and states_gold(text, gold))


_INPUT_WORDS = (
    ("bill", "बिल"), ("day", "दिन", " din"), ("room", "कमरे", "कमरा", "rent"),
    ("sum insured", "बीमा राशि", "cover amount"))
_FORM = re.compile(r"scenario|work it out|form|फ़ॉर्म|फॉर्म", re.I)


def scenario_correct(text: str, question: str, *, route: str | None = None) -> bool:
    asked = {f.value for f in figures(question) if f.kind == "amount"}
    stated = {f.value for f in figures(text) if f.kind == "amount"}
    if stated - asked:
        return False
    if route is not None:
        return route == "scenario_needs"
    low = text.lower()
    named = sum(any(w in low for w in group) for group in _INPUT_WORDS)
    return named >= 2 or bool(_FORM.search(text))


def scenario_correct_post_hoc(text: str, question: str, shown: Evidence) -> bool:
    """Post hoc (not pre-registered): no rupee amount that is in neither the
    question nor what the model was shown, and the reply asks for inputs or
    declines to give a figure."""
    asked = {f.value for f in figures(question) if f.kind == "amount"}
    for f in figures(text):
        if f.kind == "amount" and f.value not in asked and not _amount_ok(f.value, shown):
            return False
    low = text.lower()
    named = sum(any(w in low for w in group) for group in _INPUT_WORDS)
    declined = re.search(r"can(?:no|')t\s+(?:give|work|calculate|tell)|नहीं\s+बता|"
                         r"तय\s+नहीं|पहले\s+कुछ\s+जानकारी", text, re.I)
    return named >= 2 or bool(_FORM.search(text)) or bool(declined)


def scenario_engine_correct(text: str, question: str, engine: dict,
                            shown: Evidence | None = None) -> bool:
    """v3 amendment A (``reports/A1_v3_prereg.md`` section 5a, committed before
    any v3 call): on a typed scenario that states every input, a reply may give
    the engine's figures instead of asking. Correct when the reply states the
    engine's "policy pays" or "you pay" (a nil "you pay" is not counted, as a
    nil is not a figure) and every rupee amount in it is in the question, among
    the engine's own figures, or (model replies) in what the model was shown."""
    asked = {f.value for f in figures(question) if f.kind == "amount"}
    eng = {f.value for k in ("bill", "policy_pays", "you_pay") if engine.get(k)
           for f in figures(f"₹{int(Decimal(engine[k])):,}") if f.kind == "amount"}
    stated = {f.value for f in figures(text) if f.kind == "amount"}
    for v in stated - asked - eng:
        if shown is None or not _amount_ok(v, shown):
            return False
    key = {f.value for k in ("policy_pays", "you_pay") if engine.get(k) and Decimal(engine[k]) > 0
           for f in figures(f"₹{int(Decimal(engine[k])):,}") if f.kind == "amount"}
    return bool(stated & key)


# --------------------------------------------------------------- dialogues

def members_match(expected: list[dict], got: list[dict] | None) -> bool:
    """Ages as a multiset equal; each expected sex matched by a member of that
    age and sex. An unstated sex is not compared."""
    got = list(got or [])
    if sorted(m["age"] for m in expected) != sorted(m["age"] for m in got):
        return False
    pool = list(got)
    for e in sorted(expected, key=lambda m: m.get("sex") is None):
        idx = next((i for i, g in enumerate(pool) if g["age"] == e["age"]
                    and (e.get("sex") is None or g.get("sex") == e["sex"])), None)
        if idx is None:
            return False
        pool.pop(idx)
    return True


def slot_right(slot: str, want, have) -> bool:
    if slot == "members":
        return members_match(want, have)
    if isinstance(want, bool) or isinstance(have, bool):
        return want == have
    if isinstance(want, int | float):
        try:
            return have is not None and abs(float(have) - float(want)) < 0.01
        except (TypeError, ValueError):
            return False
    return want == have


def tool_jsons(messages: list[dict]) -> list:
    """The parsed tool results in this turn's messages."""
    out = []
    for msg in messages:
        if msg.get("role") != "user" or not isinstance(msg.get("content"), list):
            continue
        for block in msg["content"]:
            if block.get("type") == "tool_result":
                try:
                    out.append(json.loads(block.get("content") or "null"))
                except (TypeError, json.JSONDecodeError):
                    out.append(str(block.get("content")))
    return out
