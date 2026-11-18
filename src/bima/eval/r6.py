"""R6 silver PolicySpecs: the field list, quote anchoring and agreement (B5 step 1).

Two independent annotators (a Claude session in the owner's Cowork app, and a
non-Anthropic model through the API) fill the same fields for 25 policies,
each value with a verbatim quote and a page number. ``anchor`` checks that the
quote occurs on that page of the PDF text and that the value can be read from
the quote; values failing either are treated as unknown. Fields where both
annotators agree and both anchor are accepted as silver; the rest go to the
owner's review page.
"""
from __future__ import annotations

import re

#: Field -> (type, description). The engine-relevant product rules.
FIELDS: dict[str, tuple[str, str]] = {
    "co_pay_percent": ("number", "co-payment percentage on admissible claims (0 if none stated as applying to all claims)"),
    "co_pay_condition": ("text", "when the co-pay applies: 'always', 'age above N', 'zone', 'voluntary', or 'none'"),
    "room_rent_limit": ("text", "normal room limit per day: 'N% of sum insured', 'Rs N', or 'no limit'"),
    "icu_limit": ("text", "ICU limit per day: 'N% of sum insured', 'Rs N', or 'no limit'"),
    "proportionate_deduction": ("bool", "do associated expenses reduce proportionately when the room limit is exceeded?"),
    "proportionate_exempt_heads": ("text", "heads exempt from proportionate deduction, comma-separated (e.g. pharmacy, consumables, implants)"),
    "initial_waiting_days": ("number", "initial waiting period in days (30 if '30 days')"),
    "ped_waiting_months": ("number", "pre-existing disease waiting period in months"),
    "specific_disease_waiting_months": ("number", "specified disease/procedure waiting period in months"),
    "maternity_waiting_months": ("number", "maternity waiting period in months, or 'not covered'"),
    "pre_hospitalisation_days": ("number", "days of pre-hospitalisation expenses covered"),
    "post_hospitalisation_days": ("number", "days of post-hospitalisation expenses covered"),
    "day_care_covered": ("bool", "are day-care procedures covered?"),
    "ayush_covered": ("bool", "is AYUSH treatment covered?"),
    "cataract_sub_limit": ("text", "cataract sub-limit, e.g. 'Rs 40,000 per eye', or 'none'"),
}


def norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("`", "'")
    return re.sub(r"[^0-9a-z%.]+", " ", s).strip()


def numbers(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def anchor(value, quote: str, page_text: str) -> tuple[bool, str]:
    """Does ``quote`` occur on the page, and does ``value`` appear in the quote?"""
    if value in (None, "", "unknown"):
        return False, "no value"
    if not quote or norm(quote) not in norm(page_text):
        return False, "quote not on page"
    v = str(value).strip().lower()
    if v in ("true", "false", "yes", "no", "none", "no limit", "not covered", "always"):
        return True, "categorical value; quote found"       # judged by agreement, not string match
    nums = numbers(v)
    if nums:
        return (nums <= numbers(quote) or bool(nums & numbers(quote))), "number check"
    return (norm(v) in norm(quote)), "text check"


def same(a, b) -> bool:
    """Agreement between two annotators' values for one field."""
    if a is None or b is None:
        return False
    na, nb = norm(str(a)), norm(str(b))
    if na == nb:
        return True
    xa, xb = numbers(str(a)), numbers(str(b))
    return bool(xa) and xa == xb and (("%" in na) == ("%" in nb))


# ---------------------------------------------------------------------------
# Scoring rule (docs/R6_SCORING.md), fixed before the first comparison.
# ---------------------------------------------------------------------------

BOOL_FIELDS = {"proportionate_deduction", "day_care_covered", "ayush_covered"}
ROOM_FIELDS = {"room_rent_limit", "icu_limit"}
NUMBER_FIELDS = {"co_pay_percent", "initial_waiting_days", "ped_waiting_months",
                 "specific_disease_waiting_months", "pre_hospitalisation_days",
                 "post_hospitalisation_days"}
#: Fields where view N reads an empty-quoted 0 / "none" as stated "none".
NONE_BY_ABSENCE = {"co_pay_percent", "co_pay_condition", "cataract_sub_limit"}
#: Canonical labels anchored by the quote being on the page (judged by agreement).
LABELS = {"true", "false", "none", "no_limit", "not_covered", "always", "voluntary",
          "zone", "age", "network", "n:0"}

_UNKNOWN = {"", "unknown", "null", "none stated", "not stated", "n/a", "na"}
_CATEGORIES = [
    ("general_ward", r"general ward"),
    ("shared", r"shar|twin|double occupancy"),
    ("deluxe", r"deluxe"),
    ("suite", r"suite"),
    ("single_private", r"single|private"),
]
_HEADS = [
    ("pharmacy", r"pharmac|medicine|drug"),
    ("consumables", r"consumable"),
    ("implants", r"implant"),
    ("devices", r"device"),
    ("diagnostics", r"diagnostic"),
    ("icu", r"\bicu\b|intensive care"),
]


def _fmt(x: str) -> str:
    from decimal import Decimal
    d = Decimal(x.replace(",", "").rstrip("."))
    return str(int(d)) if d == d.to_integral_value() else format(d.normalize(), "f")


def _first_number(s: str) -> str | None:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    return _fmt(m.group(0)) if m else None


def _room(low: str) -> str | None:
    parts = re.split(r"\s+or\s+", low)
    if len(parts) > 1:
        alts = sorted({p for p in (_room(x) for x in parts) if p})
        if len(alts) > 1:
            return "alt:" + "|".join(alts)
        return alts[0] if alts else None
    num = _first_number(low)
    if num is None and re.search(r"(^|\s)n\s*%", low):
        return None                                           # the guide's placeholder
    if re.search(r"no (limit|capping|cap\b|sub-?limit)|any room|up to (the )?sum insured", low):
        return "no_limit"
    if "%" in low and num is not None:
        return ("pct_ded:" if "deductible" in low else "pct_si:") + num
    if num is not None and re.search(r"rs\.?|inr|₹|rupee|^\s*[\d,]+\s*(per|/|$)", low):
        return "rs:" + num
    for name, pat in _CATEGORIES:
        if re.search(pat, low):
            return "cat:" + name
    return ("rs:" + num) if num is not None else "cat:" + norm(low)


def canon(field: str, value) -> str | None:
    """The canonical form of one value under the R6 scoring rule; None = unknown."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    s = str(value).strip()
    low = s.lower().replace("’", "'")
    if low in _UNKNOWN:
        return None
    if field in BOOL_FIELDS:
        return {"true": "true", "yes": "true", "false": "false", "no": "false"}.get(low)
    if field in ROOM_FIELDS:
        return _room(low)
    if field == "co_pay_condition":
        if re.search(r"^none$|^no\b|not applicable|^nil$", low):
            return "none"
        if "age" in low:
            n = _first_number(low)
            return f"age:{n}" if n else "age"
        for lab in ("always", "voluntary", "zone", "network"):
            if lab in low:
                return lab
        if "optional" in low:
            return "voluntary"
        return "text:" + norm(low)
    if field == "proportionate_exempt_heads":
        if low in ("none", "nil", "no heads"):
            return "none"
        heads = set()
        for piece in re.split(r",|\band\b|\bor\b|;|/", low):
            piece = piece.strip()
            if not piece:
                continue
            hit = [name for name, pat in _HEADS if re.search(pat, piece)]
            heads.update(hit or [norm(re.sub(r"^cost of\s+", "", piece))])
        heads.discard("")
        return "set:" + ",".join(sorted(heads)) if heads else None
    if field == "maternity_waiting_months":
        if re.search(r"not covered|excluded|no maternity", low):
            return "not_covered"
        n = _first_number(low)
        return f"n:{n}" if n else None
    if field == "cataract_sub_limit":
        if re.search(r"^none$|no (sub-?)?limit|not (sub-?)?limited", low):
            return "none"
        n = _first_number(low)
        if n is None:
            return None
        return ("pct_si:" if "%" in low else "rs:") + n
    if field in NUMBER_FIELDS:
        if field == "co_pay_percent" and low in ("none", "nil", "no"):
            return "n:0"
        n = _first_number(low)
        return f"n:{n}" if n else None
    return "text:" + norm(low)


def agree(field: str, x: str | None, y: str | None) -> bool:
    """Agreement of two canonical values (both known)."""
    if x is None or y is None:
        return False
    if x == y:
        return True
    if field == "co_pay_condition" and {x.split(":")[0], y.split(":")[0]} == {"age"}:
        return x == "age" or y == "age"
    return False


#: Quotes that mean "no quote" (annotator B wrote "unknown"); amendment 1.
PLACEHOLDER_QUOTES = {"", "unknown", "n/a", "na", "none", "-", "null", "not stated"}


def outcome(field: str, x: str | None, y: str | None,
            x_filled: bool = False, y_filled: bool = False) -> str:
    """Cell outcome from the two counted values. ``*_filled``: the annotator gave a
    value that did not count (unanchored); then 'unanchored', not 'agree-unknown'
    (amendment 2)."""
    if x is None and y is None:
        return "unanchored" if (x_filled or y_filled) else "agree-unknown"
    if x is None or y is None:
        return "one-sided"
    return "agree-value" if agree(field, x, y) else "disagree"


def anchor2(field: str, value, quote: str, page_texts: list[str]) -> tuple[bool, str]:
    """Anchoring v2: quote on the page in any of ``page_texts``, value supported by it."""
    c = canon(field, value)
    if c is None:
        return False, "no value"
    if not quote or not norm(quote) or quote.strip().lower() in PLACEHOLDER_QUOTES:
        return False, "empty quote"
    if not any(norm(quote) in norm(t) for t in page_texts if t):
        return False, "quote not on page"
    if c in LABELS or c.startswith(("cat:", "set:")):
        return True, "label; quote found"
    if c.startswith("text:"):
        return (c[5:] in norm(quote)), "text check"
    want = set(re.findall(r"\d+(?:\.\d+)?", c))
    have = {_fmt(n) for n in numbers(quote)}
    return want <= have, "number check"


def parser_value(field: str, spec: dict) -> str | None:
    """What the V1 parser hands the engine for one R6 field, canonical (rule section 7)."""
    rr = spec["room_rent"]
    cp = spec["co_pay"]
    wps = (spec.get("waiting_periods") or {}).get("value") or []
    if field == "co_pay_percent":
        v = cp.get("value")
        if v is None:                     # none found, optional, or conditional: not on all claims
            return "n:0"
        return f"n:{_fmt(str(v['percent']))}" if v.get("applies_when") == "always" else "n:0"
    if field == "co_pay_condition":
        v = cp.get("value")
        if v is None:
            ex = cp.get("extractor") or ""
            if "optional" in ex:
                return "voluntary"
            if "network" in ex:
                return "network"
            if "not representable" in ex:
                return None
            return "none"
        w = v.get("applies_when") or ""
        if w.startswith("age"):
            return f"age:{v.get('age_threshold') or _first_number(w)}"
        return {"always": "always", "zone_mismatch": "zone", "voluntary": "voluntary"}.get(w, "text:" + norm(w))
    if field in ROOM_FIELDS:
        lim = (rr["normal_room"] if field == "room_rent_limit" else rr["icu"]).get("value")
        if lim:
            basis = lim.get("basis")
            if basis == "no_limit":
                return "no_limit"
            if basis == "pct_sum_insured" and lim.get("percent") is not None:
                return "pct_si:" + _fmt(str(lim["percent"]))
            if basis == "absolute" and lim.get("amount") is not None:
                return "rs:" + _fmt(str(lim["amount"]))
            return None
        if field == "room_rent_limit" and (rr.get("room_category") or {}).get("value"):
            return _room(str(rr["room_category"]["value"]).lower())
        return None
    if field == "proportionate_deduction":
        v = rr["proportionate_deduction_applies"].get("value")
        return None if v is None else ("true" if v else "false")
    if field == "proportionate_exempt_heads":
        v = rr["proportionate_deduction_excluded_heads"].get("value")
        if v is None:
            return None
        return canon(field, ", ".join(v)) if v else "none"
    if field == "initial_waiting_days":
        m = [w["months"] for w in wps if w["kind"] == "initial"]
        return f"n:{m[0] * 30}" if m else None
    if field in ("ped_waiting_months", "specific_disease_waiting_months", "maternity_waiting_months"):
        kind = {"ped_waiting_months": "ped", "specific_disease_waiting_months": "specific_disease",
                "maternity_waiting_months": "maternity"}[field]
        m = [w["months"] for w in wps if w["kind"] == kind]
        if m:
            from collections import Counter
            top = max(Counter(m).items(), key=lambda kv: (kv[1], -kv[0]))[0]
            return f"n:{top}"
        if field == "maternity_waiting_months" and any(
                (e or {}).get("code") == "Excl18" for e in (spec.get("exclusions") or {}).get("value") or []):
            return "not_covered"
        return None
    if field == "cataract_sub_limit":
        for sl in (spec.get("sub_limits") or {}).get("value") or []:
            if "cataract" in sl.get("name", "").lower():
                lim = sl["limit"]
                if lim.get("basis") == "pct_sum_insured":
                    return "pct_si:" + _fmt(str(lim["percent"]))
                if lim.get("amount") is not None:
                    return "rs:" + _fmt(str(lim["amount"]))
        return "none"
    v = (spec.get(field) or {}).get("value")
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    return f"n:{_fmt(str(v))}"
