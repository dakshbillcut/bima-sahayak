"""Number words written as digits, in English, Hindi and Hinglish.

Speech-to-text writes "64" and "42,000"; people type "sixty four" and
"बयालीस हज़ार". The explainer's clause search tokenises both differently, so
before this module the two gave different answers (reports/A1_voice.md,
26 Nov 2026). ``normalise`` rewrites every number written in words as plain
digits, so they search, route and lock the same way:

    normalise("My father is sixty four")      -> "My father is 64"
    normalise("बयालीस हज़ार रुपये")             -> "42000 रुपये"
    normalise("2 lakh"), normalise("दो लाख")  -> "200000"
    normalise("42,000")                       -> "42000"

Rules, chosen so that ordinary words are not turned into figures:

* Numbers 1-99 in words (English, and the Hindi words, each of which is a
  single irregular word), digits, and the multipliers hundred / सौ,
  thousand / हज़ार / hazaar, lakh / लाख and crore / करोड़ are read as one
  figure when they follow each other ("two lakh fifty thousand").
* A small number can follow only a multiplier ("thousand five") or, in
  English, a tens word ("sixty four"). "दो तीन दिन" ("two or three days") stays
  two figures.
* **Ambiguous words** convert only before a unit ("a" only before a multiplier) (day, month, year, साल,
  महीने, rupees ...) or a multiplier: "one" ("one of the exclusions"), "a"
  ("a hundred"), "एक" (also an article), "दो" (also "give": "बता दो") and
  Hinglish "do" (also English "do"). "डेढ़" (1.5) and "ढाई" (2.5) likewise.
* Ordinals ("second opinion"), section numbers and digits alone are left as
  they are, apart from Devanagari digits (read as 0-9) and digit-group commas
  ("42,000" -> "42000").

Hindi spellings vary in the nukta (हज़ार / हजार, अड़तालीस / अडतालीस) and in
chandrabindu against anusvara (पाँच / पांच); both forms are read.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9}
TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60,
        "seventy": 70, "eighty": 80, "ninety": 90}


def _key(word: str) -> str:
    """Spelling-variant-free form of a Hindi word: no nukta, anusvara for chandrabindu."""
    return word.replace("़", "").replace("ँ", "ं").lower()


_HINDI_WORDS = """
1 एक|2 दो|3 तीन|4 चार|5 पाँच पांच|6 छह छः छै छे|7 सात|8 आठ|9 नौ|10 दस
11 ग्यारह|12 बारह|13 तेरह|14 चौदह|15 पंद्रह पन्द्रह|16 सोलह|17 सत्रह|18 अठारह|19 उन्नीस|20 बीस
21 इक्कीस|22 बाईस|23 तेईस|24 चौबीस|25 पच्चीस|26 छब्बीस|27 सत्ताईस|28 अट्ठाईस अठ्ठाईस|29 उनतीस|30 तीस
31 इकतीस इकत्तीस|32 बत्तीस|33 तैंतीस|34 चौंतीस|35 पैंतीस|36 छत्तीस|37 सैंतीस|38 अड़तीस|39 उनतालीस|40 चालीस
41 इकतालीस|42 बयालीस बियालीस|43 तैंतालीस|44 चवालीस चौवालीस|45 पैंतालीस|46 छियालीस|47 सैंतालीस|48 अड़तालीस|49 उनचास|50 पचास
51 इक्यावन|52 बावन|53 तिरपन|54 चौवन|55 पचपन|56 छप्पन|57 सत्तावन|58 अट्ठावन|59 उनसठ|60 साठ
61 इकसठ|62 बासठ|63 तिरसठ|64 चौंसठ|65 पैंसठ|66 छियासठ|67 सड़सठ|68 अड़सठ|69 उनहत्तर|70 सत्तर
71 इकहत्तर|72 बहत्तर|73 तिहत्तर|74 चौहत्तर|75 पचहत्तर|76 छिहत्तर|77 सतहत्तर|78 अठहत्तर|79 उन्यासी उनासी|80 अस्सी
81 इक्यासी|82 बयासी|83 तिरासी|84 चौरासी|85 पचासी|86 छियासी|87 सत्तासी|88 अट्ठासी|89 नवासी|90 नब्बे
91 इक्यानवे|92 बानवे|93 तिरानवे|94 चौरानवे|95 पचानवे|96 छियानवे|97 सत्तानवे|98 अट्ठानवे|99 निन्यानवे
"""
#: Hindi number words 1-99, keyed by ``_key`` (one word each, irregular).
HINDI: dict[str, int] = {}
for _entry in _HINDI_WORDS.replace("\n", "|").split("|"):
    if _entry.strip():
        _n, *_words = _entry.split()
        for _w in _words:
            HINDI[_key(_w)] = int(_n)

MULTIPLIERS = {"hundred": 100, "hundreds": 100, "सौ": 100, "sau": 100,
               "thousand": 1_000, "thousands": 1_000, _key("हज़ार"): 1_000,
               "hazaar": 1_000, "hazar": 1_000, "hajar": 1_000, "hazaar.": 1_000,
               "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
               "लाख": 100_000, "crore": 10_000_000, "crores": 10_000_000,
               _key("करोड़"): 10_000_000, "karod": 10_000_000}
#: Words that are numbers only in front of a unit or a multiplier.
AMBIGUOUS = {"one": Decimal(1), "a": Decimal(1), "एक": Decimal(1), "दो": Decimal(2),
             "do": Decimal(2), "ek": Decimal(1), _key("डेढ़"): Decimal("1.5"),
             "dedh": Decimal("1.5"), "ढाई": Decimal("2.5"), "dhai": Decimal("2.5")}
#: Units after which an ambiguous word counts as a figure.
UNITS = frozenset({
    "day", "days", "week", "weeks", "month", "months", "year", "years", "hour", "hours",
    "rupee", "rupees", "rs", "दिन", "दिनों", "सप्ताह", "हफ्ते", "महीने", "महीना", "महीनों",
    "माह", "साल", "वर्ष", "वर्षों", "घंटे", "घंटों", "रुपये", "रुपए", "saal", "sal",
    "mahine", "mahina", "din", "ghante", "rupaye"})

_TOKEN = re.compile(r"\S+")
_PUNCT = "\"'“”‘’()[]{}.,;:!?।…₹"
_DIGITS = re.compile(r"^\d+(?:\.\d+)?$")
_GROUPED = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{2,3})+(?!\d)")
_HYPHEN = re.compile(r"\b(twenty|thirty|forty|fourty|fifty|sixty|seventy|eighty|ninety)-"
                     r"(one|two|three|four|five|six|seven|eight|nine)\b", re.IGNORECASE)


def _small(word: str) -> tuple[Decimal, str] | None:
    """(value, kind) of a word that is a number below 100; kind is
    "tens", "small" or "digits"."""
    w = word.lower()
    if w in ONES:
        return Decimal(ONES[w]), "small"
    if w in TEENS:
        return Decimal(TEENS[w]), "small"
    if w in TENS:
        return Decimal(TENS[w]), "tens"
    if _key(word) in HINDI:
        return Decimal(HINDI[_key(word)]), "small"
    if _DIGITS.match(w):
        return Decimal(w), "digits"
    return None


def _multiplier(word: str) -> int | None:
    return MULTIPLIERS.get(_key(word))


def _split(token: str) -> tuple[str, str, str]:
    core = token.strip(_PUNCT)
    if not core:
        return token, "", ""
    start = token.find(core)
    return token[:start], core, token[start + len(core):]


def _fmt(value: Decimal) -> str:
    if value == value.to_integral_value():
        return str(int(value))
    return format(value.normalize(), "f")


def normalise(text: str, *, mark_amounts: bool = False) -> str:
    """``text`` with every number written in words as digits (see the module doc).

    With ``mark_amounts``, a figure written with thousand, lakh or crore (any
    language) is followed by "rupees", so the fact lock reads "दस लाख" as the
    amount it is. Used only for checking, never for display or search."""
    text = text.translate(_DEVANAGARI_DIGITS)
    if not mark_amounts:              # the lock reads "42,000" itself and quotes it as written
        text = _GROUPED.sub(lambda m: m.group(0).replace(",", ""), text)
    text = _HYPHEN.sub(r"\1 \2", text)
    tokens = list(_TOKEN.finditer(text))
    out: list[str] = []
    pos = 0
    i = 0
    while i < len(tokens):
        run = _run(tokens, i)
        if run is None:
            i += 1
            continue
        j, value, big = run
        first, last = tokens[i], tokens[j - 1]
        pre, _, _ = _split(first.group(0))
        _, _, post = _split(last.group(0))
        out.append(text[pos:first.start()])
        unit = " rupees" if mark_amounts and big else ""
        out.append(f"{pre}{_fmt(value)}{unit}{post}")
        pos = last.end()
        i = j
    out.append(text[pos:])
    return "".join(out)


def _run(tokens: list[re.Match], i: int) -> tuple[int, Decimal, bool] | None:
    """(end index, value, written with thousand or more) of the figure starting
    at token ``i``, or None."""
    total, current = Decimal(0), Decimal(0)
    has_word = has_multiplier = False
    last_kind: str | None = None          # "tens", "small", "digits", "mult", "and"
    j = i
    ambiguous_only = False
    big = False
    while j < len(tokens):
        pre, core, post = _split(tokens[j].group(0))
        if j > i and pre:
            break                         # "(two" opens a new phrase
        small = _small(core)
        mult = _multiplier(core)
        amb = AMBIGUOUS.get(_key(core)) if j == i else None
        if amb is not None:
            current = amb
            ambiguous_only = True
            last_kind = "small"
        elif mult is not None:
            if last_kind in (None, "and"):
                break                     # a bare "lakh" is not a figure
            base = current or Decimal(1)
            if mult == 100:
                current = base * 100
            else:
                total += base * mult
                current = Decimal(0)
            has_multiplier = True
            big = big or mult >= 1000
            last_kind = "mult"
        elif small is not None and (
                last_kind is None or last_kind in ("mult", "and")
                or (last_kind == "tens" and small[1] == "small" and small[0] < 10)):
            current += small[0]
            if small[1] != "digits":
                has_word = True
            last_kind = small[1]
        elif core.lower() == "and" and last_kind == "mult" and j + 1 < len(tokens) \
                and _small(_split(tokens[j + 1].group(0))[1]) is not None:
            last_kind = "and"
        else:
            break
        j += 1
        if post:
            break                         # "four," ends the figure
    if j == i or last_kind == "and":
        return None
    if ambiguous_only and not has_multiplier:
        nxt = _split(tokens[j].group(0))[1] if j < len(tokens) else ""
        first = _split(tokens[i].group(0))[1].lower()
        # "a" is a number only before a multiplier: "₹5,000 a day" is a rate.
        if j - i != 1 or _key(nxt) not in UNITS or first == "a":
            return None
    elif not (has_word or has_multiplier):
        return None                       # digits alone stay as typed
    return j, total + current, big


def value_of(text: str) -> int | float | None:
    """The number a phrase names ("sixty four" -> 64), or None if it names none."""
    n = normalise(text.strip())
    try:
        d = Decimal(n)
    except InvalidOperation:
        return None
    return int(d) if d == d.to_integral_value() else float(d)
