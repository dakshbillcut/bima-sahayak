"""The model-backed endpoints, and the fallbacks when no model is present.

The behaviour being protected is the *refusal*. These endpoints are the only
places in the demo where a number does not come from deterministic code, so the
rules are:

- with no model on the machine, the response says so and carries no value;
- a number that reaches the user carries what it means and what it does not;
- precedent award ids are real ids from the corpus, never generated.

The tests skip rather than fail when the artefacts are absent, because the
artefacts are not in git: a fresh clone must still get a green suite.
"""
from __future__ import annotations

import base64
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.models import (  # noqa: E402
    ENTAILMENT_LABELS,
    LocalProvider,
    Prediction,
    StubProvider,
)
from bima.api.router import dispatch  # noqa: E402
from bima.api.settings import SETTINGS  # noqa: E402

HAVE_MODELS = (SETTINGS.models_dir / "MANIFEST.json").exists()
needs_models = pytest.mark.skipif(
    not HAVE_MODELS, reason="trained models are not on this machine")

PREMISE = (
    "The complainant submitted that the claim was repudiated. The respondent "
    "insurer contended that the insured had not disclosed a pre-existing "
    "condition at the time of taking the policy, and that the claim fell "
    "within the 36-month waiting period for pre-existing diseases. " * 3)


# ---------------------------------------------------------------- the stub

def test_the_stub_refuses_rather_than_guessing():
    """A demo that shows a made-up probability is worse than one that says the
    model is not loaded."""
    stub = StubProvider("no models here")
    for prediction in (stub.entailment("a", "b"), stub.outcome({"facts": "x"}),
                       stub.precedents("q")):
        assert prediction.available is False
        assert prediction.value is None
        assert prediction.confidence is None
        assert prediction.reason


def test_the_stub_says_which_models_are_missing():
    st = StubProvider("because reasons").status()
    assert set(st["missing"]) == {"entailment", "outcome", "bm25"}
    assert st["reason"]


def test_a_refusal_survives_serialisation():
    d = Prediction(False, reason="not loaded").as_dict()
    assert d["available"] is False and d["value"] is None and d["reason"]


# ------------------------------------------------------------ hash checking

def test_a_missing_manifest_is_reported_not_raised(tmp_path):
    p = LocalProvider(tmp_path)
    ok, why = p.verify("entailment")
    assert not ok
    assert "MANIFEST" in why


def test_a_tampered_file_fails_its_hash(tmp_path):
    """A truncated download must not look like a model that merely disagrees
    with the paper."""
    import hashlib
    import json

    blob = tmp_path / "entailment"
    blob.mkdir()
    f = blob / "model.safetensors"
    f.write_bytes(b"the real weights")
    good = hashlib.sha256(f.read_bytes()).hexdigest()
    (tmp_path / "MANIFEST.json").write_text(json.dumps({"artefacts": [
        {"name": "entailment", "path": "entailment/model.safetensors",
         "sha256": good, "bytes": f.stat().st_size}]}), encoding="utf-8")

    p = LocalProvider(tmp_path)
    assert p.verify("entailment")[0] is True

    f.write_bytes(b"corrupted weights!")
    p2 = LocalProvider(tmp_path)
    ok, why = p2.verify("entailment")
    assert not ok
    assert "bytes" in why or "hash" in why


def test_label_order_comes_from_the_training_code_not_the_config():
    """The saved config's id2label is the generic LABEL_0/1/2 transformers
    writes for num_labels=3. Reading the order off it would silently swap
    ENTAILED and CONTRADICTED, and every entailment answer would be wrong while
    looking entirely normal."""
    from bima.models.train_entailment import LABELS
    assert ENTAILMENT_LABELS == LABELS


# ------------------------------------------------------- the real artefacts

@needs_models
def test_all_three_artefacts_verify():
    from bima.api.models import PROVIDER
    st = PROVIDER.status()
    assert st["missing"] == [], st["reason"]
    assert set(st["loaded"]) == {"entailment", "outcome", "bm25"}


@needs_models
def test_entailment_returns_a_label_and_a_distribution():
    status, body = dispatch("POST", "/api/entailment", {
        "premise": PREMISE,
        "hypothesis": "The insurer denied the claim on the ground of non-disclosure."})
    assert status == 200
    assert body["available"] is True
    assert body["value"] in ENTAILMENT_LABELS
    probs = body["probabilities"]
    assert set(probs) == set(ENTAILMENT_LABELS)
    assert sum(probs.values()) == pytest.approx(1.0, abs=1e-5)
    assert 0 <= body["confidence"] <= 1


@needs_models
def test_entailment_on_a_ground_the_text_never_mentions():
    """NOT_MENTIONED is the distinction the whole task exists for, and the one
    insurers exploit when they deny on unstated grounds."""
    status, body = dispatch("POST", "/api/entailment", {
        "premise": PREMISE,
        "hypothesis": "The insurer denied the claim because the hospital was "
                      "outside the network."})
    assert status == 200 and body["available"]
    assert body["value"] in ENTAILMENT_LABELS


@needs_models
def test_precedents_are_real_award_ids_with_citations():
    status, body = dispatch("POST", "/api/precedents", {
        "query": "room rent proportionate deduction dispute", "k": 3})
    assert status == 200 and body["available"] is True
    hits = body["value"]
    assert 1 <= len(hits) <= 3
    for h in hits:
        assert h.get("award_id"), "a precedent with no award id is unusable"
        assert h["score"] > 0
    assert len({h["award_id"] for h in hits}) == len(hits), "duplicate hits"


@needs_models
def test_precedents_come_from_the_corpus_not_from_a_model():
    """Rule 5: never fabricate an award id. Cross-check against the index."""
    import pickle
    with open(SETTINGS.models_dir / "bm25" / "index.pkl", "rb") as fh:
        index = pickle.load(fh)                                   # noqa: S301
    known = {a["award_id"] for a in index["awards"]}
    _, body = dispatch("POST", "/api/precedents", {"query": "non-disclosure", "k": 5})
    for h in body["value"]:
        assert h["award_id"] in known


@needs_models
def test_outcome_returns_a_calibrated_probability_and_says_what_it_is_not():
    status, body = dispatch("POST", "/api/outcome", {
        "facts": "The insurer repudiated the mediclaim alleging suppression of "
                 "a pre-existing condition of diabetes at proposal.",
        "insurer": "National Insurance", "centre": "Delhi", "year": 2015})
    assert status == 200 and body["available"] is True
    assert 0 <= body["p_allowed"] <= 1
    assert body["calibrated"] is True
    assert body["grounds"], "the grounds it keyed on should be visible"
    assert "not a prediction about this policy" in body["note"].lower()


# ------------------------------------------------------------- validation

@pytest.mark.parametrize("path,payload,field", [
    ("/api/entailment", {"premise": "x"}, "hypothesis"),
    ("/api/entailment", {"hypothesis": "x"}, "premise"),
    ("/api/outcome", {}, "facts"),
    ("/api/precedents", {"query": ""}, "query"),
    ("/api/precedents", {"query": "x", "k": 0}, "k"),
    ("/api/precedents", {"query": "x", "k": 99}, "k"),
    ("/api/voice", {}, "audio"),
])
def test_bad_input_is_a_400_naming_the_field(path, payload, field):
    status, body = dispatch("POST", path, payload)
    assert status == 400, body
    assert field in body["error"]


# ----------------------------------------------------------------- voice

def test_voice_offline_explains_itself_and_does_not_fail():
    """The voice button falls back to a text box; it must never error."""
    status, body = dispatch("POST", "/api/voice", {
        "audio_base64": base64.b64encode(b"not really audio").decode()})
    assert status == 200
    if not SETTINGS.voice_available:
        assert body["available"] is False
        assert body["text"] == ""
        assert "type your question" in body["reason"].lower()


def test_voice_rejects_bad_base64_as_bad_request():
    status, body = dispatch("POST", "/api/voice", {"audio_base64": "!!!not base64!!!"})
    assert status == 400
    assert "base64" in body["error"]


def test_languages_lists_hindi_and_english():
    status, body = dispatch("GET", "/api/languages")
    assert status == 200
    assert "hi-IN" in body["languages"] and "en-IN" in body["languages"]
    assert body["available"] is SETTINGS.voice_available


def test_an_oversized_clip_is_refused_with_a_size():
    from bima.api.voice import MAX_AUDIO_BYTES, transcribe
    if not SETTINGS.voice_available:
        pytest.skip("no Sarvam key; the offline reason is tested above")
    t = transcribe(b"\0" * (MAX_AUDIO_BYTES + 1))
    assert t.available is False
    assert "MB" in t.reason


def test_the_sarvam_key_is_never_echoed_in_a_reason():
    """An error payload can contain the key; a reason shown on screen must not."""
    from bima.api.voice import transcribe
    t = transcribe(b"")
    assert SETTINGS.sarvam_key == "" or SETTINGS.sarvam_key not in t.reason
