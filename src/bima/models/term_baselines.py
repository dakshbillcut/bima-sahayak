"""B6 item 4: the four rule detectors (``bima.parsing.dispute_signals``) adapted to one clause.

The detectors were written for whole wordings (reports/06_disputeproneness.md). The B6 baseline
needs a yes / no per clause and flag, so each is adapted and mapped to one flag; the mapping and
the adaptations are pre-registered in reports/B6_dicey_terms.md §2.4:

* D1 -> ``undefined_term``: a Title-Case term (D1's pattern and stop list, >= 8 characters)
  used at least twice in the clause's document and not defined there. Definitions are collected
  from every clause of the document (segmentation does not keep the Definitions section).
* D2 -> ``discretionary``: any of D2's six discretionary formulations.
* D3 -> ``conflicting``: a cross-reference to another numbered clause (D3's pattern).
* D4 -> ``hidden_limitation``: a standard IRDAI exclusion's subject restated without its code.

The patterns are D1 to D4's own, imported, not copied.
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..parsing.dispute_signals import (
    CLAUSE_REFERENCE,
    D1_STOPWORDS,
    DEFINED_TERM,
    DISCRETION_PATTERNS,
    EXCL_CODE,
    USED_TERM,
)

MAPPING = {"D1": "undefined_term", "D2": "discretionary", "D3": "conflicting",
           "D4": "hidden_limitation"}


@dataclass
class DocTerms:
    defined: set[str] = field(default_factory=set)
    used: Counter = field(default_factory=Counter)


def _used(text: str) -> list[str]:
    out = []
    for m in USED_TERM.finditer(text):
        phrase = " ".join(m.group(0).split()).lower()
        if phrase in D1_STOPWORDS or len(phrase) < 8:
            continue
        out.append(phrase)
    return out


def doc_terms(clauses: Iterable[str]) -> DocTerms:
    """Defined terms (D1's DEFINED_TERM, length > 3) and use counts over one document's clauses."""
    t = DocTerms()
    for c in clauses:
        for m in DEFINED_TERM.finditer("\n" + c):
            d = m.group("term").strip().lower()
            if len(d) > 3:
                t.defined.add(d)
        t.used.update(_used(c))
    return t


def _is_defined(phrase: str, defined: set[str]) -> bool:
    """D1's rule: the phrase, or the phrase inside a defined term, ignoring spaces and hyphens."""
    flat = re.sub(r"[\s\-]+", "", phrase)
    for d in defined:
        dd = re.sub(r"[\s\-]+", "", d)
        if dd == flat or flat in dd:
            return True
    return False


def d1_clause(text: str, terms: DocTerms) -> int:
    return int(any(terms.used[p] >= 2 and not _is_defined(p, terms.defined) for p in set(_used(text))))


def d2_clause(text: str) -> int:
    return int(any(p.search(text) for _, p in DISCRETION_PATTERNS))


def d3_clause(text: str) -> int:
    return int(CLAUSE_REFERENCE.search(text) is not None)


def d4_clause(text: str, standard_titles: dict[str, str]) -> int:
    cited = {f"Excl{int(m.group('n')):02d}" for m in EXCL_CODE.finditer(text)}
    low = text.lower()
    for code, title in standard_titles.items():
        if code in cited:
            continue
        key = title.lower().split("(")[0].strip()
        if len(key) > 8 and key in low:
            return 1
    return 0
