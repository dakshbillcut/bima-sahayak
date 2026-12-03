"""W4: a policy's own portability terms, read from its wording.

IRDAI's portability rules reach the policyholder through a clause every
health wording must carry. irdai.gov.in disallows automated access in its
robots.txt, so the primary source used here is that clause in the policy's own
contract, quoted with its page. Across the 133 parsed wordings it comes in two
versions: 45 say apply "at least 30 days before, but not earlier than 60 days
from the policy renewal date" and 23 say "at least 45 days before"; the
advisor therefore always uses the window **this** policy states, never a
remembered rule.

Extracted, each with page and quote:

* the application window (``at_least_days`` before renewal, and
  ``not_earlier_than_days``);
* which credits transfer ("to the extent of the Sum Insured, No Claim Bonus,
  Specific Waiting Periods, Waiting period for Pre-Existing Diseases,
  Moratorium period");
* whether waiting periods restart for an increase in sum insured ("shall start
  afresh only for the enhanced portion").
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..parsing.wording_spec import Document, _clean

ANCHOR = re.compile(r"(?i)port\s+the\s+entire\s+policy")
WINDOW = re.compile(
    r"(?is)at\s+least\s+(\d{1,3})\s+days\s+before,?\s+but\s+not\s+earlier\s+than\s+"
    r"(\d{1,3})\s+days\s+from\s+the\s+(policy\s+renewal\s+date|premium\s+due\s+date)")
CREDITS = re.compile(
    r"(?is)(?:transfer|carry\s+forward|accrued)\s+(?:the\s+)?(?:credits?|continuity\s+benefits?)"
    r".{0,40}?(?:to\s+the\s+extent\s+of\s+)?(.{0,200}?)(?:\s+from\s+the\s+existing|\s+as\s+per|\.)")
CREDIT_ITEMS = {
    "sum_insured": r"sum\s+insured",
    "no_claim_bonus": r"no\s+claim\s+bonus|cumulative\s+bonus",
    "specific_waiting_periods": r"specific\s+waiting|specified\s+disease",
    "ped_waiting_period": r"pre[\s-]*existing",
    "moratorium_period": r"moratorium",
    "waiting_periods_generally": r"waiting\s+periods?",
}
#: Two forms: a change-in-sum-insured clause ("for any increase in SI, the
#: waiting period shall start afresh only for the enhanced portion"), and the
#: IRDAI standard exclusion text inside Excl01/Excl02 ("in case of enhancement
#: of sum insured the exclusion shall apply afresh to the extent of sum insured
#: increase").
ENHANCED_RESTART = re.compile(
    r"(?is)(?:increase|enhance)\w*\s+(?:in\s+)?(?:the\s+)?(?:sum\s+insured|SI).{0,120}?"
    r"waiting\s+periods?\s+(?:shall|will)\s+(?:start\s+afresh|apply\s+afresh|be\s+applicable)"
    r".{0,60}?enhanced\s+(?:portion|amount|sum)"
    r"|enhancement\s+of\s+(?:the\s+)?sum\s+insured,?\s+the\s+exclusion\s+shall\s+apply\s+"
    r"afresh\s+to\s+the\s+extent\s+of\s+(?:the\s+)?sum\s+insured\s+increase")


@dataclass
class Quoted:
    value: object
    page: int
    quote: str


@dataclass
class PortabilityTerms:
    found: bool
    window: Quoted | None = None              # {"at_least_days", "not_earlier_than_days", "from"}
    credits: Quoted | None = None             # list of credit item keys
    enhanced_si_restarts: Quoted | None = None
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        def q(x: Quoted | None):
            return None if x is None else {"value": x.value, "page": x.page, "quote": x.quote}
        return {"found": self.found, "window": q(self.window), "credits": q(self.credits),
                "enhanced_si_restarts": q(self.enhanced_si_restarts), "notes": self.notes}


def read_terms(doc: Document) -> PortabilityTerms:
    full = doc.full
    anchor = ANCHOR.search(full)
    if not anchor:
        return PortabilityTerms(found=False, notes=["no standard portability clause found"])
    lo, hi = doc.page_span(anchor.start())
    clause = full[max(anchor.start() - 400, lo): min(anchor.start() + 1500, hi)]
    page = doc.page_of(anchor.start())
    terms = PortabilityTerms(found=True)

    w = WINDOW.search(clause)
    if w:
        terms.window = Quoted({"at_least_days": int(w.group(1)),
                               "not_earlier_than_days": int(w.group(2)),
                               "from": " ".join(w.group(3).lower().split())},
                              page, _clean(clause[max(w.start() - 120, 0): w.end() + 40], 420))
    else:
        terms.notes.append("portability clause found but no application window stated")

    c = CREDITS.search(clause)
    if c:
        listed = [k for k, pat in CREDIT_ITEMS.items() if re.search(pat, c.group(0), re.I)]
        if "waiting_periods_generally" in listed and len(listed) > 1:
            listed.remove("waiting_periods_generally")
        if listed:
            terms.credits = Quoted(listed, page, _clean(c.group(0), 420))
        else:
            terms.notes.append("credit sentence found but it names no recognised credit")
    else:
        terms.notes.append("no list of transferable credits in the clause")

    # The enhanced-SI rule usually sits in a neighbouring clause (change in
    # sum insured), so search the whole document, first occurrence.
    e = ENHANCED_RESTART.search(full)
    if e:
        terms.enhanced_si_restarts = Quoted(True, doc.page_of(e.start()), _clean(e.group(0), 420))
    return terms
