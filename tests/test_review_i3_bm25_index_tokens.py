"""Known-answer test for the I3 index check (hand-made term counts)."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "review_i3", Path(__file__).resolve().parents[1] / "scripts" / "review_i3_bm25_index_tokens.py")
review_i3 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review_i3)


def test_docs_with_any():
    docs = [{"shri": 2, "the": 5}, {"insurer": 1}, {"smt.": 1}, {}]
    assert review_i3.docs_with_any(docs, ("shri", "smt.")) == 2
    assert review_i3.docs_with_any(docs, ("mrs.",)) == 0
