"""A7: the benefit-illustration parser, on the prescribed layouts.

The illustrations here are synthetic (``bima.ulip.synthetic``): no real filled-in
illustration was available (``reports/A7_ulip.md``). Rendering one to the
Annexure text and reading it back must give back the same figures.
"""
from __future__ import annotations

import pytest

from bima.ulip import parse, synthetic
from bima.ulip.illustration import Illustration, Row, Scenario, Source, problems

FIELDS = ("year", "premium", "mortality", "other_charges", "gst", "fund_end", "surrender",
          "death_benefit")


@pytest.fixture(scope="module")
def ulip():
    return synthetic.ulip(premium=100000, premium_term=10, policy_term=15, age=35,
                          sum_assured=1000000)


def test_annexure_1_round_trip(ulip):
    got = parse.parse_text(synthetic.render_annexure_1(ulip))
    ill = got["illustration"]
    assert got["layout"] == 1 and ill.kind == "linked"
    assert (ill.policy_term, ill.premium_term, ill.age) == (15, 10, 35)
    assert ill.sum_assured == 1000000 and ill.annual_premium == 100000
    for label in ("4%", "8%"):
        want, have = ulip.scenario(label).rows, ill.scenario(label).rows
        assert len(have) == 15
        for a, b in zip(want, have, strict=True):
            assert [getattr(a, f) for f in FIELDS] == [getattr(b, f) for f in FIELDS]
    assert ill.scenario("8%").printed_net_yield_pct == ulip.scenario("8%").printed_net_yield_pct
    assert ill.scenario("4%").printed_net_yield_pct is None
    assert ill.source.kind == "parsed"


def test_the_column_number_line_is_not_year_one(ulip):
    rows = parse.parse_text(synthetic.render_annexure_1(ulip))["illustration"].scenario("4%").rows
    assert rows[0].premium == 100000


def test_rows_keep_their_line_and_page(ulip):
    text = synthetic.render_annexure_1(ulip)
    text = text.replace("Part A", "\fPart A")          # Part A starts on page 2
    rows = parse.parse_text(text)["illustration"].scenario("8%").rows
    assert rows[0].page == 2 and rows[0].line is not None


def test_dashes_are_blanks_not_zeros(ulip):
    text = synthetic.render_annexure_1(ulip).splitlines()
    i = next(i for i, ln in enumerate(text) if ln.startswith("15 "))
    cells = text[i].split()
    cells[1] = "-"
    text[i] = " ".join(cells)
    rows = parse.parse_text("\n".join(text))["illustration"].scenario("4%").rows
    assert rows[-1].premium is None


def test_a_short_row_is_reported_not_guessed(ulip):
    text = synthetic.render_annexure_1(ulip).splitlines()
    i = next(i for i, ln in enumerate(text) if ln.startswith("3 "))
    text[i] = " ".join(text[i].split()[:-1])
    got = parse.parse_text("\n".join(text))
    assert any("13 numbers, expected 14" in u for u in got["unread"])
    assert [r.year for r in got["illustration"].scenario("8%").rows][:3] == [1, 2, 4]


def test_annexure_6_round_trip():
    e = synthetic.endowment(premium=50000, premium_term=10, policy_term=15, age=35,
                            sum_assured=500000, maturity=850000)
    got = parse.parse_text(synthetic.render_annexure_6(e))
    ill = got["illustration"]
    assert got["layout"] == 6 and ill.kind == "non_linked" and ill.participating is False
    g = ill.scenario("guaranteed").rows
    assert g[-1].maturity_benefit == 850000 and g[0].premium == 50000
    assert [r.surrender for r in g] == [r.surrender for r in e.scenario("guaranteed").rows]
    assert (ill.policy_term, ill.premium_term) == (15, 10)


def test_annexure_4_and_other_text_go_to_the_form():
    got = parse.parse_text("Annexure 4 : BI for Non - Linked Par Products - Life\n1 2 3")
    assert got["illustration"] is None and "form" in got["unread"][0]
    got = parse.parse_text("Dear customer, thank you for your premium.")
    assert got["illustration"] is None and "does not look like" in got["unread"][0]


def test_missing_header_fields_are_listed(ulip):
    text = "\n".join(ln for ln in synthetic.render_annexure_1(ulip).splitlines()
                     if not ln.startswith(("Age", "Sum assured", "Name of the Product")))
    got = parse.parse_text(text)
    for field in ("age", "sum assured", "product name"):
        assert any(u.startswith(field) for u in got["unread"]), field


def test_uin_is_read():
    text = synthetic.render_annexure_1(synthetic.ulip(
        premium=50000, premium_term=5, policy_term=10, age=30, sum_assured=500000))
    text = text.replace("not applicable (synthetic)", "104L084V08")
    assert parse.parse_text(text)["illustration"].uin == "104L084V08"


def test_pdf_rows_are_rebuilt_from_word_positions(ulip):
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open()
    page = doc.new_page(width=1200, height=900)
    y = 40
    for line in synthetic.render_annexure_1(ulip).splitlines():
        x = 30
        # one text object per cell, as a PDF table stores it
        for tok in line.split():
            page.insert_text((x, y), tok, fontsize=7)
            x += 6 * len(tok) + 12
        y += 14
    text, reason = parse.pdf_text(doc.tobytes())
    assert reason is None
    ill = parse.parse_text(text)["illustration"]
    assert ill.scenario("8%").rows[-1].fund_end == ulip.scenario("8%").rows[-1].fund_end


def test_problems_flag_an_illustration_that_stops_early_and_a_net_yield_at_4():
    rows = [Row(year=1, premium=1000, fund_end=900)]
    ill = Illustration(kind="linked", policy_term=10, premium_term=5, annual_premium=1000,
                       scenarios=[Scenario(label="4%", gross_pct=4, rows=rows,
                                           printed_net_yield_pct=2.0)],
                       source=Source(kind="manual"))
    msgs = " | ".join(problems(ill))
    assert "before the policy term" in msgs and "only at 8%" in msgs


def test_outlays_prefer_the_premium_paid_with_gst():
    ill = synthetic.endowment(premium=50000, premium_term=3, policy_term=5, age=35,
                              sum_assured=500000, maturity=170000)
    assert ill.outlays() == [50000, 50000, 50000]
    ill = ill.model_copy(update={"premium_paid_year1": 52250, "premium_paid_later": 51125})
    assert ill.outlays() == [52250, 51125, 51125]
