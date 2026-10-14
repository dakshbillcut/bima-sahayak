"""Redaction: private names, addresses and identifiers go; the Ombudsman, amounts and dates stay."""
from __future__ import annotations

from bima.privacy.redact import redact, redact_award

HEADER = ("PROCEEDINGS BEFORE THE INSURANCE OMBUDSMAN, STATE OF CHANDIGARH | OMBUDSMAN - Dr. D K Verma |\n"
          "Case of Shri Jagjit Singh Sarai V/S Reliance Nippon Life Insurance Co. Ltd. |\n"
          "Policy No: | 52818855, 52901706 |\n")


def test_private_names_go_and_the_ombudsman_stays():
    out = redact(HEADER)
    assert "Jagjit" not in out and "Sarai" not in out
    assert "D K Verma" in out


def test_every_policy_number_in_a_list_goes():
    out = redact(HEADER)
    assert "52818855" not in out and "52901706" not in out


def test_relation_markers_addresses_and_contacts():
    t = ("Mr. Ramesh Chand Sharma S/o Sh. Bala Nand Sharma, VPO- Kalahar, Tehsil- Theog, "
         "Distt.- Shimla. Call 9876543210 or ram.s@example.com. PAN ABCDE1234F.")
    out = redact(t)
    for leak in ("Ramesh", "Bala Nand", "Kalahar", "Theog", "9876543210", "ram.s@", "ABCDE1234F"):
        assert leak not in out, leak


def test_amounts_and_dates_stay():
    t = "The insurer paid Rs.500000 and Rs. 12,50,000 on 12.03.2019; the claim was Rs 10000000."
    assert redact(t) == t


def test_names_held_in_the_record_are_found_wherever_they_recur():
    award = {"complainant": "Smt. Kamala Devi Rao", "full_text": "The complainant Kamala Devi Rao stated ..."}
    assert "Kamala" not in redact_award(award)
