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
2. a name after an honorific, a relation marker (S/o, W/o …) or a role word
   (complainant, policyholder, nominee, son …), allowing a line break between,
   except the presiding Ombudsman's; every name found is then redacted
   wherever it recurs, and so is its surname;
3. address lines after "Address" labels, and address tokens (House No, VPO,
   Tehsil, Distt., Nagar, Colony, Road …, PIN codes);
4. numbers: policy, claim, account, AWB, vehicle numbers and the like, any
   run of 8 or more digits that is not a rupee amount, phones, emails, PAN and
   Aadhaar.

Each span becomes a bracketed tag (``[NAME]``, ``[ADDRESS]``, ``[ID]``,
``[PHONE]``, ``[EMAIL]``), so the text keeps its sense.

**Versions and evaluation** (``reports/redaction_eval.md``): v1 was frozen and
scored on 50 blind-labelled awards (span recall 0.697). Those 50 then became
the development set for v2; v2 is scored on a fresh 50 it was never tuned on.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

VERSION = 2

HONORIFIC = (r"(?:Shri|Sh\.|Sh|Sri|Smt\.?|Smt|Srimati|Shrimati|Kumari|Kum\.|Mr\.?|Mrs\.?|Ms\.?|"
             r"Miss|Dr\.?|Late|Lt\.|Master|Baby|Mst\.?|Md\.?)")
RELATION = r"(?:S/[Oo]|D/[Oo]|W/[Oo]|C/[Oo]|H/[Oo]|a/s|A/S)\.?"
#: One name token: "R.Karekar", a capitalised word, or an initial ("M." / "M").
TOKEN = r"(?:[A-Z]\.[A-Z][a-zA-Z'\-]+|[A-Z][a-zA-Z'\-]+|[A-Z]\.|[A-Z](?=[ \t]+[A-Z]))"
#: Tokens are separated by spaces, by nothing after an initial's dot, or by one
#: line break (names wrap in the PDFs).
SEP = r"(?:[ \t]+|(?<=\.)|[ \t]*\n[ \t]*)"
NAME = rf"{TOKEN}(?:{SEP}{TOKEN}){{0,4}}"
#: A line break may separate an honorific, relation or role from the name.
GAP = r"[ \t]*\n?[ \t]*"
#: Roles after which the next capitalised words are a person (no honorific needed).
ROLE = (r"(?i:complainant|claimant|policy\s*holder|life\s+assured|insured(?:\s+person)?|"
        r"proposer|nominee|deceased|assignee|agent|son|daughter|wife|husband|father|mother|"
        r"brother|sister|representative|advocate)")

NAME_AFTER_HONORIFIC = re.compile(rf"\b{HONORIFIC}{GAP}({NAME})")
NAME_AFTER_RELATION = re.compile(rf"\b{RELATION}{GAP}(?:{HONORIFIC}{GAP})?({NAME})")
NAME_AFTER_ROLE = re.compile(rf"\b{ROLE}\b[ \t]*[,:\-]?{GAP}(?:{HONORIFIC}{GAP})?"
                             rf"((?:[A-Z][a-zA-Z'\-]+|[A-Z]\.)(?:{SEP}{TOKEN}){{1,4}})")
#: Capitalised words that are never part of a person's name in these awards;
#: a name ends at the first one, and a "name" made only of them is dropped.
STOP = {w.casefold() for w in ["Complainant", "Complainants", "Claimant", "Life", "Assured", "Insured", "Policy", "Policies", "Insurance", "Insurer", "Company", "Co", "Ltd", "Limited", "Corporation", "The", "LA", "Vs", "Vrs", "V/s", "Versus", "Ombudsman", "Office", "Bank", "India", "Late", "Name", "Address", "Of", "And", "Respondent", "Petitioner", "Policyholder", "Proposer", "Nominee", "Agent", "Hospital", "Branch", "Division", "Divisional", "Regional", "Manager", "Sir", "Madam", "Mediclaim", "Health", "General", "Allianz", "Lombard", "Tokio", "Sompo", "Generali", "Bajaj", "Reliance", "Tata", "AIG", "HDFC", "ICICI", "SBI", "LIC", "Max", "Star", "Bupa", "Care", "Aviva", "Kotak", "Birla", "Sun", "Mahindra", "Bharti", "Axa", "Shriram", "Sahara", "Exide", "Canara", "Future", "Oriental", "National", "United", "New", "Assurance", "Death", "Claim", "Award", "Case", "Complaint", "No", "Date"]}
OMBUDSMAN = re.compile(rf"(?i:ombudsman)\W{{0,6}}(?:{HONORIFIC}\s*)?({NAME})")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)|(?<!\d)0\d{2,4}[\s-]\d{6,8}(?!\d)")
PAN = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR = re.compile(r"(?<!\d)\d{4}[ -]\d{4}[ -]\d{4}(?!\d)")
LABELLED_ID = re.compile(
    r"(?i)\b(?:policy|policies|claim|a/c|account|acct|certificate|member|card|id|folio|proposal|"
    r"ref(?:erence)?|bearing|awb|speed\s*post|courier|vehicle|registration|regn)"
    r"\.?\s*(?:no|number|numbers|nos|#)\.?\s*[:\-]?\s*"
    r"((?:(?=[A-Z0-9/\-]*\d)[A-Z0-9][A-Z0-9/\-]{4,}(?:\s*(?:,|&|and)\s*|\s+)?)+)")
LONG_DIGITS = re.compile(r"(?<![\d.])(?<!\d,)\d{8,18}(?!\d)(?!,\d)")
#: Text just before a number that makes it a rupee amount, not an identifier.
AMOUNT_BEFORE = re.compile(r"(?i)(?:rs\.?|inr|₹|rupees)\s*$")
ADDRESS_TOKEN = re.compile(
    r"(?i)\b(?:house|h\.|flat|door|plot|qtr|quarter)\s*no\.?\s*[^,|\n]{1,40}"
    r"|\b(?:VPO|V\.P\.O\.|Vill(?:age)?\.?|Tehsil|Teh\.|Distt?\.?|District|P\.?O\.?|Post)\s*[-:.]\s*[A-Z][^,|\n]{1,30}"
    r"|\b(?:PIN|Pin\s*Code|Pincode)\s*[-:.]?\s*\d{6}\b"
    r"|(?<=[,\-])[ \t]?[1-9]\d{5}(?!\d)"
    r"|\b[A-Z][a-zA-Z]+\s+(?:Nagar|Colony|Road|Street|Lane|Marg|Bazar|Bazaar|Layout|Enclave|"
    r"Puram|Peth|Mandal(?:am)?|Taluk)\b[^,|\n]{0,20}")
ADDRESS_BLOCK = re.compile(r"(?is)(address[^\n|]{0,40}?(?:complainant|insured)?\s*[:\-]?\s*(?:\||\n))"
                           r"((?:[^\n|]*(?:\||\n)){1,5}?)(?=\s*\d{1,2}\.\s*(?:\||\n)|$)")


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    tag: str


def _key(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.casefold())


def _trim(text: str, start: int, end: int) -> tuple[int, int] | None:
    """Cut a matched name at its first stop word; None if nothing is left."""
    tokens = list(re.finditer(r"[A-Za-z][A-Za-z.'\-]*|[A-Z]\.", text[start:end]))
    kept_end = None
    for t in tokens:
        if t.group().strip(".").casefold() in STOP:
            break
        kept_end = start + t.end()
    if kept_end is None:
        return None
    return start, kept_end


def _spans(text: str, known_names: list[str]) -> list[Span]:
    out: list[Span] = []
    keep = {_key(m.group(1)) for m in OMBUDSMAN.finditer(text)}
    keep.discard("")

    def add(m: re.Match, tag: str, group: int = 0) -> None:
        s, e = m.span(group)
        if e > s:
            out.append(Span(s, e, tag))

    def recur(name: str) -> None:
        pattern = r"\s+".join(re.escape(x) for x in name.split())
        for m in re.finditer(rf"(?<!\w){pattern}(?!\w)", text):
            add(m, "NAME")

    found: set[str] = set()
    for name in known_names:
        core = re.sub(rf"^{HONORIFIC}\s*", "", name or "").strip(" .,")
        if len(core) >= 4:
            found.add(" ".join(core.split()))
    for rx in (NAME_AFTER_HONORIFIC, NAME_AFTER_RELATION, NAME_AFTER_ROLE):
        for m in rx.finditer(text):
            cut = _trim(text, *m.span(1))
            if cut is None:
                continue
            name = " ".join(text[cut[0]:cut[1]].split())
            k = _key(name)
            if any(k in o or o in k for o in keep):
                continue
            out.append(Span(cut[0], cut[1], "NAME"))
            found.add(name)
    # A name found once is redacted wherever it recurs, with or without an
    # honorific: the full name, and its surname when that is a real word.
    for name in found:
        recur(name)
        parts = name.split()
        if (len(parts) > 1 and len(parts[-1]) >= 4 and parts[-1].casefold() not in STOP
                and not any(_key(parts[-1]) in o for o in keep)):
            recur(parts[-1])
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
