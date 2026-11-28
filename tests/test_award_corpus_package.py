"""B9: the dataset card the award corpus package writes (README.md on Hugging Face)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("package_award_corpus",
                                               ROOT / "scripts" / "package_award_corpus.py")
pkg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pkg)


def test_card_is_yaml_header_then_the_datasheet_unchanged():
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    out = pkg.card(sheet)
    assert out.startswith("---\n")
    header, _, body = out[4:].partition("\n---\n\n")
    assert body == sheet
    assert "pretty_name:" in header


def test_card_states_the_owners_licence_and_grants_nothing_more():
    header = pkg.CARD_HEADER.lower()
    assert "license: other" in header
    assert "license_name: no-licence-granted-research-use-only" in header   # Hub wants a slug
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    assert "No licence granted; research use only" in pkg.card(sheet)
    for open_licence in ("cc-by", "cc0", "mit", "apache", "odc", "pddl"):
        assert open_licence not in header


def test_datasheet_has_a_takedown_contact():
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    assert "to be supplied" not in sheet.lower()
    assert "dc163@snu.edu.in" in sheet



OWNER_COLLECTION_TEXT = (
    "The award books were downloaded from the Council for Insurance Ombudsmen website "
    "(cioins.co.in) in September 2026, including books not linked from the monthly archive, "
    "which were found by trying file addresses that follow the site's naming pattern. The "
    "collector sent up to six requests in parallel with no delay and did not check robots.txt "
    "at the time.")


def test_datasheet_states_how_the_books_were_collected_in_the_owners_words():
    """Owner, 28 Nov 2026 (item 5.3): the old "robots.txt checked first, rate-limited" was
    not supported by the probe code (six parallel requests, no delay, no robots entry)."""
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    assert "robots.txt checked first" not in sheet
    assert "rate-limited" not in sheet
    assert OWNER_COLLECTION_TEXT in sheet
    assert "https://www.cioins.co.in/robots.txt` on 28 November 2026 returned HTTP 404" in sheet


def test_datasheet_says_what_personal_data_the_release_keeps_and_why():
    sheet = (ROOT / "docs" / "AWARD_CORPUS_DATASHEET.md").read_text(encoding="utf-8")
    assert "names, phone numbers, addresses and email addresses" in sheet
    assert "(N3, 11 Nov 2026)" in sheet and "No pseudonymisation was applied" in sheet

AADHAAR_TOKEN = "[AADHAAR-SHAPED NUMBER REMOVED]"
PAN_TOKEN = "[PAN-SHAPED STRING REMOVED]"


def test_aadhaar_shaped_groups_are_masked():
    text, n = pkg.mask_ids("3.Adhar card no. 1234 5678 9012  submitted by Complainant")
    assert text == f"3.Adhar card no. {AADHAAR_TOKEN}  submitted by Complainant"
    assert n == {"aadhaar_shaped": 1, "pan_shaped": 0}
    text, _ = pkg.mask_ids("policy no. 1234-5678-9012 was taken")
    assert AADHAAR_TOKEN in text and "1234" not in text


def test_pan_shaped_strings_are_masked():
    text, n = pkg.mask_ids("KYC of PAN Card No. ABCDE1234F is tallying.")
    assert text == f"KYC of PAN Card No. {PAN_TOKEN} is tallying."
    assert n == {"aadhaar_shaped": 0, "pan_shaped": 1}


def test_complaint_and_award_numbers_are_left_alone():
    for ref in ("Complaint No: PUN-L-0123-2021-0456", "AWARD NO: BHU-L-0029-2021-0301",
                "AWARD NO:IO/KOL/A/LI/2021-2022-0123", "AWARD NO: BHU-L- 0021-2021-0284",
                "AWARD NO: BHU-L\ufffd0021-2021-0285", "AWARD NO: BHU-L\u20140021-2021-0286",
                "AWARD NO: BHU-L\u20130021-2021-0287"):
        text, n = pkg.mask_ids(ref)
        assert text == ref, ref
        assert n["aadhaar_shaped"] == 0


def test_dates_amounts_and_short_numbers_are_left_alone():
    for s in ("commencing from 15.01.2008", "Rs. 1,50,000/-", "Sum Insured 500000",
              "dated 12-08-2019", "2019-2020", "policy 12345678 9012"):
        assert pkg.mask_ids(s)[0] == s, s


def test_mask_row_masks_every_string_field_and_counts():
    row = {"award_id": "x", "full_text": "card 1234 5678 9012 and PAN ABCDE1234F",
           "policy_no": "1111 2222 3333", "n_chars": 10, "denial_grounds": ["a"]}
    out, n = pkg.mask_row(row)
    assert AADHAAR_TOKEN in out["full_text"] and PAN_TOKEN in out["full_text"]
    assert out["policy_no"] == AADHAAR_TOKEN
    assert out["n_chars"] == 10 and out["denial_grounds"] == ["a"]
    assert n == {"aadhaar_shaped": 2, "pan_shaped": 1}
