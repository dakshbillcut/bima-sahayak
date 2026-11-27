"""Number words to digits, for English and Hindi questions (voice adaptation eval).

    normalise_numbers("My father is sixty four")          -> "My father is 64"
    normalise_numbers("forty two thousand rupees")        -> "42000 rupees"
    normalise_numbers("मेरे पापा की उम्र चौंसठ साल है")       -> "मेरे पापा की उम्र 64 साल है"
    normalise_numbers("बिल नब्बे हज़ार का है")               -> "बिल 90000 का है"
    normalise_numbers("डेढ़ लाख")                          -> "150000"
    normalise_numbers("42,000 and 1,50,000")              -> "42000 and 150000"

Why: the scripts the speakers read spell numbers out ("sixty four"), speech
to text writes digits ("64"), and the explainer's clause search answers the
two differently (``reports/A1_voice.md``). Writing both sides as plain digits
makes them the same question.

Scope, deliberately small. This module is used by the voice-adaptation
evaluation (``scripts/eval_voice_adapt.py``) and by the training-text
generator. It is **not** wired into the product's clause search: the A1
advisor work adds its own normalisation there, and the lead reconciles the two.

Rules
-----

* A *number run* is a maximal sequence of number tokens (number words 0-99,
  ``hundred``/``सौ``, the scales thousand, lakh, crore, million, digit
  strings) joined by spaces or hyphens, and, in English, ``and`` between two
  number words ("one hundred and fifty"). Its value is computed the usual way
  (units add, ``hundred`` multiplies, a scale closes a group).
* Hindi fraction words before a scale: डेढ़ 1.5, ढाई 2.5, सवा +0.25,
  साढ़े +0.5, पौने -0.25 ("साढ़े तीन लाख" = 350000).
* Ambiguous words are converted only inside a longer run or when a unit word
  follows: English "one" and "a" ("which one", "a claim"), Hindi एक ("one" /
  "a") and दो (also the verb "give": "बता दो"). "one year" -> "1 year",
  "दो साल" -> "2 साल", "a lakh" -> "100000", "बता दो" unchanged.
* Digit grouping commas are removed (Indian and Western grouping), and
  Devanagari digits are written as ASCII digits.
* Everything else in the text is left exactly as it was.
"""
from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

_EN_UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}
_EN_SCALES = {"thousand": 1000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
              "lacs": 100_000, "crore": 10_000_000, "crores": 10_000_000,
              "million": 1_000_000, "millions": 1_000_000}

#: Hindi 0-100. Spelling variants map to the same value; the lookup key has
#: nukta removed and chandrabindu written as anusvara (see `_key`).
_HI_WORDS = (
    "शून्य", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस",
    "ग्यारह", "बारह", "तेरह", "चौदह", "पंद्रह", "सोलह", "सत्रह", "अठारह", "उन्नीस", "बीस",
    "इक्कीस", "बाईस", "तेईस", "चौबीस", "पच्चीस", "छब्बीस", "सत्ताईस", "अट्ठाईस", "उनतीस", "तीस",
    "इकतीस", "बत्तीस", "तैंतीस", "चौंतीस", "पैंतीस", "छत्तीस", "सैंतीस", "अड़तीस", "उनतालीस", "चालीस",
    "इकतालीस", "बयालीस", "तैंतालीस", "चवालीस", "पैंतालीस", "छियालीस", "सैंतालीस", "अड़तालीस", "उनचास", "पचास",
    "इक्यावन", "बावन", "तिरपन", "चौवन", "पचपन", "छप्पन", "सत्तावन", "अट्ठावन", "उनसठ", "साठ",
    "इकसठ", "बासठ", "तिरसठ", "चौंसठ", "पैंसठ", "छियासठ", "सड़सठ", "अड़सठ", "उनहत्तर", "सत्तर",
    "इकहत्तर", "बहत्तर", "तिहत्तर", "चौहत्तर", "पचहत्तर", "छिहत्तर", "सतहत्तर", "अठहत्तर", "उन्यासी", "अस्सी",
    "इक्यासी", "बयासी", "तिरासी", "चौरासी", "पचासी", "छियासी", "सत्तासी", "अट्ठासी", "नवासी", "नब्बे",
    "इक्यानवे", "बानवे", "तिरानवे", "चौरानवे", "पचानवे", "छियानवे", "सत्तानवे", "अट्ठानवे", "निन्यानवे",
)
_HI_VARIANTS = {
    "पांच": 5, "छः": 6, "तेइस": 23, "बाइस": 22, "चौतीस": 34,
    "पैतीस": 35, "सैतीस": 37, "चौंवन": 54, "चव्वन": 54, "उनसठ": 59, "इकसठ": 61,
    "उन्नासी": 79, "अठासी": 88, "इकानवे": 91, "निन्नानवे": 99, "सैंतालिस": 47,
    "बयालिस": 42, "चालिस": 40, "पैंतालिस": 45,
}
_HI_HUNDRED = {"सौ"}
_HI_SCALES = {"हज़ार": 1000, "हजार": 1000, "लाख": 100_000, "करोड़": 10_000_000,
              "करोड": 10_000_000}
_HI_FRACTION_WHOLE = {"डेढ़": Fraction(3, 2), "डेढ": Fraction(3, 2), "ढाई": Fraction(5, 2)}
_HI_FRACTION_MOD = {"सवा": Fraction(1, 4), "साढ़े": Fraction(1, 2), "साढे": Fraction(1, 2),
                    "पौने": Fraction(-1, 4)}

#: Words that are numbers only in context (see the module docstring).
_AMBIGUOUS = {"one", "a", "an", "एक", "दो"}
#: Unit words after which an ambiguous word is a number.
_UNITS = {
    "year", "years", "month", "months", "day", "days", "week", "weeks", "rupee",
    "rupees", "percent", "per", "time", "times", "hour", "hours", "night", "nights",
    "साल", "वर्ष", "महीने", "महीना", "महीनों", "माह", "दिन", "दिनों", "हफ्ते", "हफ़्ते", "हफ्ता",
    "सप्ताह", "रुपये", "रुपए", "रुपया", "बार", "प्रतिशत", "घंटे", "रात",
}


def _key(word: str) -> str:
    w = unicodedata.normalize("NFC", word).casefold()
    return w.replace("़", "").replace("ँ", "ं")


def _build() -> dict[str, tuple[str, object]]:
    table: dict[str, tuple[str, object]] = {}
    for w, v in _EN_UNITS.items():
        table[_key(w)] = ("unit", v)
    table["hundred"] = ("hundred", 100)
    table["hundreds"] = ("hundred", 100)
    for w, v in _EN_SCALES.items():
        table[_key(w)] = ("scale", v)
    for v, w in enumerate(_HI_WORDS):
        table[_key(w)] = ("unit", v)
    for w, v in _HI_VARIANTS.items():
        table.setdefault(_key(w), ("unit", v))
    for w in _HI_HUNDRED:
        table[_key(w)] = ("hundred", 100)
    for w, v in _HI_SCALES.items():
        table[_key(w)] = ("scale", v)
    for w, v in _HI_FRACTION_WHOLE.items():
        table[_key(w)] = ("whole_frac", v)
    for w, v in _HI_FRACTION_MOD.items():
        table[_key(w)] = ("mod_frac", v)
    table["a"] = ("unit", 1)
    table["an"] = ("unit", 1)
    return table


_TABLE = _build()
_UNIT_KEYS = {_key(u) for u in _UNITS}
_AMBIGUOUS_KEYS = {_key(a) for a in _AMBIGUOUS}

_DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_GROUPED = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{2,3})+(?![\d,]*\d)")
#: Words: Latin letters, digits (with an optional decimal part), Devanagari
#: letters and signs (not the danda, U+0964/5), and the visarga in छः.
_TOKEN = re.compile(r"\d+(?:\.\d+)?|[A-Za-z]+|[ऀ-ॣ॰-ॿ]+")


def _kind(tok: str) -> tuple[str, object] | None:
    if tok[0].isdigit():
        return ("digits", Fraction(tok))
    return _TABLE.get(_key(tok))


def _value(kinds: list[tuple[str, object]]) -> Fraction | None:
    total = Fraction(0)
    current: Fraction | None = None
    pending_mod: Fraction | None = None
    for kind, v in kinds:
        if kind in ("unit", "digits"):
            current = (current or 0) + Fraction(v)
            if pending_mod is not None:
                current += pending_mod
                pending_mod = None
        elif kind == "whole_frac":
            current = (current or 0) + v
        elif kind == "mod_frac":
            pending_mod = v
        elif kind == "hundred":
            current = (current or 1) * 100
        elif kind == "scale":
            total += (current if current is not None else 1) * v
            current = None
    if pending_mod is not None:
        return None
    return total + (current or 0)


def _fmt(v: Fraction) -> str:
    if v.denominator == 1:
        return str(v.numerator)
    return f"{float(v):g}"


def _valid(kinds: list[tuple[str, object]]) -> bool:
    """A run is a number only if it has a unit/digit/fraction (a bare scale is not)."""
    return any(k in ("unit", "digits", "whole_frac") for k, _ in kinds)


def normalise_numbers(text: str) -> str:
    """Write every number in `text` as plain ASCII digits; see the module docstring."""
    if not text:
        return text
    text = unicodedata.normalize("NFC", text).translate(_DEV_DIGITS)
    text = _GROUPED.sub(lambda m: m.group(0).replace(",", ""), text)
    toks = list(_TOKEN.finditer(text))
    out: list[str] = []
    pos = 0
    i = 0
    while i < len(toks):
        k = _kind(toks[i].group(0))
        if k is None or k[0] == "scale":
            i += 1
            continue
        # Grow the run: tokens joined by whitespace or a hyphen; English "and"
        # only between two number words.
        j = i
        kinds = [k]
        while j + 1 < len(toks):
            gap = text[toks[j].end():toks[j + 1].start()]
            if gap.strip() not in ("", "-"):
                break
            nxt = toks[j + 1].group(0)
            nk = _kind(nxt)
            if nk is None and nxt.casefold() == "and" and j + 2 < len(toks):
                gap2 = text[toks[j + 1].end():toks[j + 2].start()]
                nk2 = _kind(toks[j + 2].group(0))
                if (gap2.strip() == "" and nk2 is not None and nk2[0] in ("unit", "hundred")
                        and kinds[-1][0] in ("hundred", "scale")):
                    kinds.append(nk2)
                    j += 2
                    continue
                break
            if nk is None or (nk[0] == "digits" and kinds[-1][0] == "digits"):
                break
            if _key(nxt) in ("a", "an"):
                break
            kinds.append(nk)
            j += 1
        run_words = [toks[t].group(0) for t in range(i, j + 1)]
        if len(run_words) == 1 and _key(run_words[0]) in _AMBIGUOUS_KEYS:
            nxt_word = toks[j + 1].group(0) if j + 1 < len(toks) else ""
            gap = text[toks[j].end():toks[j + 1].start()] if j + 1 < len(toks) else "x"
            if not (gap.strip() == "" and _key(nxt_word) in _UNIT_KEYS):
                i += 1
                continue
        if len(run_words) == 1 and kinds[0][0] == "digits":
            i += 1
            continue
        # "a" / "an" count only directly before hundred or a scale.
        if _key(run_words[0]) in ("a", "an") and (len(kinds) < 2 or kinds[1][0] not in ("hundred", "scale")):
            i += 1
            continue
        value = _value(kinds) if _valid(kinds) else None
        if value is None:
            i += 1
            continue
        out.append(text[pos:toks[i].start()])
        out.append(_fmt(value))
        pos = toks[j].end()
        i = j + 1
    out.append(text[pos:])
    return "".join(out)
