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
