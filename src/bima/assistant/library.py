"""The clauses of each parsed policy, searchable and citable.

``get_clause``, ``search_clauses`` and every citation the explainer shows go
through here. Two rules:

1. **A citation is shown only if its quote is in the document.** Parsed specs
   carry evidence quotes, and some are extractor notes ("no per-procedure
   sub-limit found") rather than the policy's words. ``Policy.locate`` finds
   the clause that contains a quote (whitespace and case ignored). If no
   clause contains it, there is no citation, whatever the spec says.
2. **Search is BM25 over one policy's clauses** (Okapi, k1 = 1.5, b = 0.75,
   the usual defaults), in plain Python. The demo installs one package, and a
   policy has a few hundred clauses at most. Ties break by document order, so
   results are deterministic.

The store is ``data/assistant/library_clauses.json.gz``, built by
``scripts/build_assistant_clauses.py`` from B6's clause segmentation, each
clause re-paged against its PDF (``page_source`` "pdf_match", or
"b6_fallback" where the text was not found), with each PDF's page count.
"""
from __future__ import annotations

import gzip
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

STORE = Path(__file__).resolve().parents[3] / "data" / "assistant" / "library_clauses.json.gz"

K1, B = 1.5, 0.75

#: Words too common in policy wordings to say anything about a clause.
STOPWORDS = frozenset(["a", "an", "and", "are", "as", "at", "be", "been", "by", "can", "do", "does", "for", "from", "has", "have", "if", "in", "is", "it", "its", "may", "of", "on", "or", "shall", "such", "that", "the", "their", "then", "there", "these", "this", "to", "under", "up", "upon", "was", "what", "when", "where", "which", "will", "with", "within", "without", "would", "not", "any", "all", "policy", "insured", "person", "company", "you", "your", "i", "me", "my", "we", "our", "us", "how", "much", "many"])

_WORD = re.compile(r"[a-z0-9]+")


def tokens(text: str) -> list[str]:
    out = []
    for w in _WORD.findall(text.lower().replace("-", "")):
        if w in STOPWORDS or len(w) < 2:
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]          # "periods" ~ "period"; "illness" kept
        out.append(w)
    return out


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", text.lower()).strip()


@dataclass(frozen=True)
class Clause:
    clause_id: str
    page: int
    heading: str | None
    text: str
    page_source: str | None = None      # "pdf_match" | "b6_fallback" | None (not recorded)

    def as_dict(self) -> dict:
        return {"clause_id": self.clause_id, "page": self.page,
                "section": self.heading, "text": self.text}


@dataclass(frozen=True)
class Hit:
    clause: Clause
    score: float


class Policy:
    """One document's clauses, with a BM25 index built on first search."""

    def __init__(self, doc_id: str, clauses: list[Clause]):
        self.doc_id = doc_id
        self.clauses = clauses
        self._by_id = {c.clause_id: c for c in clauses}
        self._index: tuple | None = None

    def get(self, clause_id: str) -> Clause | None:
        return self._by_id.get(clause_id)

    def _build(self) -> tuple:
        docs = [Counter(tokens(f"{c.heading or ''} {c.text}")) for c in self.clauses]
        lengths = [sum(d.values()) for d in docs]
        avg = (sum(lengths) / len(lengths)) if lengths else 0.0
        df: Counter = Counter()
        for d in docs:
            df.update(d.keys())
        n = len(docs)
        idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        return docs, lengths, avg, idf

    def search(self, query: str, k: int = 5) -> list[Hit]:
        if self._index is None:
            self._index = self._build()
        docs, lengths, avg, idf = self._index
        words = tokens(query)
        # "co payment" typed with a space must find "co-payment", which
        # tokenises as "copayment": adjacent query words are also tried joined.
        joined = [a + b for a, b in zip(words, words[1:], strict=False)]
        q = [t for t in dict.fromkeys(words + joined) if t in idf]
        if not q:
            return []
        scored = []
        for i, d in enumerate(docs):
            s = 0.0
            for t in q:
                f = d.get(t, 0)
                if f:
                    s += idf[t] * f * (K1 + 1) / (f + K1 * (1 - B + B * lengths[i] / avg))
            if s > 0:
                scored.append((-s, i))
        scored.sort()
        return [Hit(self.clauses[i], round(-s, 4)) for s, i in scored[:k]]

    def locate(self, quote: str, page: int | None = None) -> Clause | None:
        """The clause containing ``quote``, preferring ``page``; else None."""
        needle = _squash(quote)
        if len(needle) < 8:
            return None
        ordered = sorted(self.clauses, key=lambda c: c.page != page)
        for c in ordered:
            if needle in _squash(c.text):
                return c
        return None


@cache
def _load(path: Path = STORE) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        return json.load(fh)


def load_store(path: Path = STORE) -> dict[str, list]:
    return _load(path)["documents"]


def page_count(doc_id: str, path: Path = STORE) -> int | None:
    """The page count of a library document's PDF, or None if not recorded."""
    try:
        return _load(path).get("page_counts", {}).get(doc_id)
    except OSError:
        return None


_POLICIES: dict[str, Policy] = {}


def policy(doc_id: str, store: dict | None = None) -> Policy | None:
    """The clauses of a library document, or None if it is not in the store."""
    if doc_id in _POLICIES:
        return _POLICIES[doc_id]
    rows = (store if store is not None else load_store()).get(doc_id)
    if rows is None:
        return None
    pol = Policy(doc_id, [Clause(cid, int(page), heading, text, *rest[:1])
                          for cid, page, heading, text, *rest in rows])
    _POLICIES[doc_id] = pol
    return pol
