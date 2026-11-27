"""A5: win chance, past awards and the entailment model beside the letter.

The rule these tests hold: the estimates are shown, labelled as model
estimates, with their measured performance and caveats, and they change
nothing in the fact sheet or the letter.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import bima.api.appeal as appeal_api
from bima.api.models import Prediction, StubProvider
from bima.api.router import dispatch
from bima.appeal import estimates

from .test_api_claim_appeal import _request
from .test_appeal_export import REQUEST

ROOT = Path(__file__).resolve().parents[1]


class FakeProvider(StubProvider):
    """Answers with an extreme probability, to show it reaches nothing."""

    def __init__(self, p: float) -> None:
        super().__init__("fake")
        self.p = p
        self.seen: list[dict] = []

    def outcome(self, features: dict) -> Prediction:
        self.seen.append(features)
        return Prediction(True, value="allowed" if self.p >= 0.5 else "dismissed",
                          confidence=self.p, model_id="fake",
                          extra={"grounds": ["room_rent_proportionate"]})

    def outcome_insurers(self) -> list[str]:
        return ["Star Health", "ManipalCigna / Apollo Munich"]


def _without_estimates(body: dict) -> dict:
    return {k: v for k, v in body.items() if k != "model_estimates"}


@pytest.mark.parametrize("request_body", [REQUEST, None], ids=["v2", "claim"])
def test_the_estimates_change_nothing_in_the_sheet_or_the_letter(monkeypatch, request_body):
    req = request_body or _request()
    path = "/api/appeal/letter" if request_body else "/api/claim/appeal"
    bodies = []
    for provider in (StubProvider("off"), FakeProvider(0.99), FakeProvider(0.01)):
        monkeypatch.setattr(appeal_api, "PROVIDER", provider)
        status, body = dispatch("POST", path, req)
        assert status == 200, body
        bodies.append(body)
    assert bodies[0]["model_estimates"]["win_chance"]["available"] is False
    assert bodies[1]["model_estimates"]["win_chance"]["p_allowed"] == 0.99
    first = _without_estimates(bodies[0])
    for other in bodies[1:]:
        assert _without_estimates(other) == first
    for body in bodies:
        assert "0.99" not in body["letter"]["text"] and "99%" not in body["letter"]["text"]


def test_the_estimates_are_labelled_and_carry_their_measurements(monkeypatch):
    monkeypatch.setattr(appeal_api, "PROVIDER", FakeProvider(0.3))
    _, body = dispatch("POST", "/api/claim/appeal", _request())
    est = body["model_estimates"]
    assert est["kind"] == "model estimates, not a decision"
    assert "not a decision" in est["notice"]
    win = est["win_chance"]
    assert win["measured"] and win["caveats"]
    assert any("2004 to 2014" in c for c in win["caveats"])
    assert "Not a forecast" in win["what"]


def test_the_model_reads_the_disputed_deductions_and_the_insurer_in_its_spelling(monkeypatch):
    fake = FakeProvider(0.3)
    monkeypatch.setattr(appeal_api, "PROVIDER", fake)
    _, body = dispatch("POST", "/api/claim/appeal", _request())
    est = body["model_estimates"]
    assert "Proportionate deduction" in est["facts_used"]
    assert est["grounds_read"] == ["room_rent_proportionate"]
    sent = fake.seen[0]                          # the estimate shown
    assert sent["insurer"] == "Star Health"
    assert sent["year"] is None                  # outside 2004-2014: unknown
    assert sent["sum_insured"] == body["fact_sheet"]["sum_insured"]
    # Then the same model with one input changed, shown as sensitivity.
    assert [s.get("year") for s in fake.seen[1:]] == [2026, None, None]
    assert len(est["win_chance"]["sensitivity"]) == 3


def test_the_facts_are_the_disputed_labels_only():
    """The sheet's own explanations are this product's words, not the
    dispute; the ground rules must not read grounds into them."""
    class Sheet:
        class D:
            def __init__(self, label):
                self.label, self.because = label, "exempt: consumables, pharmacy"
        deductions_disputed = (D("Proportionate deduction"), D("Co-payment 10%"))
    facts = estimates.facts_of(Sheet)
    assert facts == ("The insurer deducted: Proportionate deduction. "
                     "The insurer deducted: Co-payment 10%.")
    assert "consumables" not in facts


@pytest.mark.parametrize("name,known", [
    ("Star Health", "Star Health"),
    ("STAR-HEALTH", "Star Health"),
    ("Apollo Munich", "ManipalCigna / Apollo Munich"),
    ("Star Health and Allied Insurance", None),   # no fuzzy matching
    ("Demo General Insurance", None),
    ("", None),
])
def test_an_insurer_is_passed_only_in_the_models_own_spelling(name, known):
    assert estimates.insurer_known(name, ["Star Health", "ManipalCigna / Apollo Munich"]) == known


def test_past_awards_are_the_observed_shares_with_their_intervals():
    out = estimates.past_awards(["room_rent_proportionate"])
    if not out["available"]:
        pytest.skip(out["reason"])
    (row,) = out["by_ground"]
    assert (row["decided"], row["for_policyholder"]) == (6, 4)
    assert row["small_sample"] is True
    lo, hi = row["ci95"]
    assert lo <= row["share_for_policyholder"] <= hi


READINGS = {"labels": ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"],
            "grounds": ["room_rent_proportionate", "non_payable_items"],
            "awards": {"a1": {"split": "train", "probabilities": [[0.1, 0.8, 0.1], [0.1, 0.1, 0.8]]},
                       "a2": {"split": None, "probabilities": [[0.2, 0.1, 0.7], [0.6, 0.3, 0.1]]}},
            "skipped": {"a3": "too short"}}


def test_precedent_readings_say_what_the_model_read_and_mark_training_awards(monkeypatch):
    monkeypatch.setattr(estimates, "_readings", lambda: READINGS)
    out = estimates.precedent_readings(["room_rent_proportionate"], ["a1", "a2", "a3"])
    assert out["available"] is True
    a1, a2, a3 = (out["by_award"][k] for k in ("a1", "a2", "a3"))
    assert a1["readings"][0]["label"] == "CONTRADICTED"
    assert a1["in_training_data"] is True
    assert a2["readings"][0]["label"] == "NOT_MENTIONED"
    assert a2["in_training_data"] is False
    assert a3 == {"available": False, "reason": "too short"}
    assert out["measured"] and out["caveats"]


def test_no_reading_when_the_dispute_is_on_no_ground_the_model_knows(monkeypatch):
    monkeypatch.setattr(estimates, "_readings", lambda: READINGS)
    out = estimates.precedent_readings([], ["a1"])
    assert out["available"] is False
    assert "co-payment" in out["reason"]


def test_the_export_does_not_carry_the_estimates():
    status, body = dispatch("POST", "/api/appeal/export", {**REQUEST, "format": "docx"})
    assert status == 200, body
    assert "model_estimates" not in body


def test_the_quoted_measurements_match_the_build_records():
    records = ROOT / "models" / "build_records"
    if not (records / "outcome.json").exists():
        pytest.skip("models/build_records not on this machine")
    out = json.loads((records / "outcome.json").read_text(encoding="utf-8"))
    cv = out["cv_5fold_grouped"]
    assert cv["n"] == 2170
    assert round(cv["calibrated"]["accuracy"], 2) == 0.80
    assert round(cv["raw"]["accuracy"], 2) == 0.82
    assert round(cv["calibrated"]["ece_equal_width_10"], 3) == 0.092
    assert round(cv["calibrated"]["brier"], 3) == 0.152
    ent = json.loads((records / "entailment.json").read_text(encoding="utf-8"))
    assert round(ent["test_clean"]["macro_f1"], 2) == 0.68
    assert round(ent["test_full"]["macro_f1"], 2) == 0.82
    assert [round(ent["per_class_f1"][k], 2) for k in
            ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")] == [0.72, 0.81, 0.93]


def test_the_precomputed_readings_file_is_complete_and_agreed_with_the_endpoint():
    path = ROOT / "data" / "precedents" / "entailment.json"
    if not path.exists():
        pytest.skip("not built")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["endpoint_agreement"].split("/")[0] == data["endpoint_agreement"].split("/")[1]
    assert data["counts"]["read"] + data["counts"]["skipped"] == data["counts"]["offered_awards"]
    assert len(data["grounds"]) == 13
    for row in data["awards"].values():
        assert len(row["probabilities"]) == 13
        assert all(abs(sum(p) - 1) < 1e-3 for p in row["probabilities"])
    assert "_provenance" in data
