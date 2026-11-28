"""A2 award check: the quote check, the Rs 1 comparison and the award-stated spec builder."""
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

from bima.engine.claims import adjudicate
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import Limit, LimitBasis, SubLimit

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("a2check", ROOT / "scripts" / "a2_awards_engine_check.py")
a2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(a2)


def test_quote_check_collapses_whitespace_and_flags_missing_quotes():
    strata = {"x": "S1"}
    texts = {"x": "claim of Rs.2,04,156/- was\n  lodged by the complainant"}
    good = {"x": {"award_id": "x", "stratum": "S1", "fields": {"claimed": [204156, "Rs.2,04,156/- was lodged"]},
                  "ground": "", "ruling": ["closed", "lodged by the"]}}
    assert a2.check_reading(strata, texts, good)["quotes_not_found"] == []
    bad = {"x": {**good["x"], "ruling": ["closed", "dismissed"]}}
    assert a2.check_reading(strata, texts, bad)["quotes_not_found"] == [{"award_id": "x", "quote": "dismissed"}]


def test_comparison_is_within_one_rupee():
    assert a2.cmp(Decimal("24000.30"), 24000) is True
    assert a2.cmp(Decimal("35880.80"), 35881) is True
    assert a2.cmp(Decimal("60000"), 65000) is False
    assert a2.cmp(Decimal("1"), None) is None


def test_award_stated_spec_applies_only_the_stated_terms():
    """SI 90,000 with a 5% bonus caps a 1,24,168 claim at 94,500 (award ba79110f577f472d)."""
    adj = adjudicate(a2.spec(si=90000, cb_pct=5),
                     a2.claim("t", [a2.ln("hospitalisation", ChargeHead.OTHER, 124168)]))
    assert adj.payable_amount == Decimal("94500.00")
    cap = SubLimit(name="hysterectomy", limit=Limit(basis=LimitBasis.PCT_SUM_INSURED, percent=Decimal(20)))
    adj = adjudicate(a2.spec(si=100000, sub_limits=[cap]),
                     a2.claim("t2", [a2.ln("surgery", ChargeHead.PROCEDURE, 70125)],
                              diagnosis="Total Abdominal Hysterectomy"))
    assert adj.payable_amount == Decimal("20000.00")
