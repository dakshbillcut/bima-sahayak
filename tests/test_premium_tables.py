"""Known-answer tests for premium tables read from prospectus text (B5.2)."""
from __future__ import annotations

from bima.parsing.premium_tables import AGE_LABEL, monotonic_breaks, tables_on_page

# As PyMuPDF prints HDFC ERGO's Arogya Sanjeevani prospectus, p.25 (cut short).
AROGYA = "\n".join([
    "Arogya Sanjeevani Policy, HDFC ERGO. I UIN - HDFHLIP20175V011920", "Premium Chart",
    "Gross Premium Table excluding tax:", "Age-", "Band", "50,000", "100,000", "150,000",
    "0-17", "2,494", "2,785", "3,011",
    "18-35", "3,219", "3,594", "3,886",
    ">80", "19,985", "22,317", "24,127",
    "Age-", "Band", "400,000 450,000 500,000",
    "0-17", "3,729", "3,806", "4,004",
    "18-35", "4,812", "4,912", "5,166",
    "36-45", "5,718", "5,836", "6,139",
])
# Health Wallet, p.29: Indian digit grouping, a non-age row, an age in days.
WALLET = "\n".join([
    "Annexure 2. Gross Premium exclusive of GST", "Tier 1: Delhi, Gurgaon", "A.",
    "Zero Deductible", "i.", "1 Adult", "Age Bands/Sum", "Insured", "3,00,000", "5,00,000",
    "Reserve Benefit", "5,000", "5,000",
    "91 Days -17 Year", "11077", "12176",
    "18-25", "13021", "13980",
    "60", "22995", "27363",
    "Some closing note",
])


def test_two_tables_on_one_page_with_their_columns():
    ts = tables_on_page(AROGYA, page=25)
    assert [t.sums_insured for t in ts] == [[50000, 100000, 150000], [400000, 450000, 500000]]
    assert ts[0].rows[0] == ("0-17", [2494, 2785, 3011])
    assert ts[0].rows[-1] == (">80", [19985, 22317, 24127])
    assert ts[1].rows[2] == ("36-45", [5718, 5836, 6139])
    assert ts[0].tax_basis == "excluding GST" and "Premium Chart" in ts[0].label
    assert [t.index for t in ts] == [0, 1] and monotonic_breaks(ts[0]) == 0


def test_indian_grouping_a_skipped_row_and_the_label_kept_verbatim():
    (t,) = tables_on_page(WALLET, page=29)
    assert t.sums_insured == [300000, 500000]
    assert t.skipped_rows == ["Reserve Benefit"]
    assert [r[0] for r in t.rows] == ["91 Days -17 Year", "18-25", "60"]
    assert "Zero Deductible" in t.label and "1 Adult" in t.label and "Tier 1" in t.label


def test_a_misaligned_table_is_dropped_not_partly_read():
    text = "\n".join(["Age", "50,000", "100,000", "0-17", "2,494", "18-35", "3,219", "3,594"])
    assert tables_on_page(text, page=1) == []


def test_age_labels():
    for ok in ["0-17", "18 - 35", "> 70", ">80", "91 Days -17 Year", "60", "76+", "36 to 45"]:
        assert AGE_LABEL.match(ok), ok
    for bad in ["Reserve Benefit", "Tier 1: Delhi", "5,000"]:
        assert not AGE_LABEL.match(bad), bad


def test_wrapped_headings_and_cells_not_offered():
    # Health Wallet p.52/63: "10,00,00" + "0" is one heading; "-" or "0" is not offered.
    text = "\n".join(["Age Bands/Sum", "Insured", "3,00,000", "10,00,00", "0",
                      "91 Days -17 Year", "-", "-", "18-25", "13021", "22433",
                      "26-35", "13873", "0", "36-45", "15483", "25512"])
    (t,) = tables_on_page(text, page=52)
    assert t.sums_insured == [300000, 1000000]
    assert t.rows[0] == ("91 Days -17 Year", [None, None])
    assert t.rows[2] == ("26-35", [13873, None])


def test_top_up_columns_are_deductibles_at_one_sum_insured():
    # Optima Super Secure prospectus p.19 (cut short).
    text = "\n".join(["Gross Premium Tables (Exclusive of Taxes) -", "Individual sum Insured",
                      "Sum", "Insured", "500000", "Deductible 100000 200000 300000", "Age", "Group",
                      "0-17", "2,315", "1,850", "1,690", "18-35", "2,570", "2,055", "1,880",
                      "36-45", "2,900", "2,300", "2,100"])
    (t,) = tables_on_page(text, page=19)
    assert t.column_kind == "deductible" and t.columns == ["100000", "200000", "300000"]
    assert t.fixed_sum_insured == 500000 and t.sums_insured == []
    assert t.rows[0] == ("0-17", [2315, 1850, 1690]) and monotonic_breaks(t) == 0


def test_family_composition_columns():
    # my:health Koti Suraksha p.63 (cut short).
    text = "\n".join(["Gross Premium (Excl. GST) for Section A.", "Tier 1a", "Sum Insured",
                      "50,00,000", "Age", "1A", "2A", "2A 1C", "Additional", "Child",
                      "0-17", "11,285", "NA", "NA", "NA",
                      "18-35", "14,456", "21,684", "25,298", "3,615",
                      "36-45", "17,110", "25,665", "29,942", "4,278"])
    (t,) = tables_on_page(text, page=63)
    assert t.column_kind == "members" and t.columns == ["1A", "2A", "2A 1C", "Additional Child"]
    assert t.fixed_sum_insured == 5000000 and t.tax_basis == "excluding GST"
    assert t.rows[0] == ("0-17", [11285, None, None, None])


def test_two_tables_printed_side_by_side_are_dropped_not_interleaved():
    # Chola Classic Health Family Floater prospectus p.12: two plans' grids side by side, so
    # the text alternates rows of the two tables under a repeated "Age" header.
    text = "\n".join([
        "16. Premium Table", "Plan1-2Adults", "Plan5-1Adult+1Child",
        "Age", "100,000", "200,000", "Age", "100,000", "200,000",
        "18-35", "3,314", "5,170", "18-35", "3,260", "5,008",
        "36-45", "3,653", "5,912", "36-45", "3,593", "5,728",
        "46-50", "5,064", "8,477", "46-50", "4,981", "8,212",
    ])
    rejected: list = []
    assert tables_on_page(text, page=12, rejected=rejected) == []
    assert len(rejected) == 1 and "repeat" in rejected[0][1]


def test_columns_repeating_one_sum_insured_are_not_read_as_sums_insured():
    # IFFCO-Tokio Critical Illness Benefit (Micro) p.11: Year 1/2/3 premiums, each headed 1,00,000.
    text = "\n".join([
        "RATING CHART", "Year 1 Premium", "Year 2 Premium", "Year 3 Premium", "Age/SI",
        "1,00,000", "1,00,000", "1,00,000",
        "<25", "257", "238", "221", "25-35", "326", "302", "281", "36-40", "422", "391", "363",
    ])
    rejected: list = []
    assert tables_on_page(text, page=11, rejected=rejected) == []
    assert "sum insured" in rejected[0][1]
