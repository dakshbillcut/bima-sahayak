"""Split bundled ombudsman PDFs into individual awards and parse each one.

The bundles hold anywhere from a dozen to several hundred awards with no
machine-readable separator, and the layout changed several times between 2004
and 2023. Rather than assume one template, the splitter anchors on the one
element every era shares: a case or complaint number line, followed within a
few lines by a party block and an award date.

Formats confirmed present in the corpus:

    2004 Ahmedabad   Case No. NIA / 1 / 300      |  Case No. 11.002.0001
    2011 Delhi       Case No.GI/UII/427/10
    2011 Bhubaneswar COMPLAINT NO-11-014-0797
    2013+ modern     AHD-G-047-1314-0365

Header fields are read from the text layer here. The plan notes that
``pdftotext`` detaches labels from values in the modern two-column headers;
where that bites, ``pdf_utils.header_fields_by_position`` re-reads them with
pdfplumber coordinates.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..schemas.award import (
    Award,
    AwardOutcome,
    AwardSection,
    DenialGround,
    InsuranceLine,
    MonetaryMention,
)

# --------------------------------------------------------------- anchors

CASE_NO_LINE = re.compile(
    r"""(?ix)
    ^[^\S\n]*
    (?:complaint|case|comp\.?)\s*
    (?:no\.?|number)\s*
    [-:.]?\s*
    (?P<case>
        [A-Z]{2,4}-[A-Z]-\d{2,3}-\d{4}-\d{3,5}   # AHD-G-047-1314-0365
      | [A-Z]{2,6}\s*/\s*[A-Z0-9]{1,6}\s*/\s*\d{1,5}\s*/\s*\d{2,4}  # GI/UII/427/10
      | [A-Z]{2,6}\s*/\s*\d{1,4}\s*/\s*\d{1,5}   # NIA / 1 / 300
      | \d{2}[.\-/]\d{3}[.\-/]\d{3,5}            # 11.002.0001 or 11-014-0797
      | [A-Z0-9][A-Z0-9./\-]{5,40}
    )
    [^\S\n]*$
    """,
    re.MULTILINE,
)

VS_LINE = re.compile(r"(?im)^\s*(?:vrs?\.?|v/?s\.?|versus)\s*$")
AWARD_DATED = re.compile(
    r"(?i)award\s*dated\s*[:\-]?\s*(?P<d>[0-9]{1,2}(?:st|nd|rd|th)?[\s.\-/]+"
    r"(?:[A-Za-z]+|[0-9]{1,2})[\s.,\-/]+[0-9]{2,4})"
)
AWARD_NO = re.compile(r"(?i)award\s*no\.?\s*[:\-]?\s*([A-Z0-9/\-.]{3,40})")

#: The Insurance Ombudsman Rules 2017 layout, used by every month-wise release
#: from 2019 onward. It opens with a PROCEEDINGS BEFORE banner and places the
#: party block *before* the complaint number -- the reverse of the bound books.
#: That single ordering difference is why the original splitter found 0 awards
#: in 238 files: it required a "Vs" line within 700 characters *after* a case
#: number, and in this layout the "Vs" line has already gone past.
PROCEEDINGS_HEADER = re.compile(r"(?im)^[^\S\n]*PROCEEDINGS\s+BEFORE\b")

#: The same layout signs off "Dated at Bengaluru on 30th July, 2019" rather
#: than "Award dated ...".
DATED_AT = re.compile(
    r"(?i)dated\s+at\s+[A-Za-z ]{3,25}\s+on\s+(?:the\s+)?"
    r"(?P<d>[0-9]{1,2}(?:st|nd|rd|th)?\s*(?:day\s+of\s+)?"
    r"[\s.\-/]*(?:[A-Za-z]+|[0-9]{1,2})[\s.,\-/]+[0-9]{2,4})"
)

#: A complaint number in the head of a 2017-Rules award. Deliberately not
#: anchored to the line start: it routinely shares a line with the order
#: number, as "COMPLAINT NO: BHP-L-008-1920-0087  ORDER NO: IO/BHP/A/LI/...".
RULES2017_CASE = re.compile(
    r"(?i)(?:complaint|ref)\s*no\.?\s*[:\-]?\s*"
    r"(?P<case>[A-Z]{2,4}[-/][-A-Z0-9/]{4,34})"
)

#: "V/S" on its own line is the bound-book convention. The 2017-Rules layout
#: writes the parties inline -- "In the Matter of Mr. DEVARAJ S V/S CANARA
#: HSBC OBC LIFE INSURANCE COMPANY LIMITED" -- so the line-anchored pattern
#: found it in only 34 of 172 awards in one file.
INLINE_VS = re.compile(r"(?i)\s+(?:v\s*/\s*s|vs\.?|v/s\.?|versus)\s+")
POLICY_NO = re.compile(r"(?i)policy\s*(?:no\.?|number)\s*[:\-]?\s*([A-Z0-9/\-]{6,40})")
SUM_INSURED = re.compile(
    r"(?i)sum\s*(?:insured|assured)\s*(?:of)?\s*[:\-]?\s*(?:Rs\.?|INR|₹)?\s*([\d,]+(?:\.\d{1,2})?)"
)
CENTRE = re.compile(
    r"(?im)^\s*(?:office\s+of\s+the\s+insurance\s+ombudsman\s*[,:-]\s*(?P<c1>[A-Za-z ]{3,25})"
    r"|(?P<c2>[A-Z][A-Za-z ]{2,25}?)\s+ombudsman\s+cent(?:er|re))\s*$"
)

# Digest awards are separated by runs of asterisks, dashes or underscores, and
# the next award's centre header often trails the previous block. Both are
# stripped before the outcome is read, because the operative holding is the
# last real sentence and this noise sits after it.
#
# Deliberately a list of individually anchored patterns applied in a loop,
# not one alternation under a '+'. Combining them into a single
# ``(?:a|b|\s)+\Z`` backtracks catastrophically: the branches overlap on
# whitespace, so a tail that fails to match is retried across exponentially
# many partitions and the parse hangs. Each pattern below is anchored and
# bounded, so stripping stays linear.
_TRAILING_NOISE_PATTERNS = [
    # Separator runs. '.' is deliberately excluded: including it swallows the
    # full stop that ends the operative sentence, e.g. "set aside. *****".
    re.compile(r"[\s*=_~#-]{4,}\Z"),
    re.compile(r"\s*\.{4,}\s*\Z"),                                     # dot leaders
    # -----o------ . The trailing dashes are optional because the generic
    # separator rule above may already have eaten them this round.
    re.compile(r"(?i)\s*-{2,}\s*o+\s*-*\s*\Z"),
    re.compile(r"(?i)\s*office\s+of\s+the\s+insurance\s+ombudsman\s*[,:-]?\s*[A-Za-z ]{0,25}\Z"),
    re.compile(r"(?i)\s*[A-Za-z][A-Za-z ]{2,25}\s+ombudsman\s+cent(?:er|re)\s*\Z"),
    re.compile(r"(?i)\s*medi\s*-?\s*claim\s*\Z"),
    # Closing boilerplate. It sits after the operative holding and pushes it
    # out of the tail window the outcome rules read, which alone accounted
    # for several hundred undetermined life awards.
    re.compile(r"(?i)\s*copies\s+of\s+the\s+(?:award|order)\s+(?:is\s+|are\s+)?"
               r"(?:sent\s+|forwarded\s+)?to\s+both\s+the\s+parties\s*\.?\s*\Z"),
    re.compile(r"(?i)\s*(?:the\s+)?compliance\s+of\s+the\s+(?:same|award|order)\s+shall\s+be\s+"
               r"intimated\s+to\s+m[ye]\s+office[A-Za-z ,]*\.?\s*\Z"),
    re.compile(r"(?i)\s*the\s+award\s+shall\s+be\s+implemented\s+within\s+\d+\s+days"
               r"[A-Za-z ,]*\.?\s*\Z"),
    re.compile(r"(?i)\s*(?:dated\s+)?at\s+[A-Za-z ]{3,20}\s+on\s+\d{1,2}[A-Za-z .,/-]{3,20}\Z"),
    re.compile(r"(?i)\s*insurance\s+ombudsman\s*[,.]?\s*[A-Za-z ]{0,20}\Z"),
    re.compile(r"(?i)\s*[A-Za-z ]{3,20}\s+cent(?:er|re)\s*\Z"),
    re.compile(r"(?i)\s*award\s+dated?\s*[:\-]?\s*[0-9][0-9A-Za-z.,/ -]{3,24}\Z"),
    re.compile(r"\s+\Z"),
]


def strip_trailing_noise(text: str, *, max_rounds: int = 12) -> str:
    """Remove separators and the next award's running header from a block."""
    for _ in range(max_rounds):
        before = text
        for pattern in _TRAILING_NOISE_PATTERNS:
            text = pattern.sub("", text)
        if text == before:
            break
    return text.rstrip()
MONEY = re.compile(r"(?i)(?:Rs\.?|INR|₹)\s*([\d][\d,]*(?:\.\d{1,2})?)")

# Insurer names are written a dozen ways; normalise to a canonical form so
# per-insurer statistics are not fragmented across spellings.
INSURER_ALIASES: dict[str, str] = {
    r"new\s*india": "New India Assurance",
    r"united\s*india": "United India Insurance",
    r"oriental": "Oriental Insurance",
    r"national\s*ins": "National Insurance",
    r"star\s*health": "Star Health",
    r"hdfc\s*ergo|hdfc[\s-]*chubb": "HDFC ERGO",
    r"icici\s*lombard": "ICICI Lombard",
    r"bajaj\s*allianz": "Bajaj Allianz",
    r"tata\s*aig": "Tata AIG",
    r"reliance": "Reliance General",
    r"cholamandal?a?m|chola\s*ms": "Cholamandalam MS",
    r"iffco\s*tokio": "IFFCO Tokio",
    r"royal\s*sundaram": "Royal Sundaram",
    r"apollo\s*munich|cigna|manipal": "ManipalCigna / Apollo Munich",
    r"max\s*bupa|niva\s*bupa": "Niva Bupa",
    r"religare|care\s*health": "Care Health",
    r"future\s*generali": "Future Generali",
    r"sbi\s*general": "SBI General",
    r"universal\s*sompo": "Universal Sompo",
    r"aditya\s*birla": "Aditya Birla Health",
    r"life\s*insurance\s*corp|\bLIC\b": "LIC",
}

# Many later awards print an explicit verdict field: "AWARD/ORDER : DISMISSED".
# That is a structured statement of the holding, not prose about it, so it is
# read first and trusted over any sentence in the narrative. It accounts for a
# large share of the life awards the prose rules could not resolve.
AWARD_ORDER_FIELD = re.compile(
    r"(?i)award\s*/\s*order\s*:?\s*-?\s*(?P<verdict>[A-Za-z][A-Za-z ]{2,40})"
)

AWARD_ORDER_VERDICTS: list[tuple[re.Pattern[str], AwardOutcome]] = [
    (re.compile(r"(?i)part(?:ly|ially)\s+allow"), AwardOutcome.PARTIALLY_ALLOWED),
    (re.compile(r"(?i)dismiss|reject|not\s+allow"), AwardOutcome.DISMISSED),
    (re.compile(r"(?i)allow|grant"), AwardOutcome.ALLOWED),
    (re.compile(r"(?i)withdraw"), AwardOutcome.WITHDRAWN),
    # A Recommendation under Rule 16 of the Ombudsman Rules is a mediated
    # proposal that takes effect only if the complainant accepts it, so it is
    # closer to a settlement than to an award. Flagged here because that
    # reading is an interpretation, not something the document states.
    (re.compile(r"(?i)recommendation"), AwardOutcome.SETTLED),
]


# Ordered by specificity: the first match wins, so "partly allowed" must be
# tested before the broader "allowed" phrasings, and mediated settlements
# before the direction-to-pay language they often also contain.
OUTCOME_RULES: list[tuple[AwardOutcome, re.Pattern[str]]] = [
    (AwardOutcome.WITHDRAWN, re.compile(
        r"(?i)complaint\s+is\s+withdrawn|withdrawn\s+by\s+the\s+complainant")),
    (AwardOutcome.SETTLED, re.compile(
        r"(?i)(?:as\s+a\s+result\s+of\s+)?mediation\s+by\s+this\s+forum"
        r"|both\s+the\s+parties\s+mutually\s+agreed"
        r"|grievance?s?\s+(?:thus\s+|was\s+|were\s+)?resolved"
        r"|(?:matter|complaint|claim|dispute)\s+(?:is\s+|was\s+)?(?:amicably\s+)?settled"
        r"|settled\s+(?:out\s+of\s+forum|between\s+the\s+parties)")),
    (AwardOutcome.PARTIALLY_ALLOWED, re.compile(
        r"(?i)part(?:ly|ially)\s+(?:allowed|succeeds?)"
        r"|allowed\s+in\s+part"
        r"|ex[\s-]*gratia"
        r"|complaint\s+is\s+partly")),
    # ",\s*" allowances throughout: "the complaint is, therefore, dismissed."
    # is one of the commonest forms and a plain "complaint is dismissed"
    # pattern misses every one of them.
    (AwardOutcome.DISMISSED, re.compile(
        r"(?i)repudiation\s+(?:is\s+|was\s+|stands?\s+)?(?:upheld|justified|sustained|confirmed)"
        r"|complaint\s*,?\s*(?:is|was|stands?)?\s*,?\s*(?:therefore\s*,?\s*)?(?:hereby\s+)?"
        r"(?:dismissed|rejected|closed"
        r"|not\s+(?:allowed|sustainable|maintainable|tenable|entertainable))"
        r"|complain(?:t|ant)\s+fail(?:s|ed)?\s+to\s+succeed"
        # Measured additions. Each was checked against the 6,377 already-labelled
        # awards first: a pattern that fires on an award labelled something else
        # is a relabelling, not a gain. Three otherwise-tempting candidates were
        # dropped on that test -- "the case was dismissed" appears inside six
        # *allowed* awards, and "devoid of merit" inside seven partially allowed.
        r"|decision\s+of\s+the\s+(?:respondent|insurer|compan(?:y|ies)|O\.?P\.?)"
        r"\s+to\s+(?:repudiate|reject|deny)[^.]{0,40}?(?:is|was|stands?)\s+"
        r"(?:upheld|justified|in\s+order|sustained)"
        r"|cannot\s+be\s+interfered(?:\s+with)?"
        r"|complaint\s*,?\s*(?:therefore\s*,?\s*)?(?:stands?\s+)?fails?\b"
        r"|no\s+relief\s+(?:can\s+be\s+|could\s+be\s+)?(?:granted|given|allowed)"
        r"|without\s+any\s+relief\s+to\s+the\s+complainant"
        r"|complainant\s+did\s+not\s+get\s+any\s+relief"
        r"|(?:action|decision|stand)\s+of\s+the\s+(?:O\.?P\.?|insurer|respondent|compan(?:y|ies))"
        r"\s+.{0,80}?(?:cannot\s+be\s+faulted"
        r"|(?:is|was|stands?)\s+(?:upheld|justified|in\s+order|sustained))"
        r"|(?:respondent|insurer)(?:'s|’s)?\s+decision\s+(?:is|was)\s+justified"
        r"|not\s+(?:entitled|eligible)\s+(?:for|to)\s+any\s+(?:relief|claim)")),
    (AwardOutcome.ALLOWED, re.compile(
        r"(?i)award\s+is\s+passed\s+with\s+a\s+direction"
        r"|direct(?:ed|ion|s)?\s+(?:to\s+)?the\s+(?:insurance\s+)?"
        r"(?:compan(?:y|ies)|insurer|respondent)\s+to\s+(?:make\s+the\s+)?(?:pay|settle)"
        r"|(?:respondent|insurer|compan(?:y|ies))\s+(?:is|was|are|were)\s+directed\s+to\s+(?:pay|settle|reimburse)"
        r"|complaint\s+(?:is\s+)?(?:hereby\s+)?allowed"
        r"|complaint\s+succeeds?"
        r"|repudiation\s+(?:is\s+|was\s+)?(?:hereby\s+)?(?:set\s+aside|not\s+justified"
        r"|held\s+to\s+be\s+bad|not\s+(?:sustainable|tenable|in\s+order))"
        r"|(?:decision|action)\s+of\s+the\s+(?:O\.?P\.?|insurer|respondent|compan(?:y|ies))"
        r"\s+.{0,80}?(?:is|was)\s+set\s+aside"
        r"|an\s+award\s+is\s+(?:hereby\s+)?(?:passed|made)"
        r"|entitled\s+to\s+(?:the\s+)?(?:claim|reimbursement|payment)"
        # Measured additions, same test as above. The first is the largest
        # single gap in the ruleset: "directed to pay Rs 3,827 to the
        # complainant" has no party between "directed" and "to pay", so the
        # rule requiring one missed 155 awards that plainly say the insurer
        # must pay.
        r"|direct(?:ed|s|ion)?\s+(?:it\s+|them\s+|him\s+|her\s+)?to\s+"
        r"(?:pay|settle|reimburse)\b"
        # "set aside repudiation decision of the insurance company" -- the
        # existing rule only reads the other word order.
        r"|set\s+aside\s+(?:the\s+)?(?:impugned\s+)?repudiation"
        r"|set\s+aside\s+(?:the\s+)?(?:repudiation\s+)?decision\s+of\s+the\s+"
        r"(?:insurance\s+)?(?:compan(?:y|ies)|insurer|respondent|O\.?P\.?)"
        r"|complainant\s+is\s+entitled\s+to\s+(?:get|receive|be\s+paid)\b"
        r"|ordered\s+that\s+the\s+(?:admissible\s+)?(?:amount|claim|sum)"
        r"[^.]{0,60}?(?:should\s+be\s+|be\s+|to\s+be\s+)paid")),
]

#: The unambiguous forms of a partial award, and only those.
#:
#: Deliberately narrower than the PARTIALLY_ALLOWED rule in OUTCOME_RULES,
#: which also fires on "ex gratia". An ex-gratia payment is not by itself a
#: partial award — it appears in awards allowed in full with a goodwill sum on
#: top ("an ex-gratia amount of Rs.15,000/- over and above the amount allowed")
#: — and letting it dominate a plain "allowed" match relabelled 28 such awards.
#: An explicit "partly allowed" cannot be read any other way.
EXPLICIT_PARTIAL = re.compile(
    r"(?i)part(?:ly|ially)\s+(?:allowed|succeeds?)"
    r"|allowed\s+in\s+part"
    r"|complaint\s+is\s+partly")

#: How far back from a plain "allowed" match to look for a "partly allowed"
#: one. Wide enough to span the operative passage, narrow enough not to reach
#: the narrative above it.
SAME_PASSAGE_CHARS = 400


GROUND_RULES: list[tuple[DenialGround, re.Pattern[str]]] = [
    (DenialGround.PRE_EXISTING_DISEASE, re.compile(
        r"(?i)pre[\s-]*existing|\bP\.?E\.?D\.?\b")),
    (DenialGround.NON_DISCLOSURE, re.compile(
        r"(?i)non[\s-]*disclosure|suppress(?:ion|ed)|material\s+fact|misrepresent")),
    (DenialGround.WAITING_PERIOD, re.compile(
        r"(?i)waiting\s+period|first\s+thirty\s+days|30\s+days\s+(?:of\s+)?(?:the\s+)?policy")),
    (DenialGround.LATE_INTIMATION, re.compile(
        r"(?i)(?:delay|late)\s+in\s+intimat|intimation\s+was\s+(?:given\s+)?(?:late|delayed)")),
    (DenialGround.LATE_SUBMISSION, re.compile(
        r"(?i)(?:delay|late)\s+(?:in\s+)?(?:submission|lodging|filing)\s+of\s+claim"
        r"|claim\s+.{0,30}\s+time\s+barred|within\s+30\s+days\s+from\s+the\s+date\s+of\s+completion")),
    (DenialGround.NOT_MEDICALLY_NECESSARY, re.compile(
        r"(?i)not\s+(?:medically\s+)?necessa|did\s+not\s+warrant\s+hospitali[sz]ation"
        r"|could\s+have\s+been\s+treated\s+as\s+(?:an\s+)?out[\s-]*patient"
        r"|investigation\s+and\s+evaluation")),
    (DenialGround.ROOM_RENT_PROPORTIONATE, re.compile(
        r"(?i)proportionate\s+deduct|room\s+rent\s+(?:limit|cap|eligibilit)")),
    (DenialGround.SUB_LIMIT, re.compile(r"(?i)sub[\s-]*limit|capped\s+at")),
    (DenialGround.NON_PAYABLE_ITEMS, re.compile(
        r"(?i)non[\s-]*payable\s+item|non[\s-]*medical\s+(?:expense|item)|consumable")),
    (DenialGround.FRAUD_FABRICATED_DOCUMENTS, re.compile(
        r"(?i)fabricat|forged|fake\s+(?:bill|document|cash\s+memo)|bogus")),
    (DenialGround.POLICY_LAPSED, re.compile(
        r"(?i)polic(?:y|ies)\s+(?:had\s+)?lapsed|not\s+in\s+force|premium\s+not\s+paid")),
    (DenialGround.POLICY_EXCLUSION, re.compile(
        r"(?i)exclusion\s+clause|clause\s+4\.\d|specifically\s+excluded|Excl\d{2}")),
    (DenialGround.OUTSIDE_SCOPE, re.compile(
        r"(?i)beyond\s+the\s+scope|not\s+maintainable\s+before\s+this\s+forum")),
]

CLAUSE_CITED = re.compile(
    r"(?i)(?:clause|condition|exclusion)\s+(?:no\.?\s*)?(\d+(?:\.\d+)*[a-z]?|Excl\d{2})"
)

# Narrative sections, in the order they appear. Boundaries are soft: many
# awards run the facts and the complainant's case together.
SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("complainant_contention", re.compile(
        r"(?i)(?:it\s+is\s+stated\s+by\s+the\s+complainant"
        r"|complainant\s+(?:has\s+)?stated"
        r"|case\s+of\s+the\s+complainant"
        r"|brief\s+facts?\s+of\s+the\s+case)")),
    ("insurer_reply", re.compile(
        r"(?i)(?:in\s+the\s+(?:counter|reply|SCN)"
        r"|representative\s+of\s+the\s+compan"
        r"|insurer(?:'s)?\s+(?:reply|contention|submission)"
        r"|respondent\s+(?:stated|submitted|contended)"
        r"|self[\s-]*contained\s+note)")),
    ("hearing", re.compile(
        r"(?i)(?:in\s+the\s+hearing|during\s+(?:the\s+)?hearing"
        r"|both\s+the\s+parties\s+(?:were\s+)?(?:present|heard))")),
    ("observations", re.compile(
        r"(?i)(?:observations?\s*(?:and|&)\s*conclusions?"
        r"|after\s+(?:analy[sz]ing|considering|due\s+consideration)"
        r"|i\s+have\s+(?:considered|perused|gone\s+through)"
        r"|documents?\s+perused)")),
    ("award", re.compile(
        r"(?im)(?:^\s*AWARD\s*$"
        r"|accordingly\s+an?\s+award\s+is\s+passed"
        r"|in\s+the\s+result\s*,)")),
]


# ----------------------------------------------------------------- helpers


def _to_decimal(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", "").strip())
    except (InvalidOperation, AttributeError):
        return None


def _parse_date(raw: str) -> date | None:
    """Award dates appear as 04.10.2004, 11.7.2011, 10th Day of Oct., 2011."""
    cleaned = re.sub(r"(?i)\b(\d{1,2})(st|nd|rd|th)\b", r"\1", raw)
    cleaned = re.sub(r"(?i)\bday\s+of\b", " ", cleaned)
    cleaned = re.sub(r"[.,]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for fmt in ("%d %m %Y", "%d %B %Y", "%d %b %Y", "%d %m %y",
                "%d %B %y", "%d %b %y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            parsed = datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
        # Two-digit years land in the 1900s by default; these awards are 2000s.
        if parsed.year < 1980:
            parsed = parsed.replace(year=parsed.year + 100)
        return parsed
    return None


def normalise_insurer(name: str | None) -> str | None:
    if not name:
        return None
    for pattern, canonical in INSURER_ALIASES.items():
        if re.search(pattern, name, re.I):
            return canonical
    return None


def classify_outcome(text: str) -> tuple[AwardOutcome, str | None]:
    """Read the outcome from the operative part of the award.

    Only the tail is searched. The narrative quotes the insurer's position at
    length, and phrases like 'repudiation is upheld' appear there as reported
    argument rather than as the ombudsman's holding; scanning the whole text
    inverts the label on a meaningful share of awards.
    """
    clean = strip_trailing_noise(text)
    tail = clean[-2500:] if len(clean) > 2500 else clean

    # A printed "AWARD/ORDER : DISMISSED" field states the holding outright.
    # Prefer it over any inference from prose: it is the ombudsman's own
    # summary, and the narrative above it recites both parties' positions.
    # Take the last occurrence: a bundle's running header can repeat the label
    # above the award it belongs to.
    verdicts = AWARD_ORDER_FIELD.findall(clean)
    if verdicts:
        verdict = verdicts[-1].strip()
        for pattern, outcome in AWARD_ORDER_VERDICTS:
            if pattern.search(verdict):
                return outcome, f"AWARD/ORDER : {verdict}"

    # Two competing considerations, resolved in this order:
    #
    #   position     the award recites the insurer's position before
    #                overturning it, so the *latest* holding is the real one.
    #                Labelling by the first match inverts those awards.
    #   specificity  "partly allowed" also matches the broader "allowed"
    #                pattern, and both end at the same character. When ends
    #                tie, the more specific rule (earlier in OUTCOME_RULES)
    #                must win.
    #
    # Ranking on (match end, -rule index) satisfies both.
    best: tuple[int, int] | None = None
    chosen: tuple[AwardOutcome, str] | None = None
    for rank, (outcome, pattern) in enumerate(OUTCOME_RULES):
        matches = list(pattern.finditer(tail))
        if not matches:
            continue
        match = matches[-1]
        key = (match.end(), -rank)
        if best is None or key > best:
            best = key
            start = max(match.start() - 90, 0)
            chosen = (outcome, tail[start:match.end() + 90].strip())

    if chosen is None:
        return AwardOutcome.UNKNOWN, None

    # "Partly allowed" is a refinement of "allowed", not a rival to it. A
    # generic "directed to pay" sitting a sentence later in the same operative
    # passage corroborates a partial award; it does not upgrade it to a full
    # one. Ranking on position alone let it do exactly that, and nine awards
    # reading "complaint partially succeeds and directed to pay Rs.7,250/-"
    # were relabelled as fully allowed the moment the broader rule was added.
    #
    # Bounded to the same passage on purpose, and to the unambiguous phrasings
    # only: see EXPLICIT_PARTIAL for why "ex gratia" is not one of them.
    if chosen[0] is AwardOutcome.ALLOWED:
        window_start = max(best[0] - SAME_PASSAGE_CHARS, 0)
        partial = EXPLICIT_PARTIAL.search(tail, window_start, best[0])
        if partial:
            start = max(partial.start() - 90, 0)
            return (AwardOutcome.PARTIALLY_ALLOWED,
                    tail[start:partial.end() + 90].strip())
    return chosen


def classify_grounds(text: str) -> list[DenialGround]:
    return [ground for ground, pattern in GROUND_RULES if pattern.search(text)]


#: Cue words that identify what a rupee figure represents.
ROLE_HINTS: list[tuple[str, re.Pattern[str]]] = [
    ("billed", re.compile(
        r"(?i)incurred|expenditure|bill(?:ed|s)?\b|spent|total\s+claim|claimed\s+(?:an\s+)?amount")),
    ("awarded", re.compile(
        r"(?i)award|direct(?:ed|ion)|payable|to\s+pay|settle(?:d|ment)\s+(?:of|at|for)"
        r"|agreed\s+for\s+payment")),
    ("sum_insured", re.compile(r"(?i)sum\s+(?:insured|assured)")),
    ("deducted", re.compile(r"(?i)deduct|disallow|repudiat|reject")),
    ("premium", re.compile(r"(?i)premium")),
]


def extract_amounts(text: str) -> list[MonetaryMention]:
    """Pull rupee figures with their context and the role each figure plays.

    The role is assigned by proximity, not by rule order. An award routinely
    states the billed amount, the sum insured and the awarded amount within a
    couple of sentences of one another, so a fixed-priority scan over a wide
    window labels every figure with whichever cue happens to rank first. The
    cue nearest the figure is the one that actually governs it.
    """
    out: list[MonetaryMention] = []
    for match in MONEY.finditer(text):
        amount = _to_decimal(match.group(1))
        if amount is None or amount <= 0:
            continue

        lo, hi = max(match.start() - 130, 0), min(match.end() + 90, len(text))
        window = text[lo:hi]
        pos = match.start() - lo  # where the figure sits inside the window

        best_role, best_distance = "unknown", None
        for rank, (role, pattern) in enumerate(ROLE_HINTS):
            for cue in pattern.finditer(window):
                # Distance from the figure to the nearest edge of the cue.
                distance = 0 if cue.start() <= pos <= cue.end() else min(
                    abs(pos - cue.end()), abs(cue.start() - pos)
                )
                # Rank breaks ties so the ordering above still decides when
                # two cues are equidistant.
                key = (distance, rank)
                if best_distance is None or key < best_distance:
                    best_role, best_distance = role, key

        out.append(MonetaryMention(
            amount=amount,
            context=re.sub(r"\s+", " ", window).strip(),
            role=best_role,
        ))
    return out


def split_sections(text: str) -> list[AwardSection]:
    """Locate narrative sections by their first marker, in document order."""
    hits: list[tuple[int, str]] = []
    for name, pattern in SECTION_PATTERNS:
        match = pattern.search(text)
        if match:
            hits.append((match.start(), name))
    hits.sort()

    sections: list[AwardSection] = []
    if hits and hits[0][0] > 0:
        sections.append(AwardSection(
            name="facts", text=text[: hits[0][0]].strip(),
            char_start=0, char_end=hits[0][0]))
    for i, (start, name) in enumerate(hits):
        end = hits[i + 1][0] if i + 1 < len(hits) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append(AwardSection(
                name=name, text=body, char_start=start, char_end=end))
    return sections


# ------------------------------------------------------------- the splitter


@dataclass
class _Candidate:
    start: int
    case_no: str


def _find_award_starts(text: str) -> list[_Candidate]:
    """Case-number lines that really begin an award.

    A case number alone is not enough: contents pages and cross-references
    also carry one. A genuine award opens a party block, so a 'Vs' line or an
    award date must follow within a short window.
    """
    candidates: list[_Candidate] = []
    for match in CASE_NO_LINE.finditer(text):
        window = text[match.end(): match.end() + 700]
        if VS_LINE.search(window) or AWARD_DATED.search(window):
            case_no = re.sub(r"\s+", "", match.group("case"))
            candidates.append(_Candidate(match.start(), case_no))

    # The 2017-Rules layout, which the case-number scan above cannot see. Its
    # banner is unambiguous and appears once per award, so it is the anchor,
    # and the complaint number is read forward from it rather than backward.
    # The banner is taken as sufficient on its own. Requiring a complaint
    # number or a standalone "Vs" line as corroboration dropped 124 of 172
    # awards in one file, because this layout varies the complaint-number
    # shape and writes the parties inline. The banner text is distinctive
    # enough that it does not appear away from an award start: across the
    # month-wise corpus the smallest gap between two banners is several
    # thousand characters, so there is nothing for a stricter rule to protect
    # against.
    for match in PROCEEDINGS_HEADER.finditer(text):
        window = text[match.start(): match.start() + 1500]
        case_match = RULES2017_CASE.search(window)
        case_no = (re.sub(r"\s+", "", case_match.group("case"))
                   if case_match else "")
        candidates.append(_Candidate(match.start(), case_no))

    candidates.sort(key=lambda c: c.start)

    # Collapse near-duplicates: a repeated running header can match twice, and
    # a 2017-Rules banner can sit within 400 characters of a case-number hit
    # for the same award.
    deduped: list[_Candidate] = []
    for cand in candidates:
        if deduped and cand.start - deduped[-1].start < 400:
            if not deduped[-1].case_no and cand.case_no:
                deduped[-1] = cand          # keep whichever carries a number
            continue
        deduped.append(cand)
    return deduped


def parse_document(path: Path, *, min_chars: int = 400) -> list[Award]:
    """Split one bundled PDF into awards and parse each."""
    # Imported here: the appeal screen uses classify_grounds on a laptop
    # where pymupdf is optional (A8 part 2, clean unpack).
    import pymupdf

    doc = pymupdf.open(path)
    page_texts = [doc[i].get_text("text") for i in range(doc.page_count)]
    doc.close()

    text = "\n".join(page_texts)
    # Offset of each page start, so an award can be traced back to a page.
    page_offsets: list[int] = []
    running = 0
    for page_text in page_texts:
        page_offsets.append(running)
        running += len(page_text) + 1

    starts = _find_award_starts(text)
    if not starts:
        return []

    centre_index = _centre_index(text)

    awards: list[Award] = []
    for i, cand in enumerate(starts):
        end = starts[i + 1].start if i + 1 < len(starts) else len(text)
        block = strip_trailing_noise(text[cand.start:end].strip())
        if len(block) < min_chars:
            continue

        page_start = sum(1 for off in page_offsets if off <= cand.start)
        warnings: list[str] = []
        head = block[:1200]

        date_match = AWARD_DATED.search(block) or DATED_AT.search(block)
        award_date = _parse_date(date_match.group("d")) if date_match else None
        if date_match and award_date is None:
            warnings.append(f"unparsed award date: {date_match.group('d')!r}")

        complainant = insurer = None
        vs_match = VS_LINE.search(head)
        if vs_match is None:
            # 2017-Rules layout: the parties sit on one line around "V/S".
            inline = INLINE_VS.search(head)
            if inline:
                line_start = head.rfind("\n", 0, inline.start()) + 1
                line_end = head.find("\n", inline.end())
                line_end = len(head) if line_end < 0 else line_end
                left = head[line_start:inline.start()].strip()
                right = head[inline.end():line_end].strip()
                left = re.sub(r"(?i)^(?:in\s+the\s+matter\s+of|case\s+of)\s*[:\-]?\s*",
                              "", left)
                left = re.sub(r"[.\u2026]{2,}.*$", "", left).strip()
                right = re.sub(r"[.\u2026]{2,}.*$", "", right).strip()
                if left and right:
                    complainant, insurer = left[:120], right[:120]
        if vs_match:
            before = [ln.strip() for ln in head[:vs_match.start()].splitlines() if ln.strip()]
            after = [ln.strip() for ln in head[vs_match.end():].splitlines() if ln.strip()]
            if before:
                complainant = re.sub(r"(?i)^in\s+the\s+matter\s+of\s+", "", before[-1])
            if after:
                insurer = after[0]
        elif complainant is None:
            warnings.append("no Vs line found; parties not extracted")

        centre_match = CENTRE.search(head)
        policy_match = POLICY_NO.search(block)
        si_match = SUM_INSURED.search(block)
        award_no_match = AWARD_NO.search(head)

        outcome, evidence = classify_outcome(block)
        if outcome is AwardOutcome.UNKNOWN:
            warnings.append("outcome not determined from the operative text")

        amounts = extract_amounts(block)
        awarded = next((a.amount for a in reversed(amounts) if a.role == "awarded"), None)

        digest = hashlib.sha1(
            f"{path.name}|{cand.case_no}|{cand.start}".encode()
        ).hexdigest()[:16]

        awards.append(Award(
            award_id=digest,
            source_doc=path.name,
            source_page_start=page_start,
            case_no=cand.case_no,
            award_no=award_no_match.group(1) if award_no_match else None,
            # Prefer a header inside the block; fall back to the running
            # header in force at this point in the document.
            centre=_centre_name(centre_match) or _centre_at(centre_index, cand.start),
            complainant=complainant,
            insurer=insurer,
            insurer_normalised=normalise_insurer(insurer),
            line=_line_from_filename(path.name),
            award_date=award_date,
            policy_no=policy_match.group(1) if policy_match else None,
            sum_insured=_to_decimal(si_match.group(1)) if si_match else None,
            sections=split_sections(block),
            full_text=block,
            outcome=outcome,
            outcome_evidence=evidence,
            denial_grounds=classify_grounds(block),
            clauses_cited=sorted(set(CLAUSE_CITED.findall(block))),
            amounts=amounts,
            awarded_amount=awarded,
            parse_warnings=warnings,
        ))
    return awards


#: Centre names are spelled several ways across bundles; fold the variants so
#: per-centre counts are not split three ways.
CENTRE_ALIASES = {
    "bhubneshwar": "Bhubaneswar",
    "bhubaneshwar": "Bhubaneswar",
    "bhubaneswer": "Bhubaneswar",
    "cochin": "Kochi",
    "ernakulam": "Kochi",
    "calcutta": "Kolkata",
    "kolkatta": "Kolkata",
    "madras": "Chennai",
    "bombay": "Mumbai",
    "bangalore": "Bengaluru",
    "new delhi": "Delhi",
}


def _centre_name(match: re.Match[str] | None) -> str | None:
    if match is None:
        return None
    raw = (match.group("c1") or match.group("c2") or "").strip().title()
    return CENTRE_ALIASES.get(raw.lower(), raw) or None


def _centre_index(text: str) -> list[tuple[int, str]]:
    """Every centre header in the document, with its character offset.

    The centre is printed as a running page header, so it usually sits
    *outside* the award block the splitter cuts. Searching within the block
    finds it for about 1% of awards. Indexing the whole document and taking
    the nearest preceding header attributes the rest correctly.
    """
    out: list[tuple[int, str]] = []
    for match in CENTRE.finditer(text):
        name = _centre_name(match)
        if name:
            out.append((match.start(), name))
    return out


def _centre_at(index: list[tuple[int, str]], offset: int) -> str | None:
    """The centre in force at a character offset: the nearest header before it."""
    found = None
    for pos, name in index:
        if pos > offset:
            break
        found = name
    return found


def _line_from_filename(name: str) -> InsuranceLine:
    lowered = name.lower()
    if "mediclaim" in lowered or "health" in lowered:
        return InsuranceLine.HEALTH
    if "fire" in lowered:
        return InsuranceLine.FIRE
    if "marine" in lowered:
        return InsuranceLine.MARINE
    if "motor" in lowered or "vehicle" in lowered:
        return InsuranceLine.MOTOR
    if any(k in lowered for k in ("lic__", "death", "maturity", "survival", "selling", "life")):
        return InsuranceLine.LIFE
    if "misc" in lowered:
        return InsuranceLine.MISC
    return InsuranceLine.UNKNOWN
