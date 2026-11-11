"""The A2 evaluation can fail.

30 of 30 on a first run proves little when one person wrote the schedule
templates, the reader and the calculator. These tests break the product in
four ways and require the evaluation to notice each, and they require the 30
users to reach every deduction the engine has. The first design did not: no
room option triggered a proportionate deduction, so a bill line under the
wrong head changed nothing (see ``scripts/eval_a2_personal.py``).
"""
from __future__ import annotations

import importlib.util
import random
from decimal import Decimal
from pathlib import Path

import pytest

from bima.bills import lines as bill_lines
from bima.personal import estimate as pe
from bima.personal import policy as pol
from bima.personal import schedule as sch

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "eval_a2_personal", ROOT / "scripts" / "eval_a2_personal.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)


def rows() -> list[dict]:
    rng = random.Random(ev.SEED)
    return [ev.run_user(u, sj) for u, sj in ev.make_users(rng)]


def mismatches() -> int:
    return sum(not r["exact"] for r in rows())


def test_all_thirty_users_match_the_independent_calculator():
    result = rows()
    assert len(result) == 30
    bad = [(r["id"], [(x["rate"], x["expected"], x["got"]) for x in r["rooms"]
                      if not x["ok"]]) for r in result if not r["exact"]]
    assert not bad, bad
    assert all(f["ok"] for r in result for f in r["schedule_fields"])
    assert all(r["reconciliation"] == "ok" for r in result)


def test_the_thirty_users_reach_every_deduction():
    seen: set[str] = set()
    for r in rows():
        for room in r["rooms"]:
            for step in room["engine_steps"]:
                seen.add(step.split(" -")[0].split(" (")[0] if " -" in step
                         else "repudiated")
    assert {"Room rent excess", "Proportionate deduction", "Sum insured cap",
            "Deductible", "Co-pay", "Non-payable items", "repudiated"} <= seen


def test_the_calculator_shares_no_code_with_the_engine():
    source = (ROOT / "scripts" / "eval_a2_personal.py").read_text(encoding="utf-8")
    assert "bima.engine" not in source.replace("``bima.engine``", "")
    assert "from bima.personal" not in source


def test_it_notices_a_schedule_bonus_being_ignored(monkeypatch):
    real = pol.effective_spec
    monkeypatch.setattr(pe, "effective_spec", lambda pp: real(
        pp.model_copy(update={"cumulative_bonus": pol.Provided()})))
    assert mismatches() > 0


def test_it_notices_dates_read_month_first(monkeypatch):
    real = sch.parse_date

    def american(raw):
        d = real(raw)
        return d.replace(day=d.month, month=d.day) if d and d.day <= 12 else d

    monkeypatch.setattr(sch, "parse_date", american)
    assert mismatches() > 0


def test_it_notices_claims_already_paid_being_forgotten(monkeypatch):
    real = pe._resolve

    def forgetful(pp, adm):
        r = real(pp, adm)
        return pe._Resolved(r.spec, r.inception, Decimal(0), r.is_pre_existing,
                            r.age, r.assumed)

    monkeypatch.setattr(pe, "_resolve", forgetful)
    assert mismatches() > 0


def test_it_notices_a_bill_line_under_the_wrong_head(monkeypatch):
    real = bill_lines.classify_head
    monkeypatch.setattr(
        bill_lines, "classify_head",
        lambda d: "pharmacy" if "surgeon" in d.lower() else real(d))
    assert mismatches() > 0


@pytest.mark.parametrize("amount,text", [
    (Decimal("750000"), "7,50,000"), (Decimal("1500000"), "15,00,000"),
    (Decimal("900"), "900"), (Decimal("12000"), "12,000")])
def test_indian_grouping(amount, text):
    assert ev.inr(amount) == text
