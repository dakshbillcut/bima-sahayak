"""The top-up products among the 130 parsed specs, typed from their own text.

``data/reference/cover_types.csv`` lists each with the page and a verbatim
quote. A parsed product spec carries no deductible (it is a schedule value),
so typing changes nothing until a user's schedule supplies one; then the
personal estimate must apply the deductible before the sum insured.
"""
from __future__ import annotations

import csv
import json
import re
from decimal import Decimal
from pathlib import Path

import pytest

from bima.engine.claims import adjudicate
from bima.personal.policy import PersonalPolicy, effective_spec, from_user
from bima.reference.cover_types import TABLE, cover_type_for
from bima.schemas.claim import ChargeHead
from bima.schemas.policy_spec import PolicySpec

from .test_claims_engine import line, make_claim

ROOT = Path(__file__).resolve().parents[1]
LINES = json.loads((ROOT / "results" / "spec_product_lines.json").read_text(encoding="utf-8"))["rows"]
BY_ID = {r["doc_id"]: r for r in LINES}
AB_TOP_UP = "d16a38a64b32a962"   # Aditya Birla Super Health Plus Top Up, wording
CLAUSES = ROOT / "data" / "processed" / "clauses" / "health_clauses.jsonl"


def rows():
    with TABLE.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_every_row_is_a_parsed_spec_with_a_valid_type():
    for r in rows():
        assert r["doc_id"] in BY_ID, r
        assert r["cover_type"] in ("top_up", "super_top_up"), r
        assert r["quote"] and int(r["page"]) >= 1


def test_quotes_are_verbatim_in_the_parsed_text():
    if not CLAUSES.exists():
        pytest.skip("clause text not present in this checkout")
    want = {r["doc_id"]: r for r in rows()}
    seen = set()
    with CLAUSES.open(encoding="utf-8") as f:
        for raw in f:
            c = json.loads(raw)
            k = c["doc_sha256"][:16]
            if (k in want and c["page"] == int(want[k]["page"])
                    and want[k]["quote"] in re.sub(r"\s+", " ", c["text"])):
                seen.add(k)
    assert seen == set(want)


def test_lookup_returns_a_sourced_type_and_none_for_others():
    got = cover_type_for(AB_TOP_UP)
    assert got.value == "super_top_up" and got.evidence[0].page == 17
    assert cover_type_for("synth-b3") is None


def _ab_spec() -> PolicySpec:
    path = ROOT / "data" / "policy_specs" / "wordings" / BY_ID[AB_TOP_UP]["spec"]
    return PolicySpec.model_validate_json(path.read_text(encoding="utf-8"))


def test_the_stored_spec_is_untouched():
    assert _ab_spec().cover_type.is_missing


def test_a_schedule_deductible_on_a_top_up_is_taken_before_the_sum_insured():
    pp = PersonalPolicy(spec=_ab_spec(), sum_insured=from_user(Decimal("1000000")),
                        deductible=from_user(Decimal("500000")))
    spec = effective_spec(pp)
    assert spec.cover_type.value == "super_top_up"
    r = adjudicate(spec, make_claim([line("Surgery", ChargeHead.PROCEDURE, "1200000")],
                                    diagnosis="Fracture of femur", is_accident=True))
    assert r.payable_amount == Decimal("700000.00")


def test_without_a_deductible_the_type_is_not_written():
    pp = PersonalPolicy(spec=_ab_spec(), sum_insured=from_user(Decimal("1000000")))
    assert effective_spec(pp).cover_type.is_missing
