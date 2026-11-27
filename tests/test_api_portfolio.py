"""A6: the three /api/portfolio routes through the router."""
from __future__ import annotations

import base64
import json
from pathlib import Path

from bima.api.router import dispatch

ROOT = Path(__file__).resolve().parents[1]
DEMO = json.loads((ROOT / "prototype" / "portfolio_demo.json").read_text(encoding="utf-8"))


def test_example_returns_a_request_that_checks():
    status, ex = dispatch("POST", "/api/portfolio/example", {})
    assert status == 200 and "synthetic" in ex["synthetic_note"].lower()
    status, body = dispatch("POST", "/api/portfolio/check", ex["request"])
    assert status == 200, body
    assert body["stored"] is False and "not a recommendation" in body["notice"]
    assert [r["policy"] for r in body["policies"]] == ["H1", "H2", "L1", "L2"]


def test_read_health_and_life_and_auto():
    status, h = dispatch("POST", "/api/portfolio/read",
                         {"text": DEMO["documents"]["health_schedule"]})
    assert status == 200 and h["kind"] == "health" and h["stored"] is False
    assert h["library_matches"][0]["doc_id"] == "9b577e1226bbfde5"
    status, life = dispatch("POST", "/api/portfolio/read",
                            {"text": DEMO["documents"]["life_schedule"], "kind": "life"})
    assert status == 200 and life["plan_type"]["value"] == "term"
    assert {f["field"] for f in life["fields"]} >= {"sum_assured", "premium", "next_due"}


def test_read_refuses_what_it_cannot_tell():
    status, body = dispatch("POST", "/api/portfolio/read", {"text": "Hello"})
    assert status == 400 and "kind" in body["error"]
    status, body = dispatch("POST", "/api/portfolio/read", {})
    assert status == 400
    status, body = dispatch("POST", "/api/portfolio/read",
                            {"pdf_base64": base64.b64encode(b"not a pdf").decode()})
    assert status == 400


def test_check_errors_name_the_field():
    status, body = dispatch("POST", "/api/portfolio/check", {})
    assert status == 400 and "household" in body["error"]
    status, body = dispatch("POST", "/api/portfolio/check",
                            {"household": {"members": [{"age": 200}]}})
    assert status == 400 and "age" in body["error"]
    status, body = dispatch("POST", "/api/portfolio/check", {
        "household": {"members": [{"age": 30}]},
        "health": [{"id": "A", "policy": {"doc_id": "no-such-policy"}}]})
    assert status == 400 and "health A" in body["error"]


def test_typed_wins_over_the_schedule():
    req = json.loads(json.dumps(DEMO["request"]))
    req["health"][0]["premium"] = 25000
    req["health"][0]["personal"] = {"sum_insured": 700000}
    status, body = dispatch("POST", "/api/portfolio/check", req)
    assert status == 200
    h1 = next(p for p in body["premiums"]["policies"] if p["policy"] == "H1")
    assert h1["premium"] == 25000 and h1["source_label"] == "you told us"
    row = next(r for r in body["policies"] if r["policy"] == "H1")
    assert row["sum_insured"] == 700000 and row["sum_insured_source"] == "you told us"
