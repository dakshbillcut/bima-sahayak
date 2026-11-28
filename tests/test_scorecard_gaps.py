"""Silent bug 25: a scorecard gap says only what its source supports.

The cards once said cashless approval time is "not published by IRDAI or
insurers". The extractor's own scope note says no source states that: the
Lok Sabha reply covers claim rejection reasons only. Known answer: the
cashless gap says the figure was not found and that no official statement
says it is unpublished, and it cites the scope note.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_scorecard",
                                               ROOT / "scripts" / "build_scorecard.py")
bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bs)

SCOPE = "The reply covers insurer-wise claim REJECTION REASONS only."


def test_cashless_gap_claims_no_official_non_publication():
    gap = bs.not_published_gaps({"scope_note": SCOPE})["cashless_approval_time"]
    assert "not published by" not in gap["status"]
    assert gap["status"].startswith("not found in the NL forms")
    assert "no official statement found that it is unpublished" in gap["status"]
    assert gap["source"] == SCOPE


def test_rejection_reasons_gap_cites_its_reply_or_says_none_recorded():
    primary = {"house": "Lok Sabha", "question": "Unstarred Question No. 1146",
               "date_as_printed": "24TH JULY, 2026", "url": "u", "quote": "q", "extra": "x"}
    gaps = bs.not_published_gaps({"primary": primary})
    assert gaps["claim_rejection_reasons"]["source"] == {k: primary[k] for k in (
        "house", "question", "date_as_printed", "url", "quote")}
    assert bs.not_published_gaps(None)["claim_rejection_reasons"]["source"] == \
        "source not yet recorded"
    assert bs.not_published_gaps(None)["cashless_approval_time"]["source"] == "not recorded"
