"""Split a policy wording into clauses, with ids and pages (B6 step 1).

A clause is the span from one heading to the next. Headings are numbered
section markers at the start of a line ("2.1.13.", "4.2", "7.") and the IRDAI
standard exclusion codes ("Excl04"). Lettered and roman sub-items ("a.",
"(ii)") stay inside their parent, because a sub-item rarely stands alone: "b.
which would have otherwise required ..." means nothing without its stem.

Running headers and footers are removed first: any line that appears on more
than half the pages, and bare page numbers. Fragments under ``MIN_CHARS``
merge into the previous clause; clauses over ``MAX_CHARS`` are split at
sentence ends into parts that keep the heading (ids ``...c12.p2``).

Lexical and deliberately simple: the clause classifier (B6) is scored on
these units, so they must be reproducible, and every one carries its page.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

MIN_CHARS = 40
MAX_CHARS = 1500

HEADING = re.compile(
    r"^\s*(?P<h>(?:\d{1,2}(?:\.\d{1,3}){0,4})\.?|Excl\s?\d{2})\s+(?=[A-Z(\"'])")
PAGE_NUMBER = re.compile(r"^\s*(?:page\s*)?\d{1,3}(?:\s*(?:of|/)\s*\d{1,3})?\s*$", re.I)
SENTENCE_END = re.compile(r"(?<=[.;:])\s+(?=[A-Z(\"'])")


@dataclass
class Clause:
    clause_id: str
    doc_id: str
    page: int
    heading: str | None
    text: str


def _lines(pages: list[str]) -> list[list[str]]:
    raw = [[ln.strip() for ln in p.splitlines()] for p in pages]
    freq = Counter(ln for p in raw for ln in set(p) if ln)
    repeated = {ln for ln, n in freq.items() if len(pages) > 1 and n > len(pages) / 2}
    return [[ln for ln in p if ln and ln not in repeated and not PAGE_NUMBER.match(ln)]
            for p in raw]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHARS:
        return [text]
    parts, cur = [], ""
    for sent in SENTENCE_END.split(text):
        if cur and len(cur) + 1 + len(sent) > MAX_CHARS:
            parts.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        parts.append(cur)
    out = []
    for p in parts:   # a single sentence longer than MAX_CHARS is cut on whitespace
        while len(p) > MAX_CHARS:
            cut = p.rfind(" ", 0, MAX_CHARS)
            out.append(p[:cut if cut > 0 else MAX_CHARS])
            p = p[cut if cut > 0 else MAX_CHARS:].strip()
        out.append(p)
    return out


def segment_pages(pages: list[str], *, doc_id: str) -> list[Clause]:
    """Clauses of one document, from its pages' text (page 1 is index 0)."""
    blocks: list[tuple[int, str | None, list[str]]] = []
    for pno, lines in enumerate(_lines(pages), start=1):
        for ln in lines:
            m = HEADING.match(ln)
            if m or not blocks:
                head = re.sub(r"\s", "", m.group("h")).rstrip(".") if m else None
                blocks.append((pno, head, [ln]))
            else:
                blocks[-1][2].append(ln)
    merged: list[list] = []
    for pno, head, lines in blocks:
        text = _norm(" ".join(lines))
        if merged and len(text) < MIN_CHARS:
            merged[-1][2] = f"{merged[-1][2]} {text}"
        else:
            merged.append([pno, head, text])
    if len(merged) > 1 and len(merged[0][2]) < MIN_CHARS:
        merged[1][2] = f"{merged[0][2]} {merged[1][2]}"
        merged.pop(0)
    out: list[Clause] = []
    for n, (pno, head, text) in enumerate(merged, start=1):
        parts = _split_long(text)
        for k, part in enumerate(parts, start=1):
            suffix = f".p{k}" if len(parts) > 1 else ""
            out.append(Clause(f"{doc_id}:c{n}{suffix}", doc_id, pno, head, part))
    return out


def segment_pdf(path, *, doc_id: str, max_pages: int = 200) -> list[Clause]:
    import pymupdf

    with pymupdf.open(path) as doc:
        pages = [doc[i].get_text("text") for i in range(min(doc.page_count, max_pages))]
    return segment_pages(pages, doc_id=doc_id)


def doc_of(clause_id: str) -> str:
    """The document id a clause id belongs to (``"10c99ba09f66:c127.p2"`` -> ``"10c99ba09f66"``)."""
    return clause_id.split(":", 1)[0]


def doc_sources(rows) -> dict[str, tuple[str, str]]:
    """Document id -> (insurer, doc_type), from clause rows (``health_clauses.jsonl``).

    Raises ``ValueError`` if a document carries two insurers or two document types.
    """
    out: dict[str, tuple[str, str]] = {}
    for r in rows:
        doc, src = doc_of(r["clause_id"]), (r["insurer"], r["doc_type"])
        if out.setdefault(doc, src) != src:
            raise ValueError(f"document {doc} is tagged both {out[doc]} and {src}")
    return out


def source_of(text: dict, sources: dict[str, tuple[str, str]], k: int = 0) -> dict:
    """Clause id, insurer and doc type of occurrence ``k`` of a distinct clause text.

    A distinct-text record lists its ``clause_ids`` in reading order but its
    ``insurers`` and ``doc_types`` as sorted sets, so ``insurers[k]`` is not the
    insurer of ``clause_ids[k]`` when the same text appears in several insurers'
    documents. Take both from the clause's own document instead.
    """
    cid = text["clause_ids"][k]
    insurer, doc_type = sources[doc_of(cid)]
    return {"clause_id": cid, "insurer": insurer, "doc_type": doc_type}
