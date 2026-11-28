"""Known-answer test for the F4 review counter (hand-made rows)."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "review_f4", Path(__file__).resolve().parents[1] / "scripts" / "review_f4_failure_kinds.py")
review_f4 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review_f4)

ROWS = [
    {"split": "dev", "reconciled": False, "pays_exact": False, "items": [
        {"kind": "W_copay_rate", "label": "wrongful", "verdict": "consistent"},
        {"kind": "co_pay", "label": "correct", "verdict": "consistent"},
    ]},
    {"split": "test", "reconciled": True, "pays_exact": True, "items": [
        {"kind": "W_copay_rate", "label": "wrongful", "verdict": "not_supported"},
        {"kind": "W_prop_exempt_heads", "label": "wrongful", "verdict": "consistent"},
        {"kind": "non_payable_item", "label": "correct", "verdict": "not_supported"},
    ]},
    {"split": "test", "reconciled": False, "pays_exact": True, "items": None},
]


def test_item_failures_counts_misses_and_false_flags_only():
    got = review_f4.item_failures(ROWS)
    assert got == {
        ("dev", "W_copay_rate", "wrongful", "consistent"): 1,
        ("test", "W_prop_exempt_heads", "wrongful", "consistent"): 1,
        ("test", "non_payable_item", "correct", "not_supported"): 1,
    }


def test_bill_failures():
    got = review_f4.bill_failures(ROWS)
    assert got == {("dev", "not_reconciled"): 1, ("dev", "payout_wrong"): 1,
                   ("test", "not_reconciled"): 1}


def test_test_only_kinds():
    s = review_f4.summarise(ROWS)
    assert s["failure_kinds_test_only"] == [
        "W_prop_exempt_heads|wrongful|consistent", "non_payable_item|correct|not_supported"]
    assert s["failure_kinds_dev_only"] == ["W_copay_rate|wrongful|consistent"]
    assert s["failure_kinds_both"] == []


def test_image_rows_are_left_out():
    rows = ROWS + [{"split": "test", "reading": "scan", "reconciled": False, "pays_exact": False,
                    "items": [{"kind": "W_copay_rate", "label": "wrongful", "verdict": "unclear"}]}]
    s = review_f4.summarise(rows)
    assert s == review_f4.summarise(ROWS)
