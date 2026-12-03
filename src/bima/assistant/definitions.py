"""IRDAI's standard definitions, read from the circular, for the `define` tool.

Source: IRDAI, *Master Circular on Standardization of Health Insurance
Products*, Section 1, Chapter I, "Standard Definitions of terminology to be
used in Health Insurance Policies" (pp. 5-13, 46 terms). Every insurer must use
these definitions wherever the term appears in a health policy, so an answer
that quotes one is quoting the regulator, not the product.

``scripts/extract_irdai_definitions.py`` reads the PDF's text layer into
``data/reference/irdai_standard_definitions.json`` with the file's SHA-256,
URL and retrieval date. Nothing is typed in by hand. The demo reads only the
JSON.

**Corrigendum.** IRDAI/HLT/REG/CIR/225/08/2020 (28 August 2020) rectifies
definition 33, Pre-Existing Disease. The circular's PDF predates it: its
clause (a) lacks "or its reinstatement". The script reads the corrigendum's
own text and stores it in place of definition 33, with ``amended_by``.

**How headings are found.** A definition starts at a line "N. Term:" where N is
the *next number in the running sequence*. Several definitions contain their
own numbered lists ("1. it needs ongoing ... monitoring") that would otherwise
be read as new headings. Anchoring on the sequence is the method
``bima.reference.rate_tables`` uses for the CGHS lists.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from functools import cache
from pathlib import Path

STORE = (Path(__file__).resolve().parents[3] / "data" / "reference"
         / "irdai_standard_definitions.json")

#: Pages of Chapter I in the circular (1-based, as printed "Page N of 155").
FIRST_PAGE, LAST_PAGE = 5, 13

_HEADING = re.compile(r"^\s*(?P<n>\d{1,2})\.\s+(?P<rest>\S.*?)\s*$")
_FURNITURE = re.compile(
    r"^\s*(Page \d+ of \d+|Section 1:.*|Chapter I:.*|Insurance Policies\s*)\s*$")


@dataclass(frozen=True)
class Definition:
    number: int
    term: str
    text: str
    page: int
    applicability: str | None = None
    #: Set when a later IRDAI document replaced this definition's text:
    #: {"reference", "date", "url", "sha256", "file"}.
    amended_by: dict | None = None


@dataclass(frozen=True)
class Table:
    source: str
    url: str
    sha256: str
    retrieved: str
    definitions: tuple[Definition, ...]


def _split_heading(rest: str) -> tuple[str, str | None, bool]:
    """'Hospital (not applicable for X):' -> ('Hospital', 'not applicable for X', closed).

    ``closed`` is False when a bracketed note opens and does not close on this
    line: the note continues on the next line.
    """
    note = None
    closed = True
    if "(" in rest:
        term, _, tail = rest.partition("(")
        if ")" in tail:
            note = tail.partition(")")[0]
        else:
            note, closed = tail, False
        term = term.strip()
    else:
        term = rest
    term = term.rstrip(": ").strip()
    if note is not None:
        note = re.sub(r"\s+", " ", note).strip()
    return term, note, closed


def parse_definitions(pages: list[tuple[int, str]]) -> list[Definition]:
    """Definitions from (page number, page text) pairs, in order."""
    out: list[dict] = []
    expected = 1
    pending_note = False
    for page, text in pages:
        for line in text.splitlines():
            if _FURNITURE.match(line) or not line.strip():
                continue
            if pending_note:
                # The rest of a wrapped "(not applicable for ...\nInsurance):".
                head, sep, after = line.partition(")")
                out[-1]["applicability"] = re.sub(
                    r"\s+", " ", f"{out[-1]['applicability']} {head}").strip()
                pending_note = False
                if sep and after.strip(" :"):
                    out[-1]["lines"].append(after.strip(" :"))
                continue
            m = _HEADING.match(line)
            if m and int(m["n"]) == expected:
                term, note, closed = _split_heading(m["rest"])
                out.append({"number": expected, "term": term, "page": page,
                            "applicability": note, "lines": []})
                pending_note = not closed
                expected += 1
                continue
            if out:
                out[-1]["lines"].append(line.strip())
    return [Definition(number=o["number"], term=o["term"],
                       text=re.sub(r"\s+", " ", " ".join(o["lines"])).strip(),
                       page=o["page"], applicability=o["applicability"])
            for o in out]


# ---- lookup -----------------------------------------------------------------

#: Ways people ask, mapped to the circular's term. Only abbreviations and
#: spellings that cannot be matched by words; anything else matches by name.
ALIASES = {
    "copay": "Co-Payment", "copayment": "Co-Payment", "co pay": "Co-Payment",
    "ped": "Pre-Existing Disease", "pre existing": "Pre-Existing Disease",
    "pre existing condition": "Pre-Existing Disease",
    "icu": "Intensive Care Unit",
    "day care": "Day Care Treatment", "daycare": "Day Care Treatment",
    "cashless": "Cashless facility",
    "network hospital": "Network Provider",
    "non network hospital": "Non- Network Provider",
    "pre hospitalisation": "Pre-hospitalization Medical Expenses",
    "pre hospitalization": "Pre-hospitalization Medical Expenses",
    "post hospitalisation": "Post-hospitalization Medical Expenses",
    "post hospitalization": "Post-hospitalization Medical Expenses",
    "hospitalisation": "Hospitalization",
    "domiciliary hospitalisation": "Domiciliary Hospitalization",
    "opd": "OPD treatment", "maternity": "Maternity expenses",
    "porting": "Portability", "newborn": "New Born Baby",
}

_ASK = re.compile(
    r"^(what\s+(is|are|does)\s+(a|an|the)?\s*|define\s+|meaning\s+of\s+|"
    r"definition\s+of\s+)", re.I)


def _norm(s: str) -> str:
    s = s.lower().replace("-", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _query(s: str) -> str:
    q = _ASK.sub("", s.strip())
    q = re.sub(r"\s+mean\??$", "", q, flags=re.I)
    return _norm(q)


@cache
def load(path: Path = STORE) -> Table:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Table(source=raw["source"], url=raw["url"], sha256=raw["sha256"],
                 retrieved=raw["retrieved"],
                 definitions=tuple(Definition(**x) for x in raw["definitions"]))


def define(query: str, table: Table | None = None, *, exact: bool = False
           ) -> Definition | None:
    """The standard definition the user is asking about, or None.

    Never returns a near miss: "restoration benefit" is not defined by the
    circular, and answering with "Renewal" would be worse than saying so.
    ``exact`` accepts only the term itself or an alias: "room rent limit"
    contains "Room Rent" but asks about a policy's limit, not the definition.
    """
    table = table or load()
    by_norm = {_norm(x.term): x for x in table.definitions}
    by_term = {x.term: x for x in table.definitions}
    q = _query(query)
    if not q:
        return None
    if q in ALIASES:
        return by_term.get(ALIASES[q])
    if q in by_norm:
        return by_norm[q]
    if exact:
        return None
    padded = f" {q} "
    hits = [x for n, x in by_norm.items() if f" {n} " in padded]
    hits += [by_term[t] for a, t in ALIASES.items() if f" {a} " in padded and t in by_term]
    if not hits:
        return None
    return max(hits, key=lambda x: len(x.term))


def as_dict(defn: Definition, table: Table | None = None) -> dict:
    table = table or load()
    return {**asdict(defn), "source": table.source, "url": table.url,
            "sha256": table.sha256, "retrieved": table.retrieved}
