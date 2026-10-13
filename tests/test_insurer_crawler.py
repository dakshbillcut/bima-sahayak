"""Tests for insurer document classification and UIN extraction.

Both rules here were wrong in the first crawl and both failed silently, which
is the reason they are tested rather than trusted: a misclassified document
still lands in the manifest, and a UIN that never matches just leaves a column
empty. Neither raises anything.
"""
from __future__ import annotations

import pytest

from bima.acquisition.insurer_crawler import UIN_PAT, classify

# ------------------------------------------------------------ classification


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://x.com/docs/Arogya-Sanjeevani_CIS.pdf", "cis"),
        ("https://x.com/docs/customer-information-sheet.pdf", "cis"),
        ("https://x.com/docs/optima-policy-wording.pdf", "wording"),
        ("https://x.com/docs/terms-and-conditions.pdf", "wording"),
        ("https://x.com/docs/health-brochure.pdf", "brochure"),
        ("https://x.com/docs/prospectus.pdf", "brochure"),
        # Was "other" before the life-vocabulary pass added a form category.
        # "form" is the more accurate label, and the reclassification is the
        # point: 448 of one insurer's archived PDFs are customer forms.
        ("https://x.com/docs/claim-form.pdf", "form"),
        ("https://x.com/docs/annual-report-2023.pdf", "filing"),
    ],
)
def test_documents_classify_from_their_filename(url, expected):
    assert classify(url) == expected


def test_the_directory_does_not_override_the_filename():
    """A brochure filed under /policy-wordings/ is still a brochure.

    Matching the whole URL sees "wordings" in the path and mislabels it, which
    silently pollutes the wording set with marketing material.
    """
    assert classify("https://x.com/policy-wordings/optima-brochure.pdf") == "brochure"
    assert classify("https://x.com/brochures/optima-policy-wording.pdf") == "wording"


def test_the_directory_is_still_used_when_the_filename_says_nothing():
    assert classify("https://x.com/policy-wordings/download.pdf") == "wording"


@pytest.mark.parametrize(
    "filename",
    [
        "Arogya-Sanjeevani_CIS.pdf",
        "Extra-Care-Plus_CIS.pdf",
        "Global-Health-Care_CIS.pdf",
        "HERizon-care-cis.pdf",
        "Mediclaim-Insurance_CIS.pdf",
    ],
)
def test_underscore_separated_cis_filenames_are_recognised(filename):
    """The '_CIS.pdf' convention is everywhere and '\\bcis\\b' misses all of it.

    An underscore is a word character, so the word boundary never holds
    before 'CIS'. These files were being filed as 'other', which understated
    the CIS haul without any visible error.
    """
    assert classify(f"https://x.com/docs/{filename}") == "cis"


def test_cis_is_not_matched_inside_an_unrelated_word():
    for word in ("precision", "decision", "cisplatin"):
        assert classify(f"https://x.com/docs/{word}-notes.pdf") != "cis"


# --------------------------------------------------------------------- UIN


def test_uin_is_found_in_a_percent_decoded_url():
    """The bug that emptied the UIN column across 3,499 documents.

    Insurer URLs encode spaces as %20. The '0' of '%20' is a word character,
    so the leading \\b in the UIN pattern never held and nothing matched.
    Decoding first is what makes it work.
    """
    from urllib.parse import unquote

    url = (
        "https://uiic.co.in/web/sites/default/files/Policy-Document/"
        "Samaveshi%20Suraksha%20Health%20Insurance%20Policy%20%28%20UIN%20"
        "UIIHLIP23214V012223%29%20w.e.f%2001.10.2024.pdf"
    )
    assert UIN_PAT.search(url.upper()) is None, "encoded URL should not match"
    match = UIN_PAT.search(unquote(url).upper())
    assert match is not None
    assert match.group(1) == "UIIHLIP23214V012223"


@pytest.mark.parametrize(
    "uin",
    [
        "UIIHLIP23214V012223",   # United India, health indemnity
        "HDFHLIP21024V032021",   # HDFC ERGO
        "NIAHLIP22012V012122",   # New India
    ],
)
def test_real_uin_shapes_match(uin):
    assert UIN_PAT.search(f"Product ( UIN {uin} ) v2") is not None


@pytest.mark.parametrize(
    "text",
    [
        "no uin here",
        "ABC12345V012223",          # missing the line-of-business segment
        "UIIHLIP23214X012223",      # 'V' separator missing
    ],
)
def test_non_uin_strings_do_not_match(text):
    assert UIN_PAT.search(text.upper()) is None


# ------------------------------------------------- life-insurance vocabulary


@pytest.mark.parametrize(
    "filename",
    [
        "SBI_Life_Annuity_Plus_Policy_Document_Form_63.pdf",
        "eShield_Policy_Document_Form_13_uploaded.pdf",
        "Grameen_Bima_Policy_Document_17oct2016.pdf",
        "PMJJBY_Policy_Document_18oct2016.pdf",
        "Flexi_Smart_Plus_Policy_Document_Form_50_Uploaded.pdf",
    ],
)
def test_life_policy_documents_classify_as_wordings(filename):
    """Life insurers say "policy document", not "policy wording".

    A health-tuned pattern found exactly 1 wording in 3,873 archived SBI Life
    PDFs; adding the life vocabulary found 88. The missing 87 were real
    policy documents hidden in "other".
    """
    assert classify(f"https://x.com/docs/{filename}") == "wording"


@pytest.mark.parametrize(
    "filename",
    [
        "L3_balance_sheet.pdf",
        "L-28_ULIP_NAV_07-08.pdf",
        "L5_commission_expenses.pdf",
        "L-16_fixed_assets_mar11.pdf",
        "SBI_Life_ULIP_News_Letter_August2015.pdf",
        "Tender_Document_Pest_Control_19may2017.pdf",
        "L-10-and-L11-Reserves-and-Surplus-and-Borrowings.pdf",
    ],
)
def test_regulatory_filings_are_labelled_not_pooled(filename):
    """~2,200 of one life insurer's 3,873 archived PDFs are IRDAI public
    disclosures. Left unlabelled they swamp "other" and hide what is there."""
    assert classify(f"https://x.com/docs/{filename}") == "filing"


@pytest.mark.parametrize(
    "filename",
    [
        "Interest_Waiver_Request_Form_30jan2017.pdf",
        "Indemnity_Bond_for_Duplicate_Policy_Issuance_7feb2017.pdf",
        "Nomination_Change_Form.pdf",
    ],
)
def test_customer_forms_are_labelled(filename):
    assert classify(f"https://x.com/docs/{filename}") == "form"


def test_a_policy_document_is_not_mistaken_for_a_filing():
    """Both patterns can match a name like "Policy_Document_Form_63".
    Document types are checked first, so the wording wins."""
    assert classify("https://x.com/SBI_Annuity_Policy_Document_Form_63.pdf") == "wording"


def test_health_wording_vocabulary_still_works():
    """The life terms must not displace the health ones."""
    assert classify("https://x.com/optima-policy-wording.pdf") == "wording"
    assert classify("https://x.com/Arogya-Sanjeevani_CIS.pdf") == "cis"
