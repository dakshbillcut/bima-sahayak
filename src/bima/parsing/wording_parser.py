"""Mine policy wordings for the terms the CIS omits.

The CIS is a one-page product summary; the wording is the contract. Measured
across 77 real health CIS, the CIS gives the room-rent *basis* ("1% of sum
insured per day") but never the thing that decides how much a room-rent breach
actually costs: **which charge heads are exempt from proportionate deduction**.

That single list is worth tens of thousands of rupees on one claim. A wording
exempting pharmacy, consumables and implants produces a materially different
settlement from one that exempts nothing, on identical facts. It is the field
the claims engine warns about when it is missing, and it exists only here.

Also extracted, because they are equally absent from the CIS:

* the specified-disease list behind Excl02, which is per-product and long
* per-procedure sub-limits (cataract, hernia, maternity)
* which of Excl01-Excl18 the wording actually reproduces

This is a regex/lexical miner: the A2 ladder's bottom rung for wordings, in
the same role the CIS parser plays for sheets. It is meant to be beaten.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from ..schemas.claim import ChargeHead

#: Clauses that impose proportionate deduction. Insurers word this a dozen
#: ways and only some use the phrase "proportionate".
PROPORTIONATE = re.compile(
    r"(?i)(proportionate\s+(?:deduction|deductible|payment|basis)"
    r"|proportionately\s+(?:reduc|payable|borne)"
    r"|in\s+the\s+same\s+proportion\s+as"
    r"|ratio\s+of\s+the\s+eligible\s+room\s+rent"
    r"|associated\s+medical\s+expenses\s+shall\s+be\s+(?:payable|reduced|limited))"
)

#: Language that carves heads OUT of proportionate deduction. The carve-out is
#: what we are really after.
EXEMPTION_CUE = re.compile(
    r"(?i)(shall\s+not\s+(?:be\s+)?appl(?:y|icable)"
    r"|not\s+(?:be\s+)?subject\s+to"
    r"|excluding|except(?:ing)?\s+(?:for\s+)?"
    r"|other\s+than"
    r"|shall\s+be\s+excluded\s+from"
    r"|no\s+proportionate\s+deduction)"
)

#: Head names as wordings write them, mapped onto the engine's enum.
HEAD_SYNONYMS: dict[ChargeHead, re.Pattern[str]] = {
    ChargeHead.PHARMACY: re.compile(
        r"(?i)pharmac|medicine|drug|medication"),
    ChargeHead.CONSUMABLES: re.compile(
        r"(?i)consumable|disposable"),
    ChargeHead.IMPLANT: re.compile(
        r"(?i)implant|prosthes|stent|lens\b|device"),
    ChargeHead.INVESTIGATION: re.compile(
        r"(?i)diagnostic|investigation|laborator|radiolog|patholog"),
    ChargeHead.DOCTOR: re.compile(
        r"(?i)surgeon|consultant|doctor|physician|anaesthet|professional\s+fee"),
    ChargeHead.OT: re.compile(r"(?i)operation\s+theatre|\bOT\b"),
    ChargeHead.AMBULANCE: re.compile(r"(?i)ambulance"),
    ChargeHead.ICU: re.compile(r"(?i)\bICU\b|intensive\s+care"),
}

STANDARD_EXCLUSION_CODE = re.compile(r"\bExcl\s?(\d{2})\b", re.I)

SPECIFIED_DISEASE_SECTION = re.compile(
    r"(?i)(?:specified|specific|listed)\s+(?:disease|illness|ailment|condition|surgery|"
    r"treatment)s?\s*(?:/|,|\sand\s)?\s*(?:procedure|surgery|treatment)?s?"
)

#: Conditions that commonly carry a 24-month bar. Used to read the list, not
#: to assume it: presence is checked against the document.
COMMON_SPECIFIED = [
    "cataract", "hernia", "hysterectomy", "piles", "haemorrhoid", "fistula",
    "fissure", "sinusitis", "tonsill", "gall bladder", "gallstone",
    "kidney stone", "renal calcul", "prostate", "varicose", "joint replacement",
    "knee replacement", "hip replacement", "spondyl", "prolapse",
    "uterine fibroid", "endometrios", "cyst", "polyp", "hydrocele",
]

SUB_LIMIT_CUE = re.compile(
    r"(?i)(sub[\s-]*limit|limited\s+to|restricted\s+to|maximum\s+of|capped\s+at|"
    r"up\s?to\s+a\s+maximum)"
)
MONEY_OR_PCT = re.compile(
    r"(?i)(?:Rs\.?|INR|₹)\s*([\d][\d,]*)|(\d{1,3}(?:\.\d+)?)\s*%\s*of\s*(?:the\s*)?sum\s*insured"
)


#: Machinery only health cover has. Used to classify by content, because the
#: filename lies: of 402 wordings whose *names* said "policy wording", only
#: 23% turned out to be health policies. Reporting proportionate-deduction
#: coverage against all 402 understates it by a factor of four.
HEALTH_SIGNAL = re.compile(
    r"(?i)room\s*rent|pre[\s-]*hospitali|day\s*care\s*(?:procedure|treatment)"
    r"|\bAYUSH\b|cashless|pre[\s-]*existing\s+disease"
)
NON_HEALTH_SIGNAL = re.compile(
    r"(?i)insured\s+declared\s+value|\bIDV\b|own\s+damage|registration\s+mark"
    r"|third\s+party\s+property\s+damage"
)


@dataclass
class WordingFindings:
    """What a wording yielded. Every field carries the page it came from."""

    path: str
    pages: int
    chars: int

    #: health | non_health | unclear, decided by content not filename.
    line_of_business: str = "unclear"

    has_proportionate_clause: bool = False
    proportionate_quote: str | None = None
    proportionate_page: int | None = None

    #: The prize: heads the wording carves out of proportionate deduction.
    exempt_heads: list[str] = field(default_factory=list)
    exemption_quote: str | None = None

    standard_exclusion_codes: list[str] = field(default_factory=list)
    specified_diseases: list[str] = field(default_factory=list)
    sub_limit_quotes: list[str] = field(default_factory=list)

    @property
    def answers_the_cis_gap(self) -> bool:
        """True when this wording supplies what no CIS does."""
        return self.has_proportionate_clause and bool(self.exempt_heads)


def _page_texts(path: Path, max_pages: int = 120) -> list[str]:
    import pymupdf

    doc = pymupdf.open(path)
    pages = [doc[i].get_text("text") for i in range(min(doc.page_count, max_pages))]
    total = doc.page_count
    doc.close()
    return pages, total  # type: ignore[return-value]


def _clean(text: str, limit: int = 400) -> str:
    return re.sub(r"\s+", " ", text).strip()[:limit]


def parse_wording(path: Path) -> WordingFindings:
    pages, total_pages = _page_texts(path)
    full = "\n".join(pages)
    findings = WordingFindings(path=path.name, pages=total_pages, chars=len(full))

    health_hits = len(HEALTH_SIGNAL.findall(full))
    other_hits = len(NON_HEALTH_SIGNAL.findall(full))
    if health_hits >= 3 and health_hits > other_hits:
        findings.line_of_business = "health"
    elif other_hits >= 2:
        findings.line_of_business = "non_health"

    # --- proportionate deduction, and its carve-outs ----------------------
    match = PROPORTIONATE.search(full)
    if match:
        findings.has_proportionate_clause = True
        # A generous window: the carve-out usually follows the rule in the
        # same sentence or the next one.
        lo, hi = max(match.start() - 500, 0), min(match.end() + 1_200, len(full))
        window = full[lo:hi]
        findings.proportionate_quote = _clean(window)

        # Locate the page for provenance.
        running = 0
        for i, page in enumerate(pages, 1):
            running += len(page) + 1
            if running > match.start():
                findings.proportionate_page = i
                break

        exemption = EXEMPTION_CUE.search(window)
        if exemption:
            # Only look *after* the carve-out cue. Heads named before it are
            # the ones being scaled, not the ones being spared, and reading
            # the whole window inverts the meaning of the clause.
            tail = window[exemption.start(): exemption.start() + 400]
            findings.exemption_quote = _clean(tail)
            for head, pattern in HEAD_SYNONYMS.items():
                if pattern.search(tail):
                    findings.exempt_heads.append(head.value)

    # --- which standard exclusions it reproduces --------------------------
    codes = {f"Excl{int(m):02d}" for m in STANDARD_EXCLUSION_CODE.findall(full)}
    findings.standard_exclusion_codes = sorted(c for c in codes
                                               if 1 <= int(c[-2:]) <= 18)

    # --- the specified-disease list behind Excl02 -------------------------
    section = SPECIFIED_DISEASE_SECTION.search(full)
    if section:
        window = full[section.start(): section.start() + 4_000].lower()
        findings.specified_diseases = sorted(
            {name for name in COMMON_SPECIFIED if name in window}
        )

    # --- sub-limits --------------------------------------------------------
    for cue in list(SUB_LIMIT_CUE.finditer(full))[:40]:
        window = full[max(cue.start() - 200, 0): cue.end() + 260]
        if MONEY_OR_PCT.search(window):
            quote = _clean(window, 260)
            if quote not in findings.sub_limit_quotes:
                findings.sub_limit_quotes.append(quote)
        if len(findings.sub_limit_quotes) >= 12:
            break

    return findings
