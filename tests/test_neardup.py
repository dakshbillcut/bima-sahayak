"""Near-duplicate detection by MinHash over word shingles (experiment protocol 2.0, item 2)."""
from __future__ import annotations

import random

from bima.eval.neardup import clusters, jaccard, near_duplicate_pairs, shingles

BASE = (" ".join(f"word{i}" for i in range(400))
        + " the complainant was hospitalised for treatment of a cataract and the insurer"
        " repudiated the claim citing the waiting period clause of the policy")


def _edit(text: str, n: int, seed: int) -> str:
    rng = random.Random(seed)
    words = text.split()
    for _ in range(n):
        words[rng.randrange(len(words))] = f"x{rng.randrange(10**6)}"
    return " ".join(words)


def test_shingles_are_case_and_whitespace_insensitive():
    assert shingles("A  b c D e", k=2) == shingles("a b\nc d E", k=2)


def test_jaccard_known_values():
    assert jaccard({1, 2}, {1, 2}) == 1.0
    assert jaccard({1, 2}, {3}) == 0.0
    assert jaccard({1, 2, 3}, {2, 3, 4}) == 0.5
    assert jaccard(set(), set()) == 1.0


def test_a_lightly_edited_copy_is_found_and_unrelated_text_is_not():
    texts = {"a": BASE, "b": _edit(BASE, 5, seed=1),
             "c": " ".join(f"other{i}" for i in range(400))}
    pairs = near_duplicate_pairs(texts, threshold=0.8)
    assert [(p.a, p.b) for p in pairs] == [("a", "b")]
    assert pairs[0].jaccard >= 0.8


def test_the_threshold_is_on_exact_jaccard_not_the_estimate():
    heavy = _edit(BASE, 120, seed=2)          # well under 0.8 shared shingles
    assert jaccard(shingles(BASE), shingles(heavy)) < 0.8
    assert near_duplicate_pairs({"a": BASE, "b": heavy}, threshold=0.8) == []


def test_result_does_not_depend_on_input_order():
    texts = {f"t{i}": _edit(BASE, i, seed=i) for i in range(6)}
    texts["z"] = " ".join(f"unrelated{i}" for i in range(300))
    one = near_duplicate_pairs(texts, threshold=0.8)
    two = near_duplicate_pairs(dict(reversed(list(texts.items()))), threshold=0.8)
    assert one == two


def test_clusters_are_transitive_and_sorted():
    assert clusters(["a", "b", "c", "d"], [("a", "b"), ("b", "c")]) == [["a", "b", "c"], ["d"]]
