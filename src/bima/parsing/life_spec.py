"""Parse a life insurance policy document into a ``LifeSpec`` (B4 step 7).

Life policy documents follow IRDAI's standard layout and print a
classification line ("Individual, Non Linked, Non-Participating, Pure Risk
Premium, Life Insurance Plan") near the product name and UIN. Everything here
is read by pattern from the text, with the page and the quote kept; a field
not found is absent with its reason. No model is used.
"""
from __future__ import annotations

import re
from decimal import Decimal

from ..schemas.build import absent, sourced
from ..schemas.life_spec import LifeCharges, LifeSpec
from .wording_spec import Document, _clean, product_name_of

EXTRACTOR = "life-regex"
UIN_LIFE = re.compile(r"\b(1\d{2}|512)\s?([A-Z])\s?(\d{3})\s?V\s?(\d{2})(?!\d)", re.I)
#: The IRDAI classification phrase, in any order: a run of classification words
#: ending in Plan / Product / Policy ("A Non-Linked Non-Participating Individual
#: Savings Life Insurance Plan", "An Individual Non Linked Non Par General
#: Annuity Plan", "Non Linked Non Participating Group Term Insurance Plan").
_CLASS_WORD = (r"(?:an?|the|individual|group|non[\s-]*linked|unit[\s-]*linked|linked|"
               r"non[\s-]*par(?:ticipating)?|participating|par|with(?:out)?[\s-]*profits?|"
               r"pure\s+risk(?:\s+premium)?|savings?|term|annuity|pension|general|deferred|immediate|"
               r"life|insurance|health|protection|endowment|whole[\s-]*life|money[\s-]*back|variable|"
               r"micro|single\s+premium|non[\s-]*single\s+premium|and)(?![a-z0-9])|[,&/()\-]")
#: Each word is an atomic group and none can match empty: an earlier version
#: allowed an empty alternative inside the repeat, which backtracked
#: exponentially (a single document took over five minutes, 16 Nov 2026).
CLASS_LINE = re.compile(rf"(?i)\b(?:(?>{_CLASS_WORD})\s*){{2,16}}?(?:plan|product|policy)\b")
LINKED_WORD = re.compile(r"(?i)non[\s-]*linked|unit[\s-]*linked|\blinked\b")
PARTICIPATING = re.compile(
    r"(?i)\b(non[\s-]*par(?:ticipating)?|participating|par|with[\s-]*profits?|without[\s-]*profits?)\b")
KIND_WORDS = [("annuity", r"\bannuity\b"), ("pension", r"\bpension\b"), ("health", r"\bhealth\b"),
              ("term", r"pure\s+risk|\bterm\b|protection"), ("savings", r"\bsavings?\b|endowment|money[\s-]*back")]
#: "within fifteen (15) days (30 days if bought through distance marketing)":
#: the bracketed figure counts (it was skipped before 16 Nov, so 30 was read).
FREE_LOOK = re.compile(r"(?is)free[\s-]*look.{0,300}?\(?(\d{1,2})\)?\s*days")
GRACE = re.compile(r"(?is)grace\s+period.{0,250}?(\d{1,2})\s*days")
SURRENDER = re.compile(
    r"(?is)surrender\s+value.{0,200}?(?:acquire|payable|available|eligible|surrender).{0,250}?"
    r"(?:after|on|upon|if|once)\s+(?:(?:the\s+)?(?:payment|completion)\s+of\s+)?(?:premiums?\s+for\s+)?"
    r"(?:at\s+least\s+|a\s+minimum\s+of\s+)?(?:(?:the\s+)?first\s+)?"
    r"(\d|one|two|three|four|five)"
    r"\s*(?:\(\d\)\s*)?(?:full\s+|complete\s+|consecutive\s+|policy\s+|premium\s+)*years?")
REVIVAL = re.compile(r"(?is)reviv\w*.{0,200}?within\s+(?:a\s+period\s+of\s+)?(\d|one|two|three|four|five)\s*"
                     r"(?:\(\d\)\s*)?(?:consecutive\s+)?years")
LOAN = re.compile(r"(?i)\bpolicy\s+loans?\b|\bloan\s+(?:is\s+)?(?:available|allowed|can be availed)")
NO_LOAN = re.compile(r"(?i)\b(?:no\s+(?:policy\s+)?loans?|loans?\s+(?:is|are)\s+not\s+(?:available|allowed)|"
                     r"policy\s+loans?\W{0,3}(?:not\s+(?:applicable|available|allowed)|nil\b|n\.?\s?a\.?(?!\w)))")
#: Section 45 of the Insurance Act ("called in question ... within three years
#: from ... the date of revival") names revival but is not a revival period.
SECTION_45 = re.compile(r"(?i)called\s+in\s+question|fraud|section\s+45")
#: A grace period stated for monthly payers only, with another for other modes.
MONTHLY_ONLY = re.compile(r"(?i)^(?:(?!annual|yearly|quarterly|half|other).){0,45}monthly")
DAYS = re.compile(r"\(?(\d{1,2})\)?\s*days")
FMC = re.compile(r"(?is)fund\s+management\s+charges?.{0,300}?(\d(?:\.\d{1,2})?)\s*%\s*(?:p\.?\s*a\.?|per\s+annum)")
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def _num(s: str) -> int:
    return WORDS.get(s.lower()) or int(s)


def _hit(doc: Document, rx: re.Pattern[str], head: int | None = None, skip=None):
    """First match of ``rx`` (whose span ``skip`` does not match), its page and quote."""
    text = doc.full if head is None else doc.full[:head]
    for m in rx.finditer(text):
        if skip is not None and skip.search(m.group(0)):
            continue
        return m, doc.page_of(m.start()), _clean(text[max(0, m.start()): m.end()], limit=300)
    return None


def _grace(doc: Document):
    """The grace period, skipping a figure stated for monthly payers only when
    the clause also gives one for the other modes (15 days monthly, 30 others)."""
    full = doc.full
    for m in GRACE.finditer(full):
        window = full[m.start(1) - 1: m.start(1) + 300]
        for d in DAYS.finditer(window):
            if MONTHLY_ONLY.search(window[d.end(): d.end() + 70]) and DAYS.search(window[d.end():]):
                continue
            end = m.start(1) - 1 + d.end()
            return int(d.group(1)), doc.page_of(m.start()), _clean(full[m.start(): end + 60], limit=300)
    return None


def _src(doc: Document, value, page: int, quote: str, clause: str):
    return sourced(value, doc_id=doc.doc_id, page=page, quote=quote, clause_id=clause, extractor=EXTRACTOR)


def _flag(doc: Document, rx: re.Pattern[str], clause: str):
    h = _hit(doc, rx)
    return _src(doc, True, h[1], h[2], clause) if h else absent("not stated in document")


def build_life_spec(doc: Document) -> LifeSpec:
    uin_m = UIN_LIFE.search(doc.full[:20000])
    uin = (f"{uin_m.group(1)}{uin_m.group(2).upper()}{uin_m.group(3)}V{uin_m.group(4)}"
           if uin_m else None)
    name, _how, _p, _q = product_name_of(doc, doc.path.stem)

    head = doc.full[:30000]
    cls = next((m for m in CLASS_LINE.finditer(head) if LINKED_WORD.search(m.group(0))), None)
    if cls:
        phrase = cls.group(0)
        page, quote = doc.page_of(cls.start()), _clean(phrase, limit=300)
        who = re.search(r"(?i)\b(individual|group)\b", phrase)
        individual = (_src(doc, who.group(1).lower() == "individual", page, quote, "classification")
                      if who else absent("classification phrase does not say individual or group"))
        lw = LINKED_WORD.search(phrase).group(0).lower()
        linked = _src(doc, not lw.startswith("non"), page, quote, "classification")
        par = PARTICIPATING.search(phrase)
        participating = (_src(doc, not re.match(r"(?i)non|without", par.group(1)), page, quote, "classification")
                         if par else absent("classification phrase does not say"))
        kind = next((k for k, rx in KIND_WORDS if re.search(rx, phrase, re.I)), "other")
        plan_kind = _src(doc, kind, page, quote, "classification")
    else:
        individual = linked = participating = plan_kind = absent("no IRDAI classification phrase found")
    if uin and linked.is_missing:
        letter = uin[3]
        if letter in "LN":
            linked = _src(doc, letter == "L", 1, f"UIN {uin}", "uin")
    is_rider = bool(uin and uin[3] == "B") or bool(re.search(r"(?i)\brider\b", name))

    def days(rx, clause, lo, hi):
        h = _hit(doc, rx)
        if not h:
            return absent("not stated in document")
        v = int(h[0].group(1))
        return _src(doc, v, h[1], h[2], clause) if lo <= v <= hi else absent(f"value {v} outside {lo}-{hi}")

    def grace():
        g = _grace(doc)
        if not g:
            return absent("not stated in document")
        v, page, quote = g
        return _src(doc, v, page, quote, "grace_period") if 15 <= v <= 31 else absent(f"value {v} outside 15-31")

    def years(rx, clause, hi, skip=None):
        h = _hit(doc, rx, skip=skip)
        if not h:
            return absent("not stated in document")
        v = _num(h[0].group(1))
        return _src(doc, v, h[1], h[2], clause) if 0 < v <= hi else absent(f"value {v} out of range")

    loan_hit, no_loan = _hit(doc, LOAN), _hit(doc, NO_LOAN)
    if no_loan:
        policy_loan = _src(doc, False, no_loan[1], no_loan[2], "loan")
    elif loan_hit:
        policy_loan = _src(doc, True, loan_hit[1], loan_hit[2], "loan")
    else:
        policy_loan = absent("not stated in document")

    linked_val = None if linked.is_missing else linked.value
    if linked_val:
        fmc = _hit(doc, FMC)
        fmc_field = (_src(doc, Decimal(fmc[0].group(1)), fmc[1], fmc[2], "fund_management_charge")
                     if fmc and Decimal(fmc[0].group(1)) <= Decimal("3") else absent("not stated in document"))
        charges = LifeCharges(
            fund_management_pct_pa=fmc_field,
            premium_allocation=_flag(doc, re.compile(r"(?i)premium\s+allocation\s+charges?"), "premium_allocation"),
            policy_administration=_flag(doc, re.compile(r"(?i)policy\s+administration\s+charges?"),
                                        "policy_administration"),
            mortality=_flag(doc, re.compile(r"(?i)mortality\s+charges?"), "mortality"),
            discontinuance=_flag(doc, re.compile(r"(?i)discontinuance\s+charges?"), "discontinuance"))
    else:
        reason = "not a linked plan" if linked_val is False else "linked status unknown"
        charges = LifeCharges(fund_management_pct_pa=absent(reason), premium_allocation=absent(reason),
                              policy_administration=absent(reason), mortality=absent(reason),
                              discontinuance=absent(reason))
    return LifeSpec(
        insurer_reg=uin[:3] if uin else None, product_name=name, uin=uin, doc_id=doc.doc_id,
        individual=individual, linked=linked, participating=participating, plan_kind=plan_kind,
        is_rider=is_rider,
        free_look_days=days(FREE_LOOK, "free_look", 10, 30),
        grace_period_days=grace(),
        surrender_after_years=years(SURRENDER, "surrender", 5),
        revival_years=years(REVIVAL, "revival", 5, skip=SECTION_45),
        policy_loan=policy_loan, charges=charges)
