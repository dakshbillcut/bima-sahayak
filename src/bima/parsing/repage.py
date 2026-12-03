"""Put each clause on the PDF page that actually holds its text.

B6's segmentation (``bima.parsing.clauses``) gives a clause the page of the
heading that opened its block. Two things carry text away from that page: a
block whose next heading is not recognised runs on for many pages, and
``_split_long`` cuts it into parts (``...c9.p39``) that all keep the block's
first page; short fragments merged into the previous clause do the same on a
smaller scale. So "page N" could be dozens of pages early.

``repage`` searches each clause's own words in the per-page text of the same
PDF reader the parser uses (``wording_spec.read_pdf``): NFKC, whitespace
collapsed, case-folded; first in the page as the segmenter saw it (running
headers and bare numbers removed, so a table's serial numbers do not break a
window), then in the raw page. It tries the first ``LONG`` characters, then the first
``SHORT``, then a ``SHORT`` window from the middle and from the end (a window
can fail where the text crosses a page break or a removed running header).
Where a window occurs on several pages, the first one at or after the
previous clause's page wins, so repeated boilerplate follows document order.
A clause no window finds keeps B6's page and is marked ``b6_fallback``.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .clauses import _lines

LONG = 120
SHORT = 60
MIN_WINDOW = 25

PDF_MATCH = "pdf_match"
B6_FALLBACK = "b6_fallback"

_WS = re.compile(r"\s+")


def norm(text: str) -> str:
    """NFKC, whitespace collapsed to one space, case-folded."""
    return _WS.sub(" ", unicodedata.normalize("NFKC", text)).strip().casefold()


def windows(text: str) -> list[str]:
    """The search windows of a clause's normalised text, most specific first."""
    t = norm(text)
    out = [t[:LONG], t[:SHORT]]
    if len(t) > 2 * SHORT:
        mid = len(t) // 2 - SHORT // 2
        out += [t[mid:mid + SHORT], t[-SHORT:]]
    seen, keep = set(), []
    for w in out:
        w = w.strip()
        if len(w) >= MIN_WINDOW and w not in seen:
            seen.add(w)
            keep.append(w)
    if not keep and t:
        keep = [t]           # a very short clause: its whole text
    return keep


def page_texts(pdf_pages: list[str]) -> list[list[str]]:
    """Normalised text of each page, two ways: as the segmenter saw it (running
    headers, footers and bare numbers removed, ``clauses._lines``), then raw."""
    filtered = [norm(" ".join(lines)) for lines in _lines(pdf_pages)]
    return [filtered, [norm(p) for p in pdf_pages]]


def find_page(text: str, pages_norm: list[str] | list[list[str]],
              cursor: int = 1) -> int | None:
    """The 1-based page holding ``text``, preferring the first page >= ``cursor``.

    ``pages_norm`` is one list of normalised page texts, or several (each tried
    in turn for every window)."""
    views = pages_norm if pages_norm and isinstance(pages_norm[0], list) else [pages_norm]
    for w in windows(text):
        for view in views:
            hits = [i for i, p in enumerate(view, start=1) if w in p]
            if hits:
                after = [i for i in hits if i >= cursor]
                return after[0] if after else hits[0]
    return None


@dataclass(frozen=True)
class Repaged:
    pages: list[int]          # one per clause, in the order given
    sources: list[str]        # PDF_MATCH | B6_FALLBACK, one per clause
    page_count: int


def repage(texts: list[str], b6_pages: list[int], pdf_pages: list[str], *,
           page_count: int | None = None) -> Repaged:
    """New page and its source for each clause of one document (document order).

    ``page_count`` is the PDF's own count, where ``pdf_pages`` was cut short."""
    pages_norm = page_texts(pdf_pages)
    pages, sources, cursor = [], [], 1
    for text, old in zip(texts, b6_pages, strict=True):
        found = find_page(text, pages_norm, cursor)
        if found is None:
            pages.append(int(old))
            sources.append(B6_FALLBACK)
        else:
            pages.append(found)
            sources.append(PDF_MATCH)
            cursor = found
    return Repaged(pages, sources, page_count or len(pdf_pages))


def repage_b6(rows, pdf_dir) -> tuple[dict[str, tuple[int, str]], dict[str, int]]:
    """Re-page B6 clause rows (``health_clauses.jsonl``, in file order).

    Returns clause id -> (page, page_source), and the PDF page count of each
    document (keyed by the first 16 hex of its sha256). A document whose PDF is
    missing keeps every B6 page (``b6_fallback``) and has no page count.
    """
    from pathlib import Path

    from .wording_spec import read_pdf

    by_doc: dict[str, list[dict]] = {}
    for r in rows:
        by_doc.setdefault(r["doc_sha256"][:16], []).append(r)
    pages: dict[str, tuple[int, str]] = {}
    counts: dict[str, int] = {}
    for doc, rs in by_doc.items():
        path = Path(pdf_dir) / rs[0]["file"]
        if not path.is_file():
            pages.update((r["clause_id"], (int(r["page"]), B6_FALLBACK)) for r in rs)
            continue
        pdf = read_pdf(path, max_pages=100_000)
        if pdf.doc_id != doc:
            raise ValueError(f"{path.name}: sha256 {pdf.doc_id} is not document {doc}")
        got = repage([r["text"] for r in rs], [r["page"] for r in rs], pdf.pages)
        pages.update((r["clause_id"], (p, s)) for r, p, s in zip(rs, got.pages, got.sources,
                                                                 strict=True))
        counts[doc] = got.page_count
    return pages, counts
