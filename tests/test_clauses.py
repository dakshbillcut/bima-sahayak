"""Clause segmentation of policy wordings (B6 step 1)."""
from __future__ import annotations

from bima.parsing.clauses import MAX_CHARS, MIN_CHARS, segment_pages

HEADER = "En Ultimate Care - CHIHLIP27063V012627"


def page(n: int, body: str) -> str:
    return f"{n}\n{HEADER}\n \n{body}\n"


PAGES = [
    page(1, "2.1.13. Deductible is a cost-sharing requirement under a health insurance \n"
            "policy that provides that the Insurer will not be liable for a specified \n"
            "rupee amount.\n2.1.14. Dental Treatment means a treatment related to teeth "
            "including:\na. \nfillings, and\nb. \ncrowns and extractions."),
    page(2, "2.1.15. Disclosure to Information Norm: The Policy shall be void in the event "
            "of non-disclosure of any material fact.\nExcl04 Investigation and Evaluation: "
            "expenses related to any admission primarily for diagnostics are excluded."),
    page(3, "3. Ok.\n4.2 Room rent is payable up to 1% of the sum insured per day, and "
            "associated medical expenses shall be payable proportionately."),
]


def test_numbered_headings_start_clauses_and_sub_items_stay_inside():
    cl = segment_pages(PAGES, doc_id="d")
    heads = [c.heading for c in cl]
    assert heads[:4] == ["2.1.13", "2.1.14", "2.1.15", "Excl04"]
    dental = cl[1]
    assert "fillings" in dental.text and "crowns" in dental.text


def test_repeated_header_and_page_numbers_are_removed():
    for c in segment_pages(PAGES, doc_id="d"):
        assert HEADER not in c.text


def test_pages_and_ids_are_recorded():
    cl = segment_pages(PAGES, doc_id="d")
    assert cl[0].page == 1 and cl[2].page == 2
    assert len({c.clause_id for c in cl}) == len(cl)
    assert all(c.clause_id.startswith("d:") for c in cl)


def test_short_fragments_merge_into_the_previous_clause():
    cl = segment_pages(PAGES, doc_id="d")
    assert all(len(c.text) >= MIN_CHARS for c in cl)
    assert any("3. Ok." in c.text for c in cl)


def test_long_clauses_split_at_sentence_ends():
    long_body = "5.1 " + " ".join(f"Sentence number {i} about cover." for i in range(200))
    cl = segment_pages([page(1, long_body), page(2, "6. End of the wording text here.")],
                       doc_id="d")
    parts = [c for c in cl if c.heading == "5.1"]
    assert len(parts) > 1
    assert all(len(c.text) <= MAX_CHARS for c in parts)
    assert all(c.text.rstrip().endswith(".") for c in parts)
