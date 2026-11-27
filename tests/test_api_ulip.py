"""A7 endpoints: what they refuse, and that a parsed table must be confirmed."""
from __future__ import annotations

import base64

import pytest

from bima.api.router import dispatch


@pytest.fixture(scope="module")
def example():
    status, body = dispatch("POST", "/api/ulip/example", {})
    assert status == 200
    return body


def test_example_is_labelled_synthetic(example):
    assert "Not real policies" in example["synthetic_note"]
    assert example["endowment"]["source"]["kind"] == "synthetic"
    assert example["disclaimer"].endswith("It is not financial advice.")


def test_parse_returns_an_unconfirmed_draft(example):
    status, body = dispatch("POST", "/api/ulip/parse", {"text": example["ulip_text"]})
    assert status == 200 and body["layout"] == 1
    assert body["confirmed"] is False and body["stored"] is False
    assert body["illustration"]["source"]["kind"] == "parsed"


def test_a_parsed_illustration_is_not_analysed_until_confirmed(example):
    _, parsed = dispatch("POST", "/api/ulip/parse", {"text": example["ulip_text"]})
    status, body = dispatch("POST", "/api/ulip/analyse", {"illustration": parsed["illustration"]})
    assert status == 400 and "confirmed" in body["error"]
    status, body = dispatch("POST", "/api/ulip/analyse",
                            {"illustration": parsed["illustration"], "confirmed": True})
    assert status == 200 and body["disclaimer"]


def test_a_typed_in_illustration_needs_no_confirmation(example):
    status, body = dispatch("POST", "/api/ulip/analyse", {"illustration": example["endowment"]})
    assert status == 200 and body["scenarios"][0]["label"] == "guaranteed"


@pytest.mark.parametrize("payload,field", [
    ({}, "text"),
    ({"text": "   "}, "text"),
    ({"pdf_base64": "%%%"}, "pdf_base64"),
])
def test_parse_bad_requests(payload, field):
    status, body = dispatch("POST", "/api/ulip/parse", payload)
    assert status == 400 and body["error"].startswith(field)


def test_parse_non_pdf_bytes():
    pytest.importorskip("pymupdf")
    raw = base64.b64encode(b"not a pdf").decode()
    status, body = dispatch("POST", "/api/ulip/parse", {"pdf_base64": raw})
    assert status == 400 and "pdf_base64" in body["error"]


def test_analyse_bad_requests(example):
    status, body = dispatch("POST", "/api/ulip/analyse", {})
    assert status == 400 and body["error"].startswith("illustration")
    bad = {**example["endowment"], "policy_term": 0}
    status, body = dispatch("POST", "/api/ulip/analyse", {"illustration": bad})
    assert status == 400 and "policy_term" in body["error"]
    status, body = dispatch("POST", "/api/ulip/analyse", {
        "illustration": example["endowment"], "assumptions": {"expense_ratio_pct": -1}})
    assert status == 400 and body["error"].startswith("assumptions")


def test_products_search_and_limit():
    status, body = dispatch("POST", "/api/ulip/products", {"query": "", "limit": 3})
    assert status == 200 and len(body["products"]) <= 3
    status, body = dispatch("POST", "/api/ulip/products", {"limit": 0})
    assert status == 400


def test_money_stays_numeric(example):
    _, body = dispatch("POST", "/api/ulip/analyse", {"illustration": example["endowment"]})
    s = body["scenarios"][0]
    assert isinstance(s["maturity_value"], float) and isinstance(s["irr_pct"], float)
    assert isinstance(body["premiums_total"], float)
