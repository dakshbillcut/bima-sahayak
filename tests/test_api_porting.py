"""W4 endpoint: no ranking, the disclaimer, and a real comparison end to end."""
from __future__ import annotations

from bima.api import porting as pt


def _two():
    status, body = pt.policies({})
    assert status == 200
    star = [p["spec"] for p in body["policies"]
            if p["insurer"] == "star_health" and p["portability_clause_found"]]
    niva = [p["spec"] for p in body["policies"]
            if p["insurer"] == "niva_bupa" and p["portability_clause_found"]]
    return star[0], niva[0]


def test_list_excludes_non_inpatient_and_is_not_ranked():
    body = pt.policies({})[1]
    assert not any("Domestic-Travel" in p["spec"] or "OPD-Care" in p["spec"]
                   for p in body["policies"])
    assert "no ranking" in body["order"]
    assert body["disclaimer"].startswith("This compares wording")


def test_end_to_end_with_real_policies():
    star, niva = _two()
    status, body = pt.porting({"current_spec": star, "target_spec": niva,
                               "continuous_months": 30, "old_sum_insured": 500000,
                               "new_sum_insured": 1000000, "renewal_date": "2026-12-31",
                               "today": "2026-11-15"})
    assert status == 200
    w = body["window"]
    assert w["closes"] == "2026-12-01" and w["opens"] == "2026-11-01"   # Star: 30-60 days
    assert w["open_today"] is True and "port the entire" in w["quote"].lower()
    ped = next(x for x in body["waiting_periods_on_new_policy"] if x["kind"] == "ped")
    assert ped["served_months"] == min(30, ped["new_policy_months"])
    assert "a recommendation" in body["not_shown"]


def test_bad_input_is_a_400_not_a_crash():
    star, _ = _two()
    assert pt.porting({"current_spec": star})[0] == 400
    assert pt.porting({"current_spec": "nope", "target_spec": star, "continuous_months": 1,
                       "old_sum_insured": 1, "new_sum_insured": 1,
                       "renewal_date": "2026-12-31"})[0] == 400
    assert pt.porting({"current_spec": star, "target_spec": star, "continuous_months": 1,
                       "old_sum_insured": 1, "new_sum_insured": 1,
                       "renewal_date": "31/12/2026"})[0] == 400
