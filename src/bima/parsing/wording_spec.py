"""Turn a health policy wording (or CIS) into a PolicySpec, deterministically.

V1 step 1. The CIS parser reads the mandated table; a wording is prose, so
this module mines it with anchored patterns instead. Two facts make that
workable:

* Since IRDAI's 2020 standardisation the waiting-period exclusions use fixed
  sentences: Excl01 "... excluded until the expiry of 36 months of continuous
  coverage", Excl02 the same for listed conditions, Excl03 "within 30 days from
  the first policy commencement date". Those sentences are the anchors here,
  so a number is read only where the regulation's own wording puts it.
* Every value keeps the page and the verbatim span it came from, so a reader
  can check it against the PDF in seconds, and a field the document does not
  state stays ``absent`` with a reason instead of becoming a default.

No language model, no per-policy patches. A document this cannot read is
reported with the reason, never filled by hand.

The sum insured is chosen by the buyer and printed only on the policy
schedule, which insurers do not publish for health products. It is therefore
**assumed** (₹5 lakh, the convention ``scripts/bind_policy_schedules.py``
uses for the existing 76 specs), labelled as an assumption with confidence 0.
"""
from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..schemas.build import absent, sourced
from ..schemas.claim import ChargeHead
from ..schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Exclusion,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    SubLimit,
    WaitingPeriod,
)
from ..schemas.provenance import Evidence, Sourced
from .cis_parser import UIN
from .eligibility import entry_ages, maternity, sum_insured_options
from .wording_parser import (
    HEAD_SYNONYMS,
    PROPORTIONATE,
    STANDARD_EXCLUSION_CODE,
)

#: wording_parser.EXEMPTION_CUE plus "shall not be applied", which that cue
#: misses ("appl(?:y|icable)" does not match "applied"). Kept separate so the
#: published wording_parser figures do not move silently (PARKING_LOT.md).
EXEMPTION_CUE = re.compile(
    r"(?i)(shall\s+not\s+(?:be\s+)?appl(?:y|ied|icable)"
    r"|not\s+(?:be\s+)?subject\s+to"
    r"|excluding|except(?:ing)?\s+(?:for\s+)?"
    r"|other\s+than"
    r"|shall\s+be\s+excluded\s+from"
    r"|no\s+proportionate\s+deduction)"
)

ASSUMED_SI = Decimal(500_000)
EXTRACTOR = "wording-regex"

#: Health indemnity machinery. A document needs several of these to be read as
#: a hospitalisation policy: motor add-ons and life contracts share the folder.
HEALTH_TERMS = re.compile(
    r"(?i)room\s*rent|pre[\s-]*hospitali[sz]ation|post[\s-]*hospitali[sz]ation"
    r"|day\s*care\s*(?:procedure|treatment)|\bAYUSH\b|cashless"
    r"|in[\s-]*patient\s+(?:care|treatment|hospitali[sz]ation)"
)
LIFE_TERMS = re.compile(
    r"(?i)death\s+benefit|maturity\s+benefit|surrender\s+value|sum\s+assured\s+on\s+death"
)
MOTOR_TERMS = re.compile(
    r"(?i)insured\s+declared\s+value|\bIDV\b|own\s+damage|private\s+car|two[\s-]*wheeler"
)
PA_TERMS = re.compile(r"(?i)accidental\s+death|permanent\s+total\s+disab")
TRAVEL_TERMS = re.compile(r"(?i)\btravel|\btrip\b|overseas|passport|baggage")
#: Fixed-benefit products pay a set amount on an event, not the bill, so the
#: claims engine does not apply to them.
BENEFIT_TERMS = re.compile(
    r"(?i)critical\s+illness|hospital\s+(?:daily\s+)?cash|daily\s+cash|lump[\s-]*sum\s+benefit")
HOSPITALISATION = re.compile(r"(?i)hospitali[sz]")
INDEMNITY = re.compile(r"(?i)indemn")

_SPACE = re.compile(r"\s+")


def _clean(text: str, limit: int = 300) -> str:
    return _SPACE.sub(" ", text).strip()[:limit]


@dataclass
class Hit:
    """A value, the page it was read from, and the span that says so."""

    value: object
    page: int
    quote: str


@dataclass
class Document:
    path: Path
    doc_id: str
    pages: list[str]

    @property
    def full(self) -> str:
        return "\n".join(self.pages)

    def page_of(self, offset: int) -> int:
        running = 0
        for i, page in enumerate(self.pages, 1):
            running += len(page) + 1
            if running > offset:
                return i
        return len(self.pages) or 1

    def page_span(self, offset: int) -> tuple[int, int]:
        """(start, end) offsets in ``full`` of the page holding ``offset``."""
        start = 0
        for page in self.pages:
            end = start + len(page)
            if offset <= end:
                return start, end
            start = end + 1
        return start, len(self.full)

    def search(self, pattern: re.Pattern[str], *, window: int = 0):
        """First match, with its page and a quote of the surrounding text.

        The quote never crosses a page boundary, so it can always be found on
        the page the evidence names.
        """
        full = self.full
        m = pattern.search(full)
        if not m:
            return None
        p_lo, p_hi = self.page_span(m.start())
        lo, hi = max(m.start() - window, p_lo), min(m.end() + window, p_hi)
        return m, self.page_of(m.start()), _clean(full[lo:hi])

    def context(self, m: re.Match[str], before: int, after: int) -> str:
        """Raw text around a match, clipped to its page (for condition checks)."""
        lo, hi = self.page_span(m.start())
        return self.full[max(m.start() - before, lo): min(m.end() + after, hi)]

    def search_all(self, pattern: re.Pattern[str], *, window: int = 0, limit: int = 50):
        """Every match, in document order, as (match, page, page-clipped quote)."""
        full = self.full
        for i, m in enumerate(pattern.finditer(full)):
            if i >= limit:
                break
            p_lo, p_hi = self.page_span(m.start())
            lo, hi = max(m.start() - window, p_lo), min(m.end() + window, p_hi)
            yield m, self.page_of(m.start()), _clean(full[lo:hi])


def read_pdf(path: Path, *, max_pages: int = 150) -> Document:
    import pymupdf

    data = path.read_bytes()
    doc = pymupdf.open(stream=data, filetype="pdf")
    pages = [doc[i].get_text("text") for i in range(min(doc.page_count, max_pages))]
    doc.close()
    return Document(path=path, doc_id=hashlib.sha256(data).hexdigest()[:16], pages=pages)


# ------------------------------------------------------------ classification


def classify(doc: Document) -> tuple[str, str]:
    """(line, evidence). Line is health | life | motor | personal_accident |
    unclear | no_text. Decided by content: filenames in this folder lie."""
    full = doc.full
    if len(full.strip()) < 500:
        return "no_text", f"{len(full.strip())} characters of text (scanned or empty)"
    counts = {
        "health": len(HEALTH_TERMS.findall(full)),
        "life": len(LIFE_TERMS.findall(full)),
        "motor": len(MOTOR_TERMS.findall(full)),
        "personal_accident": len(PA_TERMS.findall(full)),
        "travel": len(TRAVEL_TERMS.findall(full)),
        "fixed_benefit": len(BENEFIT_TERMS.findall(full)),
    }
    hosp, indem = len(HOSPITALISATION.findall(full)), len(INDEMNITY.findall(full))
    evidence = ", ".join(f"{k} {v}" for k, v in counts.items()) +         f", hospitalisation {hosp}, indemnity {indem}"
    others = max(v for k, v in counts.items() if k != "health")
    if counts["health"] >= 5 and counts["health"] >= 2 * others:
        return "health", evidence
    # Short indemnity products (top-ups, small covers) state hospitalisation
    # and indemnity without the room-rent vocabulary.
    if hosp >= 5 and indem >= 2 and counts["health"] >= others:
        return "health", evidence
    best = max((k for k in counts if k != "health"), key=counts.get)
    if counts[best] >= 3:
        return best, evidence
    return "unclear", evidence


# --------------------------------------------------------------- the miners

_NUM = r"(?:Rs\.?|INR|₹)\s*([\d][\d,]*(?:\.\d{1,2})?)"


def _money(text: str) -> Decimal | None:
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


#: IRDAI standard exclusion sentences (2020 master circular wording).
EXCL01 = re.compile(
    r"(?is)pre[\s-]*existing\s+disease.{0,250}?(?:expiry|completion)\s+of\s+(\d{1,2})\s*"
    r"(months|years)\s+of\s+continuous\s+coverage")
EXCL02 = re.compile(
    r"(?is)(?:listed|specified|specific)\s+(?:conditions?|diseases?|illness(?:es)?),?\s*"
    r"(?:surger(?:y|ies)\s*/\s*treatments?\s*)?.{0,200}?(?:expiry|completion)\s+of\s+"
    r"(\d{1,2})\s*(months|years)\s+of\s+continuous\s+coverage")
EXCL03 = re.compile(
    r"(?is)(?:within|during\s+the\s+first)\s+(\d{1,3})\s*days\s+(?:from|of)\s+the\s+"
    r"(?:first\s+)?policy\s+(?:commencement|inception|start)")
MATERNITY_WAIT = re.compile(
    r"(?is)maternity.{0,300}?waiting\s+period\s+of\s+(\d{1,2})\s*(months|years)"
    r"|maternity.{0,200}?(?:after|completion\s+of)\s+(\d{1,2})\s*(months|years)\s+of\s+"
    r"continuous\s+coverage")


def _months(number: str, unit: str) -> int:
    n = int(number)
    return n * 12 if unit.lower().startswith("year") else n


#: The list under Excl02 ("f. List of specific diseases/procedures: i. ...").
SPECIFIED_LIST_HEAD = re.compile(
    r"(?i)\blist\s+of\s+(?:the\s+)?specifi(?:c|ed)\s+(?:diseases?|illness(?:es)?|conditions?)"
    r"(?:\s*/\s*(?:procedures?|surgeries|treatments?))?"
    r"|following\s+listed\s+conditions?,?\s+surgeries")
#: Where the list ends: the next standard waiting period or exclusion block.
SPECIFIED_LIST_END = re.compile(
    r"(?i)\bExcl\s?0?[13]\b(?!\d)|\b30[\s-]*days?\s+waiting\s+period|pre[\s-]*existing\s+diseases?\s*"
    r"(?:\(|:|-|–|code)|\bpermanent\s+exclusions?\b|\bstandard\s+exclusions?\b")
#: Conditions IRDAI's standard list and the wordings name. Each pattern maps to
#: the words recorded in ``applies_to``; the engine matches those as
#: substrings of the claim's diagnosis, so synonyms are recorded together and
#: nothing shorter than a specific word is used.
SPECIFIED_VOCAB: list[tuple[re.Pattern[str], tuple[str, ...]]] = [
    (re.compile(p, re.I), terms) for p, terms in (
        (r"\bcataract", ("cataract",)),
        (r"\bglaucoma", ("glaucoma",)),
        (r"\bhernia", ("hernia",)),
        (r"\bhydrocele", ("hydrocele",)),
        (r"\bhysterectomy", ("hysterectomy",)),
        (r"\bfibroids?\b|\bmyoma", ("fibroid", "myoma")),
        (r"\bendometriosis", ("endometriosis",)),
        (r"\bpcod\b|\bpolycystic\s+ovar", ("polycystic ovar", "pcod")),
        (r"\bprostat", ("prostat",)),
        (r"\bh(?:a)?emorrhoids?|\bpiles\b", ("haemorrhoid", "hemorrhoid", "piles")),
        (r"\bfistula", ("fistula",)),
        (r"\bfissure", ("fissure",)),
        # Not bare "sinus": "Pilonidal Sinus" and "Umbilical Sinus" are other things.
        (r"\bsinusitis|\bnasal\s+sinus|\bparanasal\s+sinus", ("sinusitis",)),
        (r"\btonsil", ("tonsil",)),
        (r"\badenoid", ("adenoid",)),
        (r"\bgall\s*(?:bladder|stones?)|\bcholecyst|\bbiliary", ("gall bladder", "gallstone", "cholecyst", "biliary")),
        (r"\b(?:kidney|renal|urinary|ureteric)\s+(?:stones?|calcul)|\burolithiasis|stones?\s+in\s+(?:the\s+)?(?:biliary\s+and\s+)?urinary",
         ("kidney stone", "renal calcul", "urinary calcul", "ureteric calcul", "urolithiasis")),
        (r"\bvaricose", ("varicose",)),
        (r"\bosteoarthritis", ("osteoarthritis",)),
        (r"\bjoint\s+replacement|\barthroplasty", ("joint replacement", "arthroplasty")),
        (r"\bgout\b", ("gout",)),
        (r"\brheumat", ("rheumatoid",)),
        (r"\bspondyl", ("spondylosis", "spondylitis")),
        (r"\bintervertebral\s+dis[ck]|\bdis[ck]\s+prolapse", ("intervertebral disc", "disc prolapse")),
        (r"\b(?:deviated\s+)?nasal\s+septum|\bseptoplasty", ("nasal septum", "septoplasty")),
        (r"\bpancreatitis", ("pancreatitis",)),
        (r"\bthyroid", ("thyroid",)),
        (r"\blipoma", ("lipoma",)),
        (r"\bcurettage", ("curettage",)),
        (r"\bretina", ("retina",)),
        (r"\btympan|\bmastoid", ("tympanoplasty", "mastoid")),
    )
]


#: Attach the Excl02 list to the parsed waiting period. Off on 16 Nov 2026
#: only because Track A's A2 demo example (a hernia repair 20 months into a
#: 24-month wait) becomes "not covered" once the list applies, and the demo
#: script and its tests are Track A's (NEEDS-A in TASKS.md). Measured effect
#: of turning it on: 54 of 74 lists found; 690 of 26,600 basket pairs newly
#: repudiated (results/spec_change_16nov_lists_on.json). Flip, re-run
#: scripts/parse_health_wordings.py and scripts/make_fixtures.py.
ATTACH_SPECIFIED_LISTS = True


EXCEPTED = re.compile(r"(?i)(?:other\s+than|except(?:ing)?|excluding|but\s+not)\s*(?:for\s+)?(?:the\s+)?$")


def specified_list(doc: Document) -> tuple[list[str], Hit] | None:
    """The conditions named in the Excl02 list, or None when no list is found."""
    full = doc.full
    m = SPECIFIED_LIST_HEAD.search(full)
    if not m:
        return None
    end = SPECIFIED_LIST_END.search(full, m.end(), m.end() + 4000)
    window = full[m.end(): end.start() if end else m.end() + 3000]
    terms: list[str] = []
    for rx, words in SPECIFIED_VOCAB:
        # A condition named only as an exception ("other than retinal
        # detachment", "except cataract") is not on the list.
        if any(not EXCEPTED.search(window[max(0, m.start() - 25): m.start()])
               for m in rx.finditer(window)):
            terms.extend(w for w in words if w not in terms)
    if not terms:
        return None
    quote = _clean(full[m.start(): m.start() + 300])
    return terms, Hit(terms, doc.page_of(m.start()), quote)


def waiting_periods(doc: Document) -> list[tuple[WaitingPeriod, Hit]]:
    out: list[tuple[WaitingPeriod, Hit]] = []
    for kind, code, pattern, lo, hi in (
        ("ped", "Excl01", EXCL01, 12, 60),
        ("specific_disease", "Excl02", EXCL02, 6, 48),
    ):
        found = doc.search(pattern)
        if found:
            m, page, quote = found
            months = _months(m.group(1), m.group(2))
            if lo <= months <= hi:
                applies: list[str] = []
                if (kind == "specific_disease" and ATTACH_SPECIFIED_LISTS
                        and (listed := specified_list(doc))):
                    applies = listed[0]
                    quote = f"{quote} | list (p.{listed[1].page}): {listed[1].quote}"[:600]
                out.append((WaitingPeriod(kind=kind, months=months, exclusion_code=code,
                                          applies_to=applies),
                            Hit(months, page, quote)))
    found = doc.search(EXCL03)
    if found:
        m, page, quote = found
        days = int(m.group(1))
        # The engine counts waiting periods in whole months; a 15-day wait
        # cannot be stated without overstating it.
        if 15 <= days <= 120 and days % 30 == 0:
            out.append((WaitingPeriod(kind="initial", months=max(round(days / 30), 1),
                                      exclusion_code="Excl03"), Hit(days, page, quote)))
    found = doc.search(MATERNITY_WAIT)
    if found:
        m, page, quote = found
        number, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        months = _months(number, unit)
        if 9 <= months <= 72:
            out.append((WaitingPeriod(kind="maternity", months=months, exclusion_code="Excl18"),
                        Hit(months, page, quote)))
    return out


ROOM_PCT = re.compile(
    r"(?is)room\s*(?:rent|charges|,\s*boarding).{0,160}?(\d{1,2}(?:\.\d+)?)\s*%\s*of\s+"
    r"(?:the\s+)?sum\s+insured")
ROOM_ABS = re.compile(rf"(?is)room\s*(?:rent|charges).{{0,120}}?{_NUM}\s*(?:/-)?\s*per\s+day")
ROOM_NO_CAP = re.compile(
    r"(?i)no\s+(?:capping|cap|limit|sub[\s-]*limit)s?\s+on\s+room|room\s+rent\s*[:\-]?\s*"
    r"(?:no\s+(?:limit|capping)|up\s*to\s+sum\s+insured|(?:at\s+)?actuals\b)"
    r"|room\s+rent\s*[:\-]?\s*at\s+actual\b|any\s+room\s+category")
ROOM_CATEGORY = re.compile(
    r"(?i)(single\s+private\s+(?:a\.?c\.?\s+)?room|shared\s+room|twin\s+sharing|"
    r"general\s+ward|semi[\s-]*private\s+room)")
ICU_PCT = re.compile(
    r"(?is)(?:\bICU\b|intensive\s+care(?:\s+unit)?).{0,140}?(\d{1,2}(?:\.\d+)?)\s*%\s*of\s+"
    r"(?:the\s+)?sum\s+insured")
ICU_ABS = re.compile(rf"(?is)(?:\bICU\b|intensive\s+care).{{0,120}}?{_NUM}\s*(?:/-)?\s*per\s+day")


#: "2% of the sum insured subject to a maximum of Rs 5,000 per day": the
#: engine's Limit holds one basis, so such a cap cannot be stated faithfully.
RUPEE_MAXIMUM = re.compile(
    r"(?i)^.{0,60}?(?:subject\s+to\s+(?:a\s+)?)?max(?:imum)?\.?\s+(?:of\s+|up\s*to\s+)?"
    r"(?:Rs\.?|INR|₹)")


def room_limits(doc: Document, notes: list[str] | None = None
                ) -> tuple[Hit | None, Hit | None, Hit | None]:
    """(normal room Limit, ICU Limit, room category text)."""
    notes = notes if notes is not None else []
    normal = icu = category = None
    pct = doc.search(ROOM_PCT, window=60)
    absolute = doc.search(ROOM_ABS, window=60)
    no_cap = doc.search(ROOM_NO_CAP, window=60)
    candidates = []
    if pct and RUPEE_MAXIMUM.search(doc.context(pct[0], 0, 80)[len(pct[0].group(0)):]):
        notes.append("room cap is a % of sum insured with a rupee maximum; "
                     "not representable as one limit")
        # The rupee maximum in the same clause is half of the rule, not a cap
        # on its own.
        if absolute and absolute[0].start() <= pct[0].end() + 120:
            absolute = None
        pct = None
    if pct and 0 < Decimal(pct[0].group(1)) <= 5:
        candidates.append((pct[0].start(), Hit(
            Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal(pct[0].group(1)), per="day"),
            pct[1], pct[2])))
    if absolute:
        amount = _money(absolute[0].group(1))
        if amount and 500 <= amount <= 100_000:
            candidates.append((absolute[0].start(), Hit(
                Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per="day"),
                absolute[1], absolute[2])))
    if no_cap:
        candidates.append((no_cap[0].start(), Hit(
            Limit(basis=LimitBasis.NO_LIMIT, per="day"), no_cap[1], no_cap[2])))
    if candidates:
        # The earliest statement in the document is the benefit clause; later
        # mentions are usually plan tables or definitions repeating it.
        normal = min(candidates, key=lambda c: c[0])[1]
    cat = doc.search(ROOM_CATEGORY, window=80)
    if cat:
        category = Hit(_clean(cat[0].group(1), 60), cat[1], cat[2])
    ipct = doc.search(ICU_PCT, window=60)
    if ipct and RUPEE_MAXIMUM.search(doc.context(ipct[0], 0, 80)[len(ipct[0].group(0)):]):
        notes.append("ICU cap is a % of sum insured with a rupee maximum; "
                     "not representable as one limit")
        return normal, None, category
    if ipct and 0 < Decimal(ipct[0].group(1)) <= 10:
        icu = Hit(Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal(ipct[0].group(1)),
                        per="day"), ipct[1], ipct[2])
    else:
        iabs = doc.search(ICU_ABS, window=60)
        if iabs:
            amount = _money(iabs[0].group(1))
            if amount and 1_000 <= amount <= 200_000:
                icu = Hit(Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per="day"),
                          iabs[1], iabs[2])
    return normal, icu, category


CO_PAY = re.compile(r"(?is)co[\s-]*pay(?:ment)?\b.{0,160}?(\d{1,2})\s*%")
NO_CO_PAY = re.compile(r"(?i)no\s+co[\s-]*pay(?:ment)?|co[\s-]*pay(?:ment)?\s*[:\-]?\s*(?:nil|not\s+applicable)")
AGE_ABOVE = re.compile(r"(?i)(?:above|over|exceeding|more\s+than|aged)\s+(?:the\s+age\s+of\s+)?(\d{2})")
#: "whose age at the time of entry is 61 years and above": N and above means
#: older than N - 1, which is how the engine's threshold reads (age > threshold).
AGE_AND_ABOVE = re.compile(
    r"(?is)\bage\b.{0,60}?\b(\d{2})\s*(?:years?|yrs?)?\s*(?:and|or)\s+(?:above|older|more)")
NETWORK_CONDITION = re.compile(
    r"(?i)preferred\s+provider|non[\s-]*network|outside\s+(?:the\s+)?network"
    r"|network\s+(?:hospital|provider)s?\b.{0,40}?(?:not|other\s+than)")
ZONE = re.compile(r"(?i)\bzone\b")
OPTIONAL = re.compile(
    r"(?i)\b(?:optional|opt(?:ed)?\s+(?:for|in)|voluntary|if\s+chosen|at\s+the\s+option"
    r"|options?\b|discount)")
#: A co-pay that applies only in some circumstance the engine cannot see.
CO_PAY_CONDITION = re.compile(
    r"(?i)instead\s+of\s+cashless|reimbursement|consultation|\bif\b|\bwhere\b|in\s+case"
    r"|\bopted\b|\bselect")
#: A percentage that is added to a co-payment set elsewhere: "the applicable
#: Co-payment will increase by 10%" (Care Heart, after age 71), "an additional
#: cumulative co-payment of 10%" (ReAssure 3.0, on late intimation). It is not
#: the rate on every claim. Read in the co-pay span and just before it.
CO_PAY_INCREMENT = re.compile(
    r"(?i)\bincreas(?:e[sd]?|ing)\b|\badditional\b|\bover\s*(?:&|and)\s*above\b")
#: "a Co-payment per Claim (as specified in the Policy Schedule)": the rate is
#: printed on the schedule, which is not published.
CO_PAY_ON_SCHEDULE = re.compile(
    r"(?is)co[\s-]*pay(?:ment)?\b[^.]{0,80}?(?:as\s+)?(?:specified|mentioned|stated|shown)\s+"
    r"(?:in|on)\s+(?:the\s+|your\s+)?(?:policy\s+)?schedule")


#: Where a sentence starts: after a full stop, colon, semicolon, ? or !
#: followed by white space. Clause numbers ("4.1.16. Co-Payment") count too.
SENTENCE_BREAK = re.compile(r"[.:;?!]\s+")


def _sentence_lead(doc: Document, m: re.Match[str], limit: int = 400) -> str:
    """The sentence holding ``m``, from its start up to the matched percentage.

    Clipped to the page and to ``limit`` characters back, so a page with no
    full stop (a table) cannot pull in a condition from far away.
    """
    lo, _ = doc.page_span(m.start())
    start = max(m.start() - limit, lo)
    window = doc.full[start: m.start()]
    breaks = list(SENTENCE_BREAK.finditer(window))
    if breaks:
        window = window[breaks[-1].end():]
    return window + m.group(0)


def co_pay(doc: Document) -> tuple[Hit | None, str | None]:
    found = doc.search(CO_PAY)
    if not found:
        none = doc.search(NO_CO_PAY, window=60)
        if none:
            return Hit(None, none[1], none[2]), "states no co-payment"
        return None, None
    m, page, _ = found
    # The condition usually follows the percentage ("... for insured persons
    # whose age at entry is 61 years and above"), so read well past it.
    quote = _clean(doc.context(m, 80, 260), 420)
    percent = Decimal(m.group(1))
    if not 0 < percent <= 50:
        return None, f"co-pay clause with an implausible {percent}%: {quote[:80]!r}"
    lo, _ = doc.page_span(m.start())
    # The sentence that leads to the percentage, from its own start: a
    # condition or an "additional" can open it well before the word
    # "co-payment" (Care Supreme p. 6: "If the Insured Person takes medical
    # treatment, without first consulting ..., then ... a co-payment of 10%";
    # Aspire: "additional co-payment IF ... higher room category" leading into
    # a table of 10/15/25%).
    lead = _sentence_lead(doc, m)
    if CO_PAY_INCREMENT.search(doc.full[max(m.start() - 40, lo): m.start()] + m.group(0)
                               + " " + lead):
        on_schedule = CO_PAY_ON_SCHEDULE.search(doc.full, max(lo, m.start() - 600), m.start())
        return None, (f"co-payment {percent}% is an increase or additional co-payment on top "
                      "of a rate set elsewhere, not the rate on every claim"
                      + ("; the rate itself is on the policy schedule" if on_schedule else ""))
    if OPTIONAL.search(quote):
        return None, "co-payment is optional (buyer's choice); not a product term"
    if ZONE.search(quote):
        return Hit(CoPay(percent=percent, applies_when="zone_mismatch"), page, quote), None
    if NETWORK_CONDITION.search(quote):
        return None, ("co-payment applies only to treatment outside the insurer's "
                      "network; the engine cannot represent that condition")
    and_above = AGE_AND_ABOVE.search(quote)
    if and_above and 40 <= int(and_above.group(1)) <= 80:
        threshold = int(and_above.group(1)) - 1
        return Hit(CoPay(percent=percent, applies_when=f"age_above_{threshold}",
                         age_threshold=threshold), page, quote), None
    age = AGE_ABOVE.search(quote)
    if age and 40 <= int(age.group(1)) <= 80:
        return Hit(CoPay(percent=percent, applies_when=f"age_above_{age.group(1)}",
                         age_threshold=int(age.group(1))), page, quote), None
    # Only the clause itself decides: the text around the percentage, and the
    # sentence that leads to it from its own start.
    clause = doc.context(m, 120, 120)
    if CO_PAY_CONDITION.search(clause):
        return None, ("co-payment applies only in a stated circumstance "
                      f"(not representable): {_clean(clause, 120)!r}")
    if CO_PAY_CONDITION.search(lead):
        return None, ("co-payment applies only in a stated circumstance "
                      f"(not representable): {_clean(lead, 240)!r}")
    return Hit(CoPay(percent=percent, applies_when="always"), page, quote), None


DEDUCTIBLE = re.compile(rf"(?is)\bdeductible\b.{{0,120}}?{_NUM}")


def deductible(doc: Document) -> tuple[Hit | None, str | None]:
    found = doc.search(DEDUCTIBLE)
    if not found:
        return None, None
    m, page, _ = found
    quote = _clean(doc.context(m, 120, 160), 420)
    amount = _money(m.group(1))
    if amount is None or not 1_000 <= amount <= 2_500_000:
        return None, f"deductible clause without a plausible amount: {quote[:80]!r}"
    if OPTIONAL.search(quote):
        return None, "deductible is optional (buyer's choice); not a product term"
    return Hit(Money(amount=amount), page, quote), None


ROOM_CONTEXT = re.compile(r"(?i)room|associated\s+medical\s+expenses")


def proportionate(doc: Document) -> tuple[Hit | None, Hit | None]:
    """(applies, exempt heads). Same rule as wording_parser, with pages.

    A match counts only with a room (or "associated medical expenses") within
    300 characters: "Booster sum insured will be proportionately reduced" is
    not the room-rent rule.
    """
    found = None
    for m, page, _ in doc.search_all(PROPORTIONATE):
        lo, hi = doc.page_span(m.start())
        near = doc.full[max(m.start() - 300, lo): min(m.end() + 300, hi)]
        if ROOM_CONTEXT.search(near):
            found = (m, page)
            break
    if not found:
        return None, None
    m, page = found
    full = doc.full
    p_lo, p_hi = doc.page_span(m.start())
    window = full[max(m.start() - 500, p_lo): min(m.end() + 1_200, p_hi)]
    applies = Hit(True, page, _clean(full[max(m.start() - 150, p_lo): min(m.end() + 250, p_hi)]))
    cue = EXEMPTION_CUE.search(window)
    if not cue:
        return applies, None
    tail = window[cue.start(): cue.start() + 400]
    heads = [h.value for h, pat in HEAD_SYNONYMS.items() if pat.search(tail)]
    if not heads:
        return applies, None
    return applies, Hit(heads, page, _clean(tail))


#: The 2020 definition of "associated medical expenses" in its negative form,
#: which IRDAI/HLT/REG/CIR/151/06/2020 clause 4 required (p. 1): what the
#: definition may not include is what a proportionate deduction spares. Two
#: wordings of it occur in the corpus:
#:   "'Associated Medical Expenses' does not include cost of pharmacy and
#:   consumables, cost of implants and medical devices and cost of
#:   diagnostics" (Aditya Birla, Star, Oriental), and
#:   "The following expenses shall not be part of 'associate medical
#:   expenses': a. Cost of pharmacy ..." (Care, after the circular's own words).
#: An inclusive definition ("shall include Room Rent, ... investigation and
#: diagnostics ...") lists what IS scaled and is not read here.
AME_SPARED = re.compile(
    r"(?is)(?:associated?\s+medical\s+expenses?\W{0,3}\s*(?:does|do|shall|will)\s+not\s+include"
    r"|expenses\s+(?:shall|are|will)\s+not\s+(?:be\s+)?(?:allowed\s+to\s+be\s+)?part\s+of\s+"
    r"(?:the\s+definition\s+of\s+)?\W{0,2}associated?\s+medical\s+expenses?\W{0,3})")
#: Only the four clause-4 heads are read from the list, by narrow patterns,
#: so a word in the next clause cannot add a head.
AME_HEADS: dict[ChargeHead, re.Pattern[str]] = {
    ChargeHead.PHARMACY: re.compile(r"(?i)pharmac|medicines|drugs"),
    ChargeHead.CONSUMABLES: re.compile(r"(?i)consumable"),
    ChargeHead.IMPLANT: re.compile(r"(?i)implant|medical\s+device"),
    ChargeHead.INVESTIGATION: re.compile(r"(?i)diagnostics?\b"),
}
_AME_LIST_MARK = re.compile(r"\b[a-e]\.\s")
_AME_LIST_END = re.compile(r"\.(?:\s|$)|\s\d{1,2}\.\s|•")
#: The circular's own lettered items ("c. Cost of diagnostics"). In a
#: two-column layout the text layer can move one away from its list (Care
#: Senior Health Advantage, doc 02aa5177, p. 5), so for the circular form the
#: lettered "Cost of" items on the same page are read too.
_AME_LETTERED = re.compile(r"(?m)^\s*[a-e]\.\s*\n?\s*(Cost\s+of\s+[^\n;]{3,60})")

#: IRDAI/HLT/REG/CIR/151/06/2020 clause 7 as wordings carry it: "Proportionate
#: deductions are not applicable for ICU charges" (Aditya Birla), "proportionate
#: deduction shall not be applied on ICU charges" (Oriental ART & Surrogacy).
ICU_CARVE_OUT = re.compile(
    r"(?is)proportionate\s+deductions?\s+(?:are|is|shall|will)\s+not\s+(?:be\s+)?"
    r"appl(?:y|ied|icable)\s+(?:on|for|to|in\s+respect\s+of)\s+(?:the\s+)?"
    r"(?:ICU|intensive\s+care)")


def associated_expenses_spared(doc: Document) -> list[Hit]:
    """Heads the wording's own definition keeps out of associated medical
    expenses (the 2020 form). The first hit carries the heads and the page
    and sentence that say so; any further hit is a lettered item of the same
    list that the text layer placed elsewhere on the page (its own quote).
    Every quote is a contiguous span of its page. Empty when not found."""
    full = doc.full
    for m, page, _ in doc.search_all(AME_SPARED):
        p_lo, p_hi = doc.page_span(m.start())
        raw = full[m.end(): min(m.end() + 220, p_hi)]
        # Blank out "a. " markers at their own length, so that the list end
        # found here is also the end of the list in the page text.
        masked = _AME_LIST_MARK.sub(lambda x: " " * len(x.group(0)), raw)
        end = _AME_LIST_END.search(masked)
        listed = raw[: end.start()] if end else raw
        extra: list[str] = []
        if re.search(r"(?i)part\s+of", m.group(0)):
            extra = [i for i in _AME_LETTERED.findall(full[p_lo:p_hi])
                     if any(p.search(i) for p in AME_HEADS.values())
                     and _clean(i) not in _clean(listed)]
        text = " ".join([listed, *extra])
        heads = [h.value for h, pat in AME_HEADS.items() if pat.search(text)]
        if heads:
            quote = _clean(full[max(m.start() - 40, p_lo): m.end() + len(listed)], 420)
            return [Hit(heads, page, quote), *(Hit(None, page, _clean(i)) for i in extra)]
    return []


def icu_carve_out(doc: Document) -> Hit | None:
    """False, with page and quote, where the wording carries clause 7."""
    found = doc.search(ICU_CARVE_OUT, window=60)
    if not found:
        return None
    _, page, quote = found
    return Hit(False, page, quote)


#: Anchors only: _days scans every number after the anchor and judges each by
#: the direction words that follow it ("before"/"after") and by deadline words.
PRE_HOSP = re.compile(r"(?i)pre[\s-]*hospitali[sz]ation")
POST_HOSP = re.compile(r"(?i)post[\s-]*hospitali[sz]ation")
BONUS = re.compile(r"(?is)(?:cumulative|no[\s-]*claim)\s+bonus.{0,200}?(\d{1,3})\s*%")
DAY_CARE = re.compile(r"(?is)day\s*care\s+(?:procedures?|treatments?).{0,120}?(?:covered|payable|indemnif|shall\s+pay)")
AYUSH = re.compile(r"(?is)\bAYUSH\b.{0,160}?(?:covered|payable|indemnif|shall\s+pay|up\s*to)")
RESTORE = re.compile(r"(?is)(?:restor(?:ation|e)|recharge|refill|reinstatement)\s+(?:of\s+)?(?:the\s+)?sum\s+insured")


#: Claim-submission deadlines share the vocabulary ("reimbursement of post
#: hospitalisation within 15 days of discharge"); they are not cover periods.
DEADLINE = re.compile(r"(?i)reimburs|submi|notif|intimat|\bwithin\b")


DAYS = re.compile(r"(?i)(\d{2,3})\s*days")
_BEFORE_WORDS = r"(?:before|prior|preceding)"
_AFTER_WORDS = r"(?:after|following|discharge)"
#: Direction words immediately after the number ("30 days immediately before")
#: or shortly before it ("treatment prior to admission of 30 days").
DIRECTION = {
    "pre": (re.compile(rf"(?i)^\s*(?:days?\s+)?(?:immediately\s+)?{_BEFORE_WORDS}"),
            re.compile(rf"(?i){_BEFORE_WORDS}[^.]{{0,40}}$")),
    "post": (re.compile(rf"(?i)^\s*(?:days?\s+)?(?:immediately\s+)?(?:{_AFTER_WORDS}|from\s+the\s+date\s+of\s+discharge)"),
             re.compile(rf"(?i){_AFTER_WORDS}[^.]{{0,40}}$")),
}


def _days(doc: Document, which: str, lo: int, hi: int) -> Hit | None:
    """First cover period after a pre- or post-hospitalisation anchor.

    Scans every number after the anchor. A number is rejected when it is a
    claim-submission deadline, or when the direction words around it belong
    to the other period; once the other period's anchor has appeared, a number
    is accepted only with its own direction stated.
    """
    own_after, own_before = DIRECTION[which]
    other = "post" if which == "pre" else "pre"
    wrong_after, wrong_before = DIRECTION[other]
    anchor_pat = PRE_HOSP if which == "pre" else POST_HOSP
    other_pat = POST_HOSP if which == "pre" else PRE_HOSP
    full = doc.full
    for anchor in anchor_pat.finditer(full):
        lo_page, hi_page = doc.page_span(anchor.start())
        start = anchor.start()
        span = full[start: min(start + 240, hi_page)]
        for d in DAYS.finditer(span):
            prefix, suffix = span[: d.start()], span[d.end(1):]
            if DEADLINE.search(prefix[-60:]):
                continue
            # The words right after the number are the strongest evidence of
            # its direction; words before it are weaker and only count when
            # the words after say nothing.
            if wrong_after.search(suffix):
                continue
            if not own_after.search(suffix):
                if wrong_before.search(prefix[-50:]):
                    continue
                stated = own_before.search(prefix[-50:])
                if other_pat.search(prefix[len(anchor.group(0)):]) and not stated:
                    continue
            days = int(d.group(1))
            if lo <= days <= hi:
                q_lo = max(start - 60, lo_page)
                return Hit(days, doc.page_of(start),
                           _clean(full[q_lo: min(start + d.end() + 60, hi_page)]))
    return None


#: A rupee cap on road ambulance: "Road Ambulance: Up to Rs. 750/- per
#: hospitalization", "road ambulance subject to maximum of Rs 2,000/- per
#: hospitalization" (Arogya Sanjeevani). Read for Track A's List I item 67
#: question (16 Nov 2026); the engine does not use it yet.
AMBULANCE = re.compile(
    r"(?is)\b(?:road\s+|emergency\s+)?ambulance\b(?![\s-]*(?:collar|equipment))"
    r"[^.;]{0,160}?"
    r"(?:up\s*to|maximum\s+(?:of\s+)?|max\.?\s+|limited\s+to|limit\s+of|capped\s+at)\s*"
    r"(?:rs\.?|inr|₹|rupees)\s*([\d,]{3,9})(?:\s*/-)?"
    r"(?:[^.;]{0,40}?\bper\s+(hospitali[sz]ation|claim|policy\s+(?:year|period)|admission|event))?")


def ambulance_benefit(doc: Document) -> Hit | None:
    """The first rupee cap on road ambulance, and what it is per."""
    full = doc.full
    for m in AMBULANCE.finditer(full):
        try:
            amount = Decimal(m.group(1).replace(",", ""))
        except InvalidOperation:
            continue
        if not 100 <= amount <= 100000:
            continue
        per = (m.group(2) or "").lower()
        per = ("hospitalisation" if per.startswith("hospital") or per == "admission" else
               "policy_year" if per.startswith("policy") else
               "event" if per in ("claim", "event") else "unstated")
        lo_page, hi_page = doc.page_span(m.start())
        return Hit(Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per=per),
                   doc.page_of(m.start()),
                   _clean(full[max(m.start(), lo_page): min(m.end() + 20, hi_page)]))
    return None


#: Procedure sub-limits that are written per procedure: "Cataract ... Rs 40,000
#: per eye" or "... 10% of sum insured". The name is what the engine matches
#: against a claim's diagnosis.
SUB_LIMIT_PROCEDURES = ["cataract", "hernia", "hysterectomy", "knee replacement",
                        "hip replacement", "joint replacement", "piles",
                        "kidney stone", "gall bladder", "tonsillectomy"]


def sub_limits(doc: Document) -> list[tuple[SubLimit, Hit]]:
    out = []
    for name in SUB_LIMIT_PROCEDURES:
        pat = re.compile(
            rf"(?is)\b{re.escape(name)}\w*\b.{{0,140}}?(?:sub[\s-]*limit|limited\s+to|"
            rf"maximum\s+of|up\s*to|capped\s+at|restricted\s+to)\s*(?:of\s*)?"
            rf"(?:{_NUM}|(\d{{1,2}})\s*%\s*of\s+(?:the\s+)?sum\s+insured)")
        found = doc.search(pat, window=40)
        if not found:
            continue
        m, page, quote = found
        # A flattened table names several procedures before one amount; the
        # amount cannot be attributed to this procedure.
        if sum(n in m.group(0).lower() for n in SUB_LIMIT_PROCEDURES) > 1 or len(
                re.findall(r"(?i)\bup\s*to\s+rs", m.group(0))) > 1:
            continue
        if re.search(r"(?i)\bcategory\b|\bplan\b|\bSI\s*\d|up\s*to\s+SI\b|sum\s+insured\s+"
                     r"(?:of|up\s*to)\s+(?:Rs|\d)", doc.context(m, 0, 80)):
            continue
        others = [n for n in ("hernia", "hysterectomy", "prostat", "stone", "cataract",
                              "piles", "gall") if n not in name and n in m.group(0).lower()]
        if others:
            continue
        if m.group(1):
            amount = _money(m.group(1))
            if not amount or not 5_000 <= amount <= 1_000_000:
                continue
            limit = Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per="event")
        else:
            pct = Decimal(m.group(2))
            if not 0 < pct <= 50:
                continue
            limit = Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=pct, per="event")
        out.append((SubLimit(name=name, limit=limit), Hit(name, page, quote)))
    return out


# ------------------------------------------------------------- product name

PRODUCT_LABEL = re.compile(r"(?i)\bproduct\s+name\s*[:\-–]\s*([^\n|]{3,90})")
QUOTED_NAME = re.compile(
    r"(?i)\bthis\s+[‘'\"“]([^’'\"”\n]{3,50})[’'\"”]\s+(?:policy|product|plan)\b")
TITLE_BEFORE_UIN = re.compile(
    r"([A-Z][A-Za-z0-9&'’.\- ]{2,60}?\b(?:Policy|Plan|Care|Insurance))"
    r"\s*(?:[-–:]\s*)?(?:Policy\s+)?(?:Wordings?|Document|Terms\s*(?:&|and)\s*Conditions)?"
    r"\s*(?:[-–:]\s*)?UIN\b")
_NAME_CUT = re.compile(
    r"(?i)\s*(?:[,:]?\s*product\s+uin\b.*|[,:]?\s*\buin\b.*|\|.*|,\s*[^,]*\b(?:co\.?|company|"
    r"ltd\.?|limited)\b.*)$")
_NAME_JUNK = re.compile(r"(?i)policy\s+number|type\s+of\s+insurance|^\W*$|sum\s+insured")
_STEM_NOISE = re.compile(
    r"(?i)\b(?:cis|customer|information|sheet|policy|wordings?|document|terms|and|"
    r"conditions|effective|from|form|pdf|nb|en|hindi|assets|planpdf|new|updated|"
    r"product|upload|uploaded|master|landingpages|download|center|uploads|public|cms|content|"
    r"dam|nivabupa|maxbupa|healthinsurance|pages|doc|userfiles|file|v|\d{1,2}|"
    r"[0-9a-f]{10}|(?:19|20)\d\d|january|february|march|april|may|june|july|august|"
    r"september|october|november|december|with|logo|sites|default|files)\b")


def _clean_name(raw: str) -> str | None:
    name = re.sub(r"\s+", " ", raw).strip()
    name = _NAME_CUT.sub("", name).strip(" .,:;-–")
    name = re.sub(r"(?i)^.*?\b(?:ltd|limited)\.?\s+", "", name)
    name = re.sub(r"(?i)^policy\s+", "", name).strip()
    if not 3 <= len(name) <= 70 or _NAME_JUNK.search(name):
        return None
    return name


def _name_from_stem(stem: str) -> str | None:
    last = stem.split("__")[-1] if "__" in stem else stem
    if "active-one" in stem:  # Aditya Birla keeps the variant one folder up
        parts = stem.split("__")
        i = parts.index("active-one") if "active-one" in parts else -1
        last = " ".join(parts[i:i + 2]) if i >= 0 else last
    words = re.split(r"[\s_\-().]+", last)
    kept = [w for w in words if w and not _STEM_NOISE.fullmatch(w)]
    if not kept:
        return None
    name = " ".join(w if any(c.isupper() for c in w[1:]) or w.isupper() and len(w) <= 4
                    else w.capitalize() for w in kept)
    return name if len(name) >= 3 else None


def product_name_of(doc: Document, stem: str) -> tuple[str, str, int, str]:
    """A readable product name, with how it was found: (name, method, page, quote).

    Tried in order: the document's own "Product Name:" label; the preamble's
    "This 'X' policy"; a title line just before the UIN on the first page;
    the file name with its storage noise removed. The last resort is the
    file stem itself, said to be so.
    """
    head = doc.full[:8000]
    m = PRODUCT_LABEL.search(head)
    if m and (name := _clean_name(m.group(1))):
        # Aditya Birla publishes Activ One's variants in one folder each and
        # prints only "Activ One" inside; the folder is the only place the
        # variant is named.
        variant = re.search(r"active-one__(MAX|NXT|VIPplus|VIP|VYTL)__", stem)
        if variant and variant.group(1).lower() not in name.lower():
            name = f"{name} {variant.group(1).replace('plus', ' Plus')}"
        return name, "label", doc.page_of(m.start()), _clean(m.group(0))[:160]
    m = QUOTED_NAME.search(head)
    if m and (name := _clean_name(m.group(1))):
        return name, "preamble", doc.page_of(m.start()), _clean(m.group(0))[:160]
    first = doc.pages[0] if doc.pages else ""
    m = TITLE_BEFORE_UIN.search(re.sub(r"\s+", " ", first[:1500]))
    if m and (name := _clean_name(m.group(1))) and len(name.split()) >= 2:
        return name, "title-before-uin", 1, _clean(m.group(0))[:160]
    name = _name_from_stem(stem)
    if name:
        return name, "file-name", 0, stem
    return stem, "file-stem", 0, stem


def _standard_titles() -> dict[str, str]:
    path = Path(__file__).resolve().parents[3] / "data" / "reference" / "irdai_standard_exclusions.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    code_key = next((k for k in rows[0] if "code" in k.lower()), None) if rows else None
    title_key = next((k for k in rows[0] if "title" in k.lower() or "name" in k.lower()), None) if rows else None
    if not code_key or not title_key:
        return {}
    return {r[code_key].strip(): r[title_key].strip() for r in rows}


def _standard_kinds() -> dict[str, str]:
    """Code -> kind ("waiting_period" or "permanent_exclusion") from the reference table."""
    path = Path(__file__).resolve().parents[3] / "data" / "reference" / "irdai_standard_exclusions.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {r["code"].strip(): (r.get("kind") or "").strip() for r in csv.DictReader(fh)}


# A word or two every wording uses in the title of each standard exclusion.
# Used only to find where a clause starts; the code still decides which it is.
EXCLUSION_TITLE_CUES = {
    "Excl01": r"pre[\s-]*existing", "Excl02": r"specifi(?:ed|c)\b",
    "Excl03": r"(?:30|thirty)[\s-]*days?", "Excl04": r"investigation",
    "Excl05": r"rest\s*cure", "Excl06": r"obesity", "Excl07": r"change[\s-]*of[\s-]*gender",
    "Excl08": r"cosmetic", "Excl09": r"hazardous|adventure", "Excl10": r"breach\s+of\s+law",
    "Excl11": r"excluded\s+providers?", "Excl12": r"alcohol",
    "Excl13": r"hydros|establishments?|nature\s+cure",
    "Excl14": r"dietary\s+supplements?", "Excl15": r"refractive", "Excl16": r"unproven",
    "Excl17": r"sterility|infertility", "Excl18": r"maternity",
}
_CUE = {k: re.compile(r"(?i)\b(?:" + v + r")") for k, v in EXCLUSION_TITLE_CUES.items()}
_TRAILING_NUMBERING = re.compile(
    r"(?i)[\s(\[]*(?:\d+(?:\.\d+)*\.?|[ivxlc]{1,6}[.)]|[a-z][.)])\s*$")
_QUOTE_MAX = 400
# A heading that ends the standard list: the clause before it stops there.
_LIST_END = re.compile(r"(?i)\b(?:specific|non[\s-]*standard|other|additional)\s+exclusions?\b")
_TITLE_START = re.compile(r"[.;:)]\s+(?:\d+(?:\.\d+)*\.?\s+|[ivxlc]{1,6}[.)]\s+)?|\n")
_ENDS_WITH_CODE = re.compile(r"(?i)excl\s?\d{2}\s*\)?$")


def _code_of(m: re.Match[str]) -> str:
    return f"Excl{int(m.group(1)):02d}"


def _exclusion_span(full: str, markers: list[re.Match[str]], i: int) -> tuple[int, int, str]:
    """Where the clause for ``markers[i]`` starts and ends, and how that was decided.

    Wordings put the code in three places: before the title ("Excl06 Obesity
    ..."), between title and body ("Obesity (Code- Excl06) Expenses ..."), or
    after the body ("... domestic reasons. (Code- Excl13)"). CIS tables list
    "Title Excl05 Next title Excl06". The clause therefore starts at its own
    title where one is found shortly before the code, else at the code; it
    ends where the next exclusion's title begins, else at the next code.
    """
    m = markers[i]
    code = _code_of(m)
    prev_end = markers[i - 1].end() if i else 0
    nxt = markers[i + 1] if i + 1 < len(markers) else None
    cue = _CUE.get(code)

    start, how = m.start(), "code"
    if cue:
        lo = max(prev_end, m.start() - _QUOTE_MAX)
        before = list(cue.finditer(full, lo, m.start()))
        if before:
            # A title can carry the cue twice ("Hazardous or Adventure sports"):
            # walk back to the first cue of that title.
            k = len(before) - 1
            while k and before[k].start() - before[k - 1].end() <= 40:
                k -= 1
            start, how = before[k].start(), "title-before-code"
            if full[start].islower():
                # Mid-title ("Treatments received in health hydros"): go back to
                # where that title starts, after a full stop, numbering or code.
                lo2 = max(prev_end, start - 120)
                cuts = list(_TITLE_START.finditer(full, lo2, start))
                start = cuts[-1].end() if cuts else lo2
                while start < m.start() and full[start].isspace():
                    start += 1
        elif cue.search(full, m.end(), m.end() + 80):
            how = "title-after-code"

    end = nxt.start() if nxt else len(full)
    if nxt is not None:
        ncue = _CUE.get(_code_of(nxt))
        hit = ncue.search(full, m.end(), nxt.start()) if ncue else None
        if hit:
            end = hit.start()
            if full[end].islower():
                # The next title starts before its cue word ("10. Treatments
                # received in heath hydros"): end at that title's start, or
                # right after this code if no boundary separates them.
                cuts = list(_TITLE_START.finditer(full, max(m.end(), end - 120), end))
                end = cuts[-1].start() + 1 if cuts else m.end()
    stop = _LIST_END.search(full, m.end(), end)
    if stop:
        end = stop.start()
    end = min(end, start + _QUOTE_MAX)
    end = max(end, min(m.end(), len(full)))
    return start, end, how


def exclusions(doc: Document) -> list[tuple[Exclusion, Hit]]:
    titles = _standard_titles()
    kinds = _standard_kinds()
    full = doc.full
    # Every code is a boundary, including insurer-specific ones above Excl18.
    markers = list(STANDARD_EXCLUSION_CODE.finditer(full))
    seen, out = set(), []
    for i, m in enumerate(markers):
        code = _code_of(m)
        if code in seen or not 1 <= int(m.group(1)) <= 18:
            continue
        seen.add(code)
        start, end, _how = _exclusion_span(full, markers, i)
        page = doc.page_of(start)
        quote = _clean(full[start:end], limit=_QUOTE_MAX)
        if not _ENDS_WITH_CODE.search(quote):
            quote = _TRAILING_NUMBERING.sub("", quote)
        out.append((Exclusion(code=code, title=titles.get(code, code), text=quote,
                              is_standard=True,
                              permanent=kinds.get(code) != "waiting_period"),
                    Hit(code, page, quote)))
    return out


# ------------------------------------------------------------- the PolicySpec


@dataclass
class ParseResult:
    spec: PolicySpec | None
    line: str
    line_evidence: str
    fields_found: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    failure: str | None = None
    # How the product name was found: method ("given", "label", "preamble",
    # "title-before-uin", "file-name", "file-stem"), page (0 = not from text), quote.
    product_name_source: tuple[str, int, str] | None = None


def _src(doc: Document, hit: Hit, clause: str | None, value=None) -> Sourced:
    return sourced(hit.value if value is None else value, doc_id=doc.doc_id,
                   page=hit.page, quote=hit.quote or clause or "?", clause_id=clause,
                   extractor=EXTRACTOR)


def assumed_sum_insured() -> Sourced:
    return Sourced(
        value=Money(amount=ASSUMED_SI),
        evidence=[Evidence(doc_id="assumption:retail-si-band", page=1,
                           quote="sum insured is chosen by the buyer and printed only "
                                 "on the policy schedule, which is not published; "
                                 "assumed Rs 5,00,000")],
        confidence=0.0, extractor="assumed:policy-schedule-not-available")


def build_spec(doc: Document, *, insurer: str, product_name: str | None = None,
               source_kind: str = "wording") -> ParseResult:
    line, evidence = classify(doc)
    result = ParseResult(spec=None, line=line, line_evidence=evidence)
    if line != "health":
        result.failure = f"not a health indemnity document ({line}: {evidence})"
        return result

    found = result.fields_found
    if product_name:
        result.product_name_source = ("given", 0, product_name)
    else:
        product_name, how, name_page, name_quote = product_name_of(doc, doc.path.stem)
        result.product_name_source = (how, name_page, name_quote)
    notes = result.notes

    normal, icu, category = room_limits(doc, notes)
    applies, exempt = proportionate(doc)
    spared = associated_expenses_spared(doc)
    icu_off = icu_carve_out(doc)
    cp, cp_note = co_pay(doc)
    ded, ded_note = deductible(doc)
    waits = waiting_periods(doc)
    subs = sub_limits(doc)
    excl = exclusions(doc)
    pre = _days(doc, "pre", 15, 180)
    post = _days(doc, "post", 15, 365)
    amb = ambulance_benefit(doc)
    bonus = next((b for b in doc.search_all(BONUS, window=60)
                  if not re.search(r"(?i)accidental\s+death|disablement", b[2])
                  and not re.search(r"(?i)(?:not\s+exceed|maximum|max\.?|up\s*to|upto|"
                                    r"ceiling|limited\s+to)\s*(?:of\s+)?$",
                                    b[0].group(0)[: -len(b[0].group(1)) - 1])), None)
    for note in (cp_note, ded_note):
        if note:
            notes.append(note)

    def opt(hit: Hit | None, clause: str, reason: str = "not stated in document"):
        if hit is None or hit.value is None:
            return absent(reason)
        found.append(clause)
        return _src(doc, hit, clause)

    co_pay_field = absent(cp_note or "not stated in document")
    if cp is not None and cp.value is not None:
        found.append("co_pay")
        co_pay_field = _src(doc, cp, "co_pay")
    elif cp is not None:
        # The document says there is no co-payment: a stated zero, with its span.
        found.append("co_pay")
        co_pay_field = _src(doc, cp, "co_pay", value=CoPay(percent=Decimal(0), applies_when="always"))

    # The wording states the bonus *rate* per claim-free year. The bonus a
    # customer has *earned* is on their schedule, so it stays absent here.
    bonus_rate_field = absent()
    if bonus:
        pct = Decimal(bonus[0].group(1))
        if 0 < pct <= 100:
            found.append("cumulative_bonus_rate_pct")
            bonus_rate_field = sourced(pct, doc_id=doc.doc_id, page=bonus[1], quote=bonus[2],
                                       clause_id="cumulative_bonus", extractor=EXTRACTOR)
    bonus_field = absent("earned bonus is printed on the policy schedule, not the wording")

    def presence(pattern: re.Pattern[str], clause: str):
        hit = doc.search(pattern, window=40)
        if not hit:
            return absent()
        found.append(clause)
        return sourced(True, doc_id=doc.doc_id, page=hit[1], quote=hit[2],
                       clause_id=clause, extractor=EXTRACTOR)

    if waits:
        found.append("waiting_periods")
        wait_field = Sourced(
            value=[w for w, _ in waits],
            evidence=[Evidence(doc_id=doc.doc_id, page=h.page, clause_id=w.exclusion_code,
                               quote=h.quote or w.kind) for w, h in waits],
            confidence=1.0, extractor=EXTRACTOR)
    else:
        wait_field = sourced([], doc_id=doc.doc_id, page=1,
                             quote="no standard waiting-period sentence found",
                             extractor=EXTRACTOR)
        notes.append("no Excl01/02/03 waiting-period sentence found")

    sub_field = (Sourced(value=[s for s, _ in subs],
                         evidence=[Evidence(doc_id=doc.doc_id, page=h.page, clause_id=s.name,
                                            quote=h.quote) for s, h in subs],
                         confidence=1.0, extractor=EXTRACTOR)
                 if subs else sourced([], doc_id=doc.doc_id, page=1,
                                      quote="no per-procedure sub-limit found",
                                      extractor=EXTRACTOR))
    if subs:
        found.append("sub_limits")
    excl_field = (Sourced(value=[e for e, _ in excl],
                          evidence=[Evidence(doc_id=doc.doc_id, page=h.page, clause_id=e.code,
                                             quote=h.quote) for e, h in excl],
                          confidence=1.0, extractor=EXTRACTOR)
                  if excl else sourced([], doc_id=doc.doc_id, page=1,
                                       quote="no IRDAI standard exclusion code cited",
                                       extractor=EXTRACTOR))
    if excl:
        found.append("exclusions")

    # Eligibility facts (A1's filter_eligible), from parsing/eligibility.py.
    ages = entry_ages(doc)
    si_opts = sum_insured_options(doc)
    mat, mat_note = maternity(doc, any(e.code == "Excl18" for e, _ in excl))
    if mat_note:
        notes.append(mat_note)

    def elig(hit: Hit | None, clause: str, reason: str = "not stated in document"):
        if hit is None:
            return absent(reason)
        found.append(clause)
        return _src(doc, hit, clause)

    if si_opts:
        found.append("sum_insured_options")
        si_field = Sourced(value=si_opts[0],
                           evidence=[Evidence(doc_id=doc.doc_id, page=h.page,
                                              clause_id="sum_insured_options", quote=h.quote)
                                     for h in si_opts[1]],
                           confidence=1.0, extractor=EXTRACTOR)
    else:
        si_field = absent("not stated in document (usually on the prospectus or schedule)")

    uin = UIN.search(doc.full.upper())
    if spared:
        # The wording's own definition (IRDAI 151/06/2020 clause 4 form) says
        # what the deduction spares; it is preferred to heads read near the
        # proportionate clause, which can pick up the ICU carve-out or a
        # neighbouring sentence (Oriental ART read "doctor, icu" that way).
        found.append("proportionate_exempt_heads")
        exempt_field = _src(doc, spared[0], "associated_medical_expenses_definition")
        exempt_field.evidence.extend(
            Evidence(doc_id=doc.doc_id, page=h.page, quote=h.quote,
                     clause_id="associated_medical_expenses_definition")
            for h in spared[1:])
    else:
        exempt_field = (opt(exempt, "proportionate_exempt_heads") if exempt
                        else absent("wording does not name heads exempt from "
                                    "proportionate deduction" if applies else
                                    "not stated in document"))
    spec = PolicySpec(
        insurer=insurer,
        product_name=product_name,
        uin=uin.group(1) if uin else None,
        doc_id=doc.doc_id,
        source_kind=source_kind,
        sum_insured=assumed_sum_insured(),
        cumulative_bonus_pct=bonus_field,
        cumulative_bonus_rate_pct=bonus_rate_field,
        restoration_available=presence(RESTORE, "restoration"),
        deductible=opt(ded, "deductible", ded_note or "not stated in document"),
        co_pay=co_pay_field,
        room_rent=RoomRentRule(
            normal_room=opt(normal, "room_rent"),
            icu=opt(icu, "icu"),
            room_category=opt(category, "room_category"),
            proportionate_deduction_applies=opt(applies, "proportionate_deduction"),
            proportionate_deduction_excluded_heads=exempt_field,
            proportionate_deduction_on_icu_stay=opt(icu_off, "proportionate_icu"),
        ),
        sub_limits=sub_field,
        pre_hospitalisation_days=opt(pre, "pre_hospitalisation_days"),
        post_hospitalisation_days=opt(post, "post_hospitalisation_days"),
        day_care_covered=presence(DAY_CARE, "day_care"),
        ayush_covered=presence(AYUSH, "ayush"),
        domiciliary_covered=absent(),
        ambulance_benefit=opt(amb, "ambulance"),
        waiting_periods=wait_field,
        exclusions=excl_field,
        entry_age_min=elig(ages.get("min"), "entry_age_min"),
        entry_age_max=elig(ages.get("max"), "entry_age_max"),
        child_entry_age_min=elig(ages.get("child_min"), "child_entry_age_min"),
        child_entry_age_max=elig(ages.get("child_max"), "child_entry_age_max"),
        sum_insured_options=si_field,
        maternity_cover=elig(mat.get("cover"), "maternity_cover",
                             mat_note or "not stated in document"),
        maternity_waiting_months=elig(mat.get("waiting_months"), "maternity_waiting_months"),
        maternity_sub_limit=elig(mat.get("sub_limit"), "maternity_sub_limit"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=absent(), emergency_intimation_hours=absent(),
            planned_intimation_hours=absent(), document_submission_days=absent()),
    )
    result.spec = spec
    return result
