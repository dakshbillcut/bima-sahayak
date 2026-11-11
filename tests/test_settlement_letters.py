"""B7: synthetic settlement letters with known wrongful deductions."""
from __future__ import annotations

import random
from decimal import Decimal

from bima.synth.cases import generate_cases
from bima.synth.settlement import INJECTIONS, letter_for


def test_a_clean_letter_pays_what_the_engine_pays():
    for c in generate_cases(30, seed=4):
        if "repudiated" in c.stages:
            continue
        lt = letter_for(c.spec, c.claim, random.Random(0), inject=[])
        assert lt["paid"] == c.payable
        assert lt["owed"] == Decimal(0)
        assert lt["injected"] == []
        assert sum(Decimal(x["amount"]) for x in lt["deductions"]) == c.claim.gross_amount - lt["paid"]


def test_each_injection_underpays_by_exactly_what_it_records():
    seen = set()
    for c in generate_cases(200, seed=8):
        if "repudiated" in c.stages:
            continue
        for kind in INJECTIONS:
            lt = letter_for(c.spec, c.claim, random.Random(1), inject=[kind])
            if not lt["injected"]:
                continue                              # not applicable to this claim
            seen.add(kind)
            total = sum(Decimal(x["amount"]) for x in lt["injected"])
            assert total > 0
            assert lt["owed"] == c.payable - lt["paid"] == total
    assert seen == set(INJECTIONS)


def test_an_arithmetic_error_leaves_lines_that_do_not_add_up():
    for c in generate_cases(60, seed=9):
        if "repudiated" in c.stages:
            continue
        lt = letter_for(c.spec, c.claim, random.Random(2), inject=["arithmetic"])
        if lt["injected"]:
            listed = sum(Decimal(x["amount"]) for x in lt["deductions"])
            assert c.claim.gross_amount - listed != lt["paid"]
            return
    raise AssertionError("no arithmetic case produced")
