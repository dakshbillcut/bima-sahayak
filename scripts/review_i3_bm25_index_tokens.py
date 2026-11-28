"""Examiner finding I3: what personal data the shipped precedent index carries.

The shipped BM25 index (``models/bm25/index.pkl``, built by
``scripts/build_demo_models.py bm25``) keeps citation fields only for each award, but the
``rank_bm25.BM25Okapi`` object it pickles also keeps every award's term counts
(``doc_freqs``): a bag of words of the award text, unredacted. This script counts how many
indexed awards carry an honorific token (a proxy for a complainant's name being present as
tokens) and reports the citation fields stored. No text is printed or written.

    python scripts/review_i3_bm25_index_tokens.py

Needs ``models/`` (not in git). No API call, no network.
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

INDEX = ROOT / "models" / "bm25" / "index.pkl"
OUT = ROOT / "results" / "review_i3_bm25_index_tokens.json"
HONORIFICS = ("shri", "shri.", "smt", "smt.", "mr.", "mrs.")


def docs_with_any(doc_freqs: list[dict], tokens: tuple[str, ...]) -> int:
    """Number of documents whose term counts contain any of ``tokens``."""
    return sum(1 for d in doc_freqs if any(t in d for t in tokens))


def main() -> None:
    from bima.runprov import write_json

    with INDEX.open("rb") as fh:
        payload = pickle.load(fh)                               # noqa: S301 (own artefact)
    bm25, awards = payload["bm25"], payload["awards"]
    out = {
        "indexed_awards": len(awards),
        "citation_fields_stored": sorted(awards[0].keys()) if awards else [],
        "bm25_keeps_per_document_term_counts": hasattr(bm25, "doc_freqs"),
        "vocabulary_size": len(getattr(bm25, "idf", {})),
        "honorific_tokens": list(HONORIFICS),
        "awards_with_an_honorific_token": docs_with_any(bm25.doc_freqs, HONORIFICS),
        "note": ("term counts are tokens of the unredacted award text; no award text "
                 "or token is written here"),
    }
    write_json(OUT, out, script=__file__, inputs=[INDEX])
    print({k: v for k, v in out.items() if k != "note"})


if __name__ == "__main__":
    main()
