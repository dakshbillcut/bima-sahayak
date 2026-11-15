"""B5 advisor data: figures as printed in NSS 75th round Tables A10 and A16."""
from __future__ import annotations

from decimal import Decimal

import pytest

from bima.advisor_data import (
    age_group,
    ailment_categories,
    cost_per_case,
    hospitalisation_rate,
    household_basket,
    premium_rows,
)


@pytest.mark.parametrize("age,label", [(0, "0-4"), (4, "0-4"), (5, "5-14"), (29, "15-29"),
                                       (30, "30-44"), (59, "45-59"), (60, "60-69"),
                                       (74, "70-74"), (79, "75-79"), (80, "80+"), (101, "80+")])
def test_ages_fall_in_the_table_groups(age, label):
    assert age_group(age) == label


def test_rates_are_the_printed_ones():
    # Table A10, p. A-12: urban 45-59 all 49; urban 70-74 male 146; rural 0-4 female 17.
    assert hospitalisation_rate(50, sector="urban").value == 49
    assert hospitalisation_rate(72, sex="male", sector="urban").value == 146
    assert hospitalisation_rate(3, sex="female", sector="rural").value == 17
    r = hospitalisation_rate(50)
    assert r.table == "A10" and "52" in r.page and "childbirth" in r.note


def test_costs_are_the_printed_ones_with_their_year():
    # Table A16, p. A-19: urban private cancers 1,06,548; rural+urban public any ailment 4,452.
    c = cost_per_case("Cancers", hospital="private", sector="urban")
    assert c.value == 106548 and c.price_year == "2017-18" and c.table == "A16"
    assert cost_per_case("Any ailment", hospital="public", sector="rural+urban").value == 4452
    assert "Eye ailments" in ailment_categories()


def test_unknown_inputs_are_refused_not_guessed():
    with pytest.raises(ValueError):
        cost_per_case("Broken heart")
    with pytest.raises(ValueError):
        hospitalisation_rate(40, sector="metro")
    with pytest.raises(ValueError):
        hospitalisation_rate(-1)


def test_household_basket_adds_member_rates_and_says_what_it_is():
    b = household_basket([(38, "male"), (36, "female"), (9, "male")], sector="urban")
    # Table A10 urban: 30-44 male 24, female 33; 5-14 male 21 -> 78 per 1,000.
    assert b["expected_admissions_per_year"] == pytest.approx(0.078)
    assert b["average_cost_per_admission"]["value"] == 38822.0      # urban private, any ailment
    assert b["expected_cost_per_year_2017_18_rupees"] == float(
        (Decimal("0.078") * 38822).quantize(Decimal("1")))
    assert any("2017-18" in c for c in b["caveats"])


def test_premiums_say_why_there_are_none():
    rows, why = premium_rows()
    assert rows == [] and "quote engines" in why
