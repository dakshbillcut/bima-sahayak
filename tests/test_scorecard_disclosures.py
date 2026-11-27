"""W1 disclosure figures: derivation rules, and every figure's totals reconcile.

The reconciliation tests recompute each check from the extracted values
themselves, not from the extractor's own check records, for every block a
published figure is drawn from.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from bima.scorecard import disclosures as ds

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "w1_disclosures.json"


def _v(insurer, metric_key, value, *, form="NL-37", basis="year-to-date", period="FY2024-25 Q4",
       page=1, printed=None, unit="count", line="Health"):
    return {"insurer": insurer, "period": period, "form": form, "line": line, "unit": unit,
            "period_basis": basis, "page": page, "metric_key": metric_key,
            "metric_as_printed": printed or metric_key, "value": value, "file": f"{insurer}.pdf"}


def _block(insurer, *, basis="year-to-date", period="FY2024-25 Q4", page=1, rep=10, paid=90,
           adj=None):
    rows = [_v(insurer, "paid", paid, basis=basis, period=period, page=page),
            _v(insurer, "repudiated", rep, basis=basis, period=period, page=page)]
    if adj is not None:
        rows.append(_v(insurer, "other_adj_repudiated", adj, basis=basis, period=period,
                       page=page, printed="Other Adjustment. (i) claims closed without payment"))
    return rows


def _rec(insurer, result, *, basis="year-to-date", period="FY2024-25 Q4", page=1):
    return {"insurer": insurer, "period": period, "form": "NL-37", "line": "Health",
            "unit": "count", "period_basis": basis, "page": page,
            "check": "roll-forward", "result": result}


def test_year_to_date_and_latest_period_are_preferred():
    values = (_block("A", basis="quarter", rep=50, paid=50)
              + _block("A", basis="year-to-date", rep=10, paid=90, page=2)
              + _block("A", basis="year-to-date", period="FY2023-24 Q4", rep=1, paid=1, page=3))
    fig = ds.derive({"values": values, "reconciliations": []})["A"]["figures"][0]
    assert (fig["k"], fig["n"], fig["period_basis"]) == (10, 100, "year-to-date")
    assert fig["display"] == "10.0% (10 of 100)"


def test_a_failed_check_is_shown_not_hidden():
    values = _block("A")
    out = ds.derive({"values": values, "reconciliations": [_rec("A", "fail")]})
    fig = out["A"]["figures"][0]
    assert fig["check_status"].startswith("a total check fails")


def test_other_closures_are_beside_the_share_not_inside_it():
    fig = ds.derive({"values": _block("A", adj=7), "reconciliations": []})["A"]["figures"][0]
    assert (fig["k"], fig["n"]) == (10, 100)
    assert fig["other_closures"]["count"] == 7
    assert "closed without payment" in fig["other_closures"]["label_as_printed"]


def test_an_ambiguous_period_label_is_never_used():
    values = (_block("A", basis="ambiguous", rep=50, paid=50)
              + _block("A", basis="year-to-date", period="FY2023-24 Q4", rep=1, paid=9, page=2))
    fig = ds.derive({"values": values, "reconciliations": []})["A"]["figures"][0]
    assert (fig["period"], fig["k"]) == ("FY2023-24 Q4", 1)


def test_a_held_back_form_hides_only_that_form(monkeypatch):
    monkeypatch.setitem(ds.HELD_BACK_FORMS, ("A", "NL-37"), "totals do not reconcile")
    values = _block("A") + [
        _v("A", None, 9, form="NL-39", printed="No. of claims paid: upto 1 month"),
        _v("A", None, 10, form="NL-39", printed="Total No. of claims paid")]
    out = ds.derive({"values": values, "reconciliations": []})["A"]
    assert [f["figure"] for f in out["figures"]] == ["paid_within_1_month"]
    assert out["held_back"] == [{"figure": "repudiated_share", "form": "NL-37",
                                 "reason": "totals do not reconcile"}]


def test_held_back_insurers_are_reported_but_not_shown():
    name = next(iter(ds.HELD_BACK))
    out = ds.derive({"values": _block(name), "reconciliations": []})[name]
    assert out["figures"] == [] and out["held_back"][0]["reason"] == ds.HELD_BACK[name]


@pytest.mark.parametrize(("k", "n", "text"), [(942090, 942543, ">99.9%"), (1, 100000, "<0.1%"),
                                              (5, 5, "100.0%"), (0, 5, "0.0%")])
def test_percent_never_rounds_to_a_false_extreme(k, n, text):
    assert ds._pct(k, n) == text


# ---- the real extraction --------------------------------------------------

needs_results = pytest.mark.skipif(not RESULTS.exists(), reason="results/w1_disclosures.json absent")


def _real():
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    return data, ds.derive(data)


def _block_values(data, fig, insurer):
    return [v for v in data["values"] if v["insurer"] == insurer and v["form"] == fig["form"]
            and v["period"] == fig["period"] and v["line"] == fig["line"]
            and v.get("unit") == fig["unit"] and v.get("page") == fig["page"]
            and v.get("block") == fig["block"]
            and (v.get("period_basis") or "not printed") == fig["period_basis"]]


@needs_results
def test_every_nl37_figure_rolls_forward_from_its_own_values():
    data, derived = _real()
    checked = 0
    for insurer, part in derived.items():
        for fig in part["figures"]:
            if fig["figure"] != "repudiated_share":
                continue
            vals = {v["metric_key"]: v["value"] for v in _block_values(data, fig, insurer)
                    if v.get("value") is not None}
            reported = vals.get("reported") or vals.get("booked", 0) + vals.get("reopened", 0)
            settled = vals.get("settled") or vals["paid"]
            closing = vals.get("closing") or sum(
                vals.get(k, 0) for k in ("age_lt_3m", "age_3_6m", "age_6_12m", "age_gt_1y"))
            if not closing:
                continue
            other = (fig["other_closures"] or {}).get("count", 0)
            assert vals["opening"] + reported - settled - vals["repudiated"] - other == closing, \
                (insurer, fig["period"])
            assert (fig["k"], fig["n"]) == (vals["repudiated"], settled + vals["repudiated"])
            checked += 1
    assert checked >= 5


@needs_results
def test_every_nl39_figure_buckets_sum_to_the_printed_total():
    data, derived = _real()
    checked = 0
    for insurer, part in derived.items():
        for fig in part["figures"]:
            if fig["figure"] != "paid_within_1_month":
                continue
            vals = _block_values(data, fig, insurer)
            buckets = [v["value"] or 0 for v in vals
                       if v["metric_as_printed"].startswith("No. of claims paid:")]
            total = next(v["value"] for v in vals
                         if v["metric_as_printed"] == "Total No. of claims paid")
            assert sum(buckets) == total, insurer
            assert fig["n"] == total
            checked += 1
    assert checked >= 5


@needs_results
def test_published_figures_all_pass_their_checks_and_have_a_source():
    data, derived = _real()
    for insurer, part in derived.items():
        for fig in part["figures"]:
            assert fig["check_status"] == "all total checks pass", (insurer, fig["figure"])
            assert fig["file"].startswith("data/raw/disclosures/")
