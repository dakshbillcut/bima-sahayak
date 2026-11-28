"""Smoke test of the A5 demo step (DEMO_SCRIPT.md, "A5 · Appeal"), against
the real server in offline mode with no keys.

Every figure the script reads aloud for this step is asserted here: the claim
number, the Hindi line in the PDF, and the model estimates. The estimates
need the models in `models/`; where they are not on the machine the script's
words about them cannot be checked and those asserts are skipped, while the
rest still runs.
"""
from __future__ import annotations

import base64
import importlib.util

import pytest

from .test_demo_smoke import ROOT, _post, server  # noqa: F401 - the fixture

HINDI = "कृपया इस शिकायत का उत्तर 15 दिनों में दें।"


@pytest.fixture(scope="module")
def request_body():
    spec = importlib.util.spec_from_file_location(
        "make_fixtures", ROOT / "scripts" / "make_fixtures.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _, req = module.claim_requests()["claim_appeal"]
    return req


@pytest.fixture(scope="module")
def appeal(server, request_body):  # noqa: F811
    return _post(f"{server}/api/claim/appeal", request_body, timeout=120)


def test_the_script_figures_and_the_claim_number(appeal):
    sheet = appeal["fact_sheet"]
    assert (sheet["engine_payable"], sheet["insurer_paid"], sheet["disputed"]) == \
        (140000.0, 118260.0, 21740.0)  # 28 Nov (AREG): lab spared by the wording, p. 3
    assert sheet["claim_id"] == "CL/2026/118822"
    assert "claim CL/2026/118822" in appeal["letter"]["text"]


def test_the_hindi_line_prints_in_the_pdf(server, request_body, appeal):  # noqa: F811
    edited = appeal["letter"]["text"] + "\n" + HINDI + "\n"
    out = _post(f"{server}/api/appeal/export",
                {**request_body, "format": "pdf", "edited_text": edited}, timeout=120)
    assert out["pdf_font"]["embedded"] is True
    assert out["unsupported_characters"] == []
    pymupdf = pytest.importorskip("pymupdf")
    doc = pymupdf.open(stream=base64.b64decode(out["content_base64"]), filetype="pdf")
    assert HINDI in "".join(p.get_text() for p in doc)


def test_the_estimates_the_script_reads_aloud(appeal):
    est = appeal["model_estimates"]
    assert est["kind"] == "model estimates, not a decision"
    (row,) = est["past_awards"]["by_ground"]
    assert (row["for_policyholder"], row["decided"]) == (4, 6)
    assert [round(x, 1) for x in row["ci95"]] == [0.3, 0.9]
    win = est["win_chance"]
    if not win["available"]:
        pytest.skip(f"outcome model not on this machine: {win['reason']}")
    assert round(win["p_allowed"] * 100) == 32
    by_change = {s["change"].split(",")[0]: round(s["p_allowed"] * 100)
                 for s in win["sensitivity"]}
    assert by_change["the year given as the filing year"] == 26
    assert by_change["the same description written out eight times (only longer)"] == 48


def test_each_offered_decision_carries_the_entailment_reading(appeal):
    readings = appeal["model_estimates"].get("precedent_readings")
    if not readings or not readings["available"]:
        pytest.skip("precedent readings not available on this machine")
    for award in appeal["precedent_suggestions"]["awards"]:
        row = readings["by_award"][award["award_id"]]
        assert row["available"]
        reading = row["readings"][0]
        assert reading["ground"] == "room_rent_proportionate"
        # The script says: not about proportionate deduction, and trained on.
        assert reading["label"] == "NOT_MENTIONED"
        assert row["in_training_data"] is True
