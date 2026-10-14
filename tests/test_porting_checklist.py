"""W4 checklist and scores: known dates, every step's basis, scores side by side."""
from __future__ import annotations

from datetime import date

import pytest

from bima.api import porting as pt
from bima.porting.checklist import CLAUSE, PRACTICAL, checklist
from bima.porting.credit import porting_window

CLAUSE_Q = {"page": 18, "quote": "at least 30 days before, but not earlier than 60 days"}


def _win(today):
    return porting_window(date(2026, 12, 31), at_least_days=30, not_earlier_than_days=60,
                          today=today)


def test_dates_and_statuses_inside_the_window():
    today = date(2026, 11, 15)
    steps = checklist(_win(today), today=today, window_clause=CLAUSE_Q)
    dated = {s["what"].split(" ")[0]: s for s in steps if s["when"] != "now"}
    assert dated["Earliest"]["when"] == "2026-11-01" and dated["Earliest"]["status"] == "past"
    assert dated["Last"]["when"] == "2026-12-01" and dated["Last"]["status"] == "upcoming"
    assert dated["Your"]["when"] == "2026-12-31"


@pytest.mark.parametrize(("today", "closed"), [(date(2026, 12, 1), False),
                                               (date(2026, 12, 2), True)])
def test_the_closing_day_is_inside_and_the_next_day_is_not(today, closed):
    steps = checklist(_win(today), today=today, window_clause=CLAUSE_Q)
    assert any("has closed" in s["what"] for s in steps) is closed


def test_no_window_tells_the_person_to_ask_and_states_no_date():
    steps = checklist(None, today=date(2026, 11, 15))
    assert all(s["when"] == "now" for s in steps)
    assert any("Neither policy states a porting window" in s["what"] for s in steps)


def test_every_clause_step_carries_its_page_and_quote():
    today = date(2026, 11, 15)
    steps = checklist(_win(today), today=today, window_clause=CLAUSE_Q,
                      credits_clause={"value": ["sum_insured"], **CLAUSE_Q},
                      enhanced_clause={"value": True, **CLAUSE_Q})
    assert {s["basis"] for s in steps} <= {CLAUSE, PRACTICAL}
    for s in steps:
        if s["basis"] == CLAUSE:
            assert s["page"] and s["quote"], s


def _scored_pair():
    rows = pt.policies({})[1]["policies"]
    scored = [r["spec"] for r in rows if r["scores"] and r["scores"]["coverage"] is not None]
    if len(scored) < 2:
        pytest.skip("results/v1_scores.json has fewer than two coverage-scored policies")
    return scored[0], scored[1]


def test_scores_and_basket_side_by_side_with_the_required_wording():
    a, b = _scored_pair()
    status, body = pt.porting({"current_spec": a, "target_spec": b, "continuous_months": 30,
                               "old_sum_insured": 500000, "new_sum_insured": 500000,
                               "renewal_date": "2026-12-31", "today": "2026-11-15"})
    assert status == 200
    assert body["scores"]["current"]["coverage"] is not None
    assert body["scores"]["note"].endswith("not a recommendation to buy or not buy a policy.")
    assert body["basket"] and all({"you_pay_current", "you_pay_considered"} <= set(c)
                                  for c in body["basket"])
    assert "a ranking" in body["not_shown"]


def test_policy_list_stays_alphabetical_with_scores_attached():
    rows = pt.policies({})[1]["policies"]
    keys = [(r["insurer"], r["spec"]) for r in rows]
    assert keys == sorted(keys)
    assert sum(r["scores"] is not None for r in rows) >= 100
