"""Parse the IRDAI Customer Information Sheet into a PolicySpec.

The CIS is the highest-value parse target in the project. IRDAI mandates one
on every health policy in a fixed tabular template, so a single parser
generalises across insurers in a way that no wording parser can. It states the
sum insured, sub-limits, deductibles, waiting periods, an exclusions summary
and the claims procedure: most of what the claims engine needs, in a table,
instead of buried in 66 pages of prose.

Strategy is layout-first, prose-second. ``pdfplumber`` recovers the table grid
and the row labels are matched against the mandated field names. Where the
table extraction fails, or a row is a free-text paragraph rather than a value,
the same text is handed to the regex layer below. Whatever the route, every
value carries the page it came from, because a PolicySpec field cannot be
constructed without evidence.

This module deliberately does *not* call a language model. It is the
regex/layout baseline at the bottom of the A2 extraction ladder, and it has to
be beatable by design so the ladder measures something.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pdfplumber

from ..schemas.build import absent, sourced
from ..schemas.policy_spec import (
    ClaimsProcedure,
    CoPay,
    Limit,
    LimitBasis,
    Money,
    PolicySpec,
    RoomRentRule,
    WaitingPeriod,
)

# --- amounts ---------------------------------------------------------------
# Indian wordings mix lakh/crore words with digits, and use both the Indian
# digit grouping (1,00,000) and the international one (100,000).
_NUM = r"(?:Rs\.?|INR|₹)?\s*([\d][\d,]*(?:\.\d{1,2})?)"
LAKH = re.compile(rf"{_NUM}\s*(lakh|lac|lakhs|crore|cr)\b", re.I)
PLAIN_AMOUNT = re.compile(_NUM)
PERCENT = re.compile(r"([\d]+(?:\.\d+)?)\s*%")

# --- CIS row labels, as mandated ------------------------------------------
# Order is significant: _classify_label takes the first match, so narrower
# patterns must come first. Many sheets label one row "Room rent and ICU
# charges", which both the ICU and the room-rent pattern match; ICU is the
# more specific reading and the engine uses a separate ICU cap.
ROW_PATTERNS: dict[str, re.Pattern[str]] = {
    "sum_insured": re.compile(r"(?i)\bsum\s+insured\b"),
    "icu": re.compile(r"(?i)\bicu\b|intensive\s+care"),
    "room_rent": re.compile(r"(?i)room\s*(?:rent|category|charges)|daily\s+room"),
    "co_pay": re.compile(r"(?i)co[\s-]*pay(?:ment)?"),
    "deductible": re.compile(r"(?i)deductible"),
    "sub_limits": re.compile(r"(?i)sub[\s-]*limit|disease\s+wise\s+limit"),
    "waiting_ped": re.compile(r"(?i)pre[\s-]*existing"),
    "waiting_specific": re.compile(r"(?i)specific\s+(?:disease|illness|treatment)|specified\s+disease"),
    "waiting_initial": re.compile(r"(?i)initial\s+waiting|first\s+30\s+days|30\s+days\s+waiting"),
    "waiting_maternity": re.compile(r"(?i)maternity"),
    "pre_hosp": re.compile(r"(?i)pre[\s-]*hospitali[sz]ation"),
    "post_hosp": re.compile(r"(?i)post[\s-]*hospitali[sz]ation"),
    "day_care": re.compile(r"(?i)day\s*care"),
    "ayush": re.compile(r"(?i)\bayush\b|ayurveda|homeopathy"),
    "domiciliary": re.compile(r"(?i)domiciliary"),
    "cumulative_bonus": re.compile(r"(?i)cumulative\s+bonus|no\s+claim\s+bonus|\bncb\b"),
    "restoration": re.compile(r"(?i)restor(?:ation|e)|refill|recharge"),
    "claims_procedure": re.compile(r"(?i)claim(?:s)?\s+procedure|how\s+to\s+claim|intimation"),
    "exclusions": re.compile(r"(?i)exclusion"),
}

UIN = re.compile(r"\b([A-Z]{3,5}(?:HL|HI|PA|TI)[A-Z]{0,3}\d{5}V\d{6})\b")
PRODUCT_NAME = re.compile(r"(?im)^\s*(?:product\s+name|name\s+of\s+(?:the\s+)?product)\s*[:\-]?\s*(.+)$")

MONTHS_PHRASE = re.compile(
    r"(?i)(\d{1,3})\s*(month|months|year|years|yrs?|day|days)\b"
)
NOT_COVERED = re.compile(r"(?i)\bnot\s+(?:covered|applicable|payable)\b|\bnil\b|\bno\b\s*$")
NO_LIMIT_PHRASE = re.compile(
    r"(?i)no\s+(?:sub[\s-]*)?limit|upto\s+sum\s+insured|up\s+to\s+sum\s+insured"
    r"|actual|at\s+actuals|no\s+cap[p]?ing|no\s+room\s+rent\s+(?:limit|capping)"
)
PROPORTIONATE = re.compile(
    r"(?i)proportionate\s+(?:deduction|deductible|payment)|proportionately\s+reduc"
)


def to_amount(text: str) -> Decimal | None:
    """Parse a rupee figure, expanding lakh/crore."""
    lakh = LAKH.search(text)
    if lakh:
        try:
            base = Decimal(lakh.group(1).replace(",", ""))
        except InvalidOperation:
            return None
        unit = lakh.group(2).lower()
        multiplier = Decimal(10_000_000) if unit.startswith(("crore", "cr")) else Decimal(100_000)
        return base * multiplier

    plain = PLAIN_AMOUNT.search(text)
    if not plain:
        return None
    try:
        return Decimal(plain.group(1).replace(",", ""))
    except InvalidOperation:
        return None


def to_months(text: str) -> int | None:
    """Normalise '48 months', '4 years', '30 days' to months."""
    match = MONTHS_PHRASE.search(text)
    if not match:
        return None
    value, unit = int(match.group(1)), match.group(2).lower()
    if unit.startswith("year") or unit.startswith("yr"):
        return value * 12
    if unit.startswith("day"):
        return max(round(value / 30), 0)
    return value


def parse_limit(text: str) -> Limit | None:
    """Read a room-rent style cap: a flat amount, a percent of SI, or none."""
    if NO_LIMIT_PHRASE.search(text):
        return Limit(basis=LimitBasis.NO_LIMIT, per="day")

    percent = PERCENT.search(text)
    if percent and re.search(r"(?i)sum\s+insured|\bsi\b", text):
        try:
            return Limit(
                basis=LimitBasis.PCT_SUM_INSURED,
                percent=Decimal(percent.group(1)),
                per="day",
            )
        except InvalidOperation:
            return None

    amount = to_amount(text)
    if amount is not None and amount > 0:
        return Limit(basis=LimitBasis.ABSOLUTE, amount=amount, per="day")
    return None


# --------------------------------------------------------------------- rows


@dataclass
class CisRow:
    """One label/value pair recovered from the CIS, with its page."""

    label: str
    value: str
    page: int
    field: str | None = None


@dataclass
class CisDocument:
    doc_id: str
    path: Path
    rows: list[CisRow] = field(default_factory=list)
    uin: str | None = None
    product_name: str | None = None
    insurer: str | None = None
    full_text: str = ""
    warnings: list[str] = field(default_factory=list)

    def find(self, field_name: str) -> CisRow | None:
        for row in self.rows:
            if row.field == field_name:
                return row
        return None


def _classify_label(label: str) -> str | None:
    """Map a printed row label to a PolicySpec field.

    Longest-pattern-wins is not available here, so the ordering in
    ROW_PATTERNS matters: 'ICU' must be tested before the broader room-rent
    pattern, since many sheets label the row "Room rent and ICU charges".
    """
    for field_name, pattern in ROW_PATTERNS.items():
        if pattern.search(label):
            return field_name
    return None


def read_cis(path: Path, *, max_pages: int = 30) -> CisDocument:
    """Extract label/value rows from a CIS PDF, layout first."""
    doc_id = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    out = CisDocument(doc_id=doc_id, path=path)
    text_parts: list[str] = []

    with pdfplumber.open(path) as pdf:
        for page_no, page in enumerate(pdf.pages[:max_pages], start=1):
            page_text = page.extract_text() or ""
            text_parts.append(page_text)

            for table in page.extract_tables() or []:
                for raw_row in table:
                    cells = [(c or "").strip().replace("\n", " ") for c in raw_row]
                    cells = [c for c in cells if c]
                    if len(cells) < 2:
                        continue
                    # The mandated template is label-then-value, but several
                    # insurers prepend a serial number column.
                    label = cells[0]
                    if re.fullmatch(r"\d{1,2}[.)]?", label) and len(cells) >= 3:
                        label, value = cells[1], " ".join(cells[2:])
                    else:
                        value = " ".join(cells[1:])
                    out.rows.append(
                        CisRow(label=label, value=value, page=page_no,
                               field=_classify_label(label))
                    )

    out.full_text = "\n".join(text_parts)
    uin = UIN.search(out.full_text.upper())
    out.uin = uin.group(1) if uin else None
    name = PRODUCT_NAME.search(out.full_text)
    out.product_name = name.group(1).strip() if name else None

    if not out.rows:
        out.warnings.append(
            "no tables recovered; the CIS may be an image or use a borderless "
            "layout, fall back to the wording or to the VLM arm"
        )
    if not any(r.field for r in out.rows):
        out.warnings.append("tables found but no row label matched a known CIS field")
    return out


# ----------------------------------------------------------- to PolicySpec


def to_policy_spec(cis: CisDocument, *, insurer: str, product_name: str | None = None) -> PolicySpec:
    """Build a PolicySpec from parsed CIS rows.

    Every field is either evidenced or explicitly absent. A row the CIS does
    not carry becomes ``absent()``, which the engine treats as "the document
    is silent" rather than as a zero or a default.
    """
    def row_value(name: str) -> tuple[str, int] | None:
        row = cis.find(name)
        return (row.value, row.page) if row and row.value else None

    def money_field(name: str):
        got = row_value(name)
        if not got:
            return absent()
        amount = to_amount(got[0])
        if amount is None:
            return absent(f"row present but no amount parsed: {got[0][:60]!r}")
        return sourced(Money(amount=amount), doc_id=cis.doc_id, page=got[1],
                       quote=got[0][:300], clause_id=name, extractor="cis-regex")

    def limit_field(name: str):
        got = row_value(name)
        if not got:
            return absent()
        limit = parse_limit(got[0])
        if limit is None:
            return absent(f"row present but no limit parsed: {got[0][:60]!r}")
        return sourced(limit, doc_id=cis.doc_id, page=got[1],
                       quote=got[0][:300], clause_id=name, extractor="cis-regex")

    def int_field(name: str, pattern: re.Pattern[str] = MONTHS_PHRASE):
        got = row_value(name)
        if not got:
            return absent()
        match = pattern.search(got[0])
        if not match:
            return absent(f"row present but no number parsed: {got[0][:60]!r}")
        return sourced(int(match.group(1)), doc_id=cis.doc_id, page=got[1],
                       quote=got[0][:300], clause_id=name, extractor="cis-regex")

    def bool_field(name: str):
        got = row_value(name)
        if not got:
            return absent()
        covered = not NOT_COVERED.search(got[0])
        return sourced(covered, doc_id=cis.doc_id, page=got[1],
                       quote=got[0][:300], clause_id=name, extractor="cis-regex")

    # co-pay
    #
    # A co-pay row can carry percentages that are not the co-pay: "125% of
    # sum insured" appears in at least one real CIS and produced a 125% co-pay
    # that failed model validation and killed the whole extraction run. Take
    # the first percentage that is actually a plausible co-pay, and record the
    # rejection rather than crashing on it.
    co_pay_row = row_value("co_pay")
    co_pay = absent()
    if co_pay_row:
        candidates = [Decimal(m.group(1)) for m in PERCENT.finditer(co_pay_row[0])]
        plausible = [c for c in candidates if 0 < c <= 100]
        if plausible:
            age = re.search(r"(?i)above\s+(?:age\s+)?(\d{2})", co_pay_row[0])
            co_pay = sourced(
                CoPay(
                    percent=plausible[0],
                    applies_when=f"age_above_{age.group(1)}" if age else "always",
                    age_threshold=int(age.group(1)) if age else None,
                ),
                doc_id=cis.doc_id, page=co_pay_row[1], quote=co_pay_row[0][:300],
                clause_id="co_pay", extractor="cis-regex",
            )
        elif candidates:
            co_pay = absent(
                f"co-pay row had only out-of-range percentages {candidates}: "
                f"{co_pay_row[0][:80]!r}"
            )

    # waiting periods
    waiting: list[WaitingPeriod] = []
    waiting_pages: list[tuple[str, int]] = []
    for name, kind, code in (
        ("waiting_initial", "initial", "Excl03"),
        ("waiting_ped", "ped", "Excl01"),
        ("waiting_specific", "specific_disease", "Excl02"),
        ("waiting_maternity", "maternity", "Excl18"),
    ):
        got = row_value(name)
        if not got:
            continue
        months = to_months(got[0])
        if months is None:
            continue
        waiting.append(WaitingPeriod(kind=kind, months=months, exclusion_code=code))
        waiting_pages.append((got[0], got[1]))

    waiting_field = (
        sourced(waiting, doc_id=cis.doc_id, page=waiting_pages[0][1],
                quote=waiting_pages[0][0][:300], clause_id="waiting_periods",
                extractor="cis-regex")
        if waiting else sourced([], doc_id=cis.doc_id, page=1,
                                quote="no waiting-period rows found",
                                extractor="cis-regex")
    )

    # proportionate deduction: stated in the room-rent row, or anywhere in the
    # sheet as a footnote.
    room_row = row_value("room_rent")
    prop_source = room_row[0] if room_row else cis.full_text
    prop_page = room_row[1] if room_row else 1
    if PROPORTIONATE.search(prop_source):
        prop = sourced(True, doc_id=cis.doc_id, page=prop_page,
                       quote=prop_source[:300], clause_id="room_rent",
                       extractor="cis-regex")
    elif room_row:
        prop = absent("room rent row present but proportionate deduction not mentioned")
    else:
        prop = absent()

    return PolicySpec(
        insurer=insurer,
        product_name=product_name or cis.product_name or cis.path.stem,
        uin=cis.uin,
        doc_id=cis.doc_id,
        source_kind="cis",
        sum_insured=money_field("sum_insured"),
        cumulative_bonus_pct=absent(),
        restoration_available=bool_field("restoration"),
        deductible=money_field("deductible"),
        co_pay=co_pay,
        room_rent=RoomRentRule(
            normal_room=limit_field("room_rent"),
            icu=limit_field("icu"),
            room_category=(
                sourced(room_row[0][:120], doc_id=cis.doc_id, page=room_row[1],
                        quote=room_row[0][:300], clause_id="room_rent",
                        extractor="cis-regex")
                if room_row else absent()
            ),
            proportionate_deduction_applies=prop,
            # The CIS never enumerates the exempt heads; that lives in the
            # wording. Recording it as absent is what makes the engine warn
            # instead of silently assuming a default.
            proportionate_deduction_excluded_heads=absent(
                "CIS does not enumerate exempt heads; parse the wording"
            ),
        ),
        sub_limits=sourced([], doc_id=cis.doc_id, page=1,
                           quote="sub-limit parsing not yet implemented",
                           extractor="cis-regex"),
        pre_hospitalisation_days=int_field("pre_hosp"),
        post_hospitalisation_days=int_field("post_hosp"),
        day_care_covered=bool_field("day_care"),
        ayush_covered=bool_field("ayush"),
        domiciliary_covered=bool_field("domiciliary"),
        waiting_periods=waiting_field,
        exclusions=sourced([], doc_id=cis.doc_id, page=1,
                           quote="exclusion extraction not yet implemented",
                           extractor="cis-regex"),
        claims_procedure=ClaimsProcedure(
            cashless_preauth_hours=absent(),
            emergency_intimation_hours=absent(),
            planned_intimation_hours=absent(),
            document_submission_days=absent(),
        ),
    )
