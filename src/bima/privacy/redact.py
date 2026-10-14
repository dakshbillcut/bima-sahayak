"""Redact personal data from Ombudsman award text (owner's decision, 14 Oct 2026).

Awards name private people and carry their identifiers. No award text may
appear in the UI, in a letter or in a release until it has passed through
``redact``.

**What counts as personal data here.** Names of natural persons (the
complainant, the insured or life assured, nominees, relatives, agents,
doctors, insurer staff), their addresses, policy, claim, account and other
identifying numbers, phone numbers, email addresses, PAN and Aadhaar.

**What is not.** The presiding Insurance Ombudsman (a public office holder
acting officially), insurer, hospital and place names on their own, dates, and
rupee amounts.

**How.** Deterministic rules, no model:

1. names the record itself holds (``complainant``), wherever they recur;
2. a name after an honorific or a relation marker (Shri, Smt., Mr., Dr., Late,
   S/o, W/o, D/o, C/o …), except the presiding Ombudsman's;
3. address lines after "Address" labels, and address tokens (House No, VPO,
   Tehsil, Distt., PIN codes);
4. numbers: policy, claim and account numbers, any run of 8 or more digits that
   is not a rupee amount, phones, emails, PAN and Aadhaar.

Each span becomes a bracketed tag (``[NAME]``, ``[ADDRESS]``, ``[ID]``,
``[PHONE]``, ``[EMAIL]``), so the text keeps its sense. Precision and recall on
50 independently labelled awards: ``reports/redaction_eval.md``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

HONORIFIC = (r"(?:Shri|Sh\.|Sh|Sri|Smt\.?|Smt|Srimati|Shrimati|Kumari|Kum\.|Mr\.?|Mrs\.?|Ms\.?|"
             r"Miss|Dr\.?|Late|Lt\.|Master|Baby|Mst\.?|Md\.?)")
RELATION = r"(?:S/[Oo]|D/[Oo]|W/[Oo]|C/[Oo]|H/[Oo]|a/s|A/S)\.?"
#: One name token: a capitalised word, an initial ("M." / "M"), or "R.Karekar".
TOKEN = r"(?:[A-Z](?:\.\s?|\s)(?=[A-Z])|[A-Z][a-zA-Z'\-]+|[A-Z]\.[A-Z][a-zA-Z'\-]+)"
NAME = rf"{TOKEN}(?:[ \t]+{TOKEN}){{0,4}}"

NAME_AFTER_HONORIFIC = re.compile(rf"\b{HONORIFIC}[ \t]*({NAME})")
NAME_AFTER_RELATION = re.compile(rf"\b{RELATION}[ \t]*(?:{HONORIFIC}[ \t]*)?({NAME})")
OMBUDSMAN = re.compile(rf"(?i:ombudsman)\W{{0,6}}(?:{HONORIFIC}\s*)?({NAME})")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)|(?<!\d)0\d{2,4}[\s-]\d{6,8}(?!\d)")
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"(?<!\d)\d{4}[ -]\d{4}[ -]\d{4}(?!\d)")
LABELLED_ID = re.compile(
    r"(?i)\b(?:policy|claim|a/c|account|acct|certificate|member|card|id|folio|proposal|ref(?:erence)?)"
    r"\.?\s*(?:no|number|nos|#)\.?\s*[:\-]?\s*((?:[A-Z0-9][A-Z0-9/\-]{4,}[,\s&and]*)+)")
LONG_DIGITS = re.compile(r"(?<![\d.])(?<!\d,)\d{8,18}(?!\d)(?!,\d)")
#: Text just before a number that makes it a rupee amount, not an identifier.
AMOUNT_BEFORE = re.compile(r"(?i)(?:rs\.?|inr|₹|rupees)\s*$")
ADDRESS_TOKEN = re.compile(
    r"(?i)\b(?:house|h\.|flat|door|plot|qtr|quarter)\s*no\.?\s*[^,|\n]{1,40}"
    r"|\b(?:VPO|V\.P\.O\.|Vill(?:age)?\.?|Tehsil|Teh\.|Distt?\.?|District|P\.?O\.?|Post)\s*[-:.]\s*[A-Z][^,|\n]{1,30}"
    r"|\b(?:PIN|Pin\s*Code|Pincode)\s*[-:.]?\s*\d{6}\b")
ADDRESS_BLOCK = re.compile(r"(?is)(address[^\n|]{0,40}?(?:complainant|insured)?\s*[:\-]?\s*(?:\||\n))"
                           r"((?:[^\n|]*(?:\||\n)){1,5}?)(?=\s*\d{1,2}\.\s*(?:\||\n)|$)")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    tag: str


def _spans(text: str, known_names: list[str]) -> list[Span]:
    out: list[Span] = []
    keep = {m.group(1).strip() for m in OMBUDSMAN.finditer(text)}

    def add(m: re.Match, tag: str, group: int = 0) -> None:
        s, e = m.span(group)
        if e > s:
            out.append(Span(s, e, tag))

    for name in known_names:
        core = re.sub(rf"^{HONORIFIC}\s*", "", name or "").strip(" .,")
        if len(core) >= 4:
            for m in re.finditer(re.escape(core), text):
                add(m, "NAME")
    for rx in (NAME_AFTER_HONORIFIC, NAME_AFTER_RELATION):
        for m in rx.finditer(text):
            if m.group(1).strip() not in keep:
                add(m, "NAME", 1)
    for m in ADDRESS_BLOCK.finditer(text):
        add(m, "ADDRESS", 2)
    for m in ADDRESS_TOKEN.finditer(text):
        add(m, "ADDRESS")
    for rx, tag in ((EMAIL, "EMAIL"), (PHONE, "PHONE"), (PAN, "ID"), (AADHAAR, "ID")):
        for m in rx.finditer(text):
            add(m, tag)
    for m in LABELLED_ID.finditer(text):
        add(m, "ID", 1)
    for m in LONG_DIGITS.finditer(text):
        if not AMOUNT_BEFORE.search(text[max(0, m.start() - 8):m.start()]):
            add(m, "ID")
    return out


def _merge(spans: list[Span]) -> list[Span]:
    merged: list[Span] = []
    for s in sorted(spans, key=lambda x: (x.start, -x.end)):
        if merged and s.start <= merged[-1].end:
            last = merged[-1]
            merged[-1] = Span(last.start, max(last.end, s.end), last.tag)
        else:
            merged.append(s)
    return merged


def find(text: str, known_names: list[str] | None = None) -> list[Span]:
    """The spans ``redact`` would replace, merged and in order."""
    return _merge(_spans(text, [n for n in (known_names or []) if n]))


def redact(text: str, known_names: list[str] | None = None) -> str:
    """``text`` with every personal-data span replaced by its tag."""
    pieces, at = [], 0
    for s in find(text, known_names):
        pieces += [text[at:s.start], f"[{s.tag}]"]
        at = s.end
    return "".join(pieces + [text[at:]])


def redact_award(award: dict) -> str:
    """Redact an award record's ``full_text``, using the names the record holds."""
    return redact(award.get("full_text") or "", [award.get("complainant")])
