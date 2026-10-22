"""The spend ledger refuses before it overspends, and never loses a record."""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from bima.llm.budget import (
    CAPS,
    TOTAL_CAP,
    ApprovalRequired,
    BudgetExceeded,
    Ledger,
    LedgerCorrupt,
    UnknownTask,
    estimate_usd,
)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "results" / "spend.jsonl"


def test_caps_match_the_build_plan():
    assert {"R5": Decimal("14"), "V2V3": Decimal("5"),
            "demo": Decimal("3"), "reserve": Decimal("3"),
            "claude_direct": Decimal("140"), "claude_direct_A": Decimal("45")} == CAPS
    assert TOTAL_CAP == sum(CAPS.values()) == Decimal("210")
    # the OpenRouter top-up's own caps are unchanged
    assert sum(v for k, v in CAPS.items() if not k.startswith("claude_direct")) == Decimal("25")


def test_settled_spend_is_recorded_and_summed(path):
    led = Ledger(path)
    for cost in ("0.10", "0.25"):
        rid = led.reserve("V2V3", Decimal("0.30"), model="m")
        led.settle(rid, Decimal(cost), prompt_tokens=10, completion_tokens=5)
    s = led.summary().tasks["V2V3"]
    assert s.settled == Decimal("0.35")
    assert s.reserved == 0
    assert s.calls == 2
    assert s.remaining == Decimal("4.65")


def test_refuses_a_call_whose_estimate_would_cross_the_cap(path):
    led = Ledger(path)
    rid = led.reserve("demo", Decimal("2.90"), model="m")
    led.settle(rid, Decimal("2.90"))
    with pytest.raises(BudgetExceeded, match="demo"):
        led.reserve("demo", Decimal("0.11"), model="m")
    # Exactly reaching the cap is allowed; crossing it is not.
    led.settle(led.reserve("demo", Decimal("0.10"), model="m"), Decimal("0.10"))
    assert led.summary().tasks["demo"].remaining == 0


def test_open_reservations_count_against_the_cap(path):
    led = Ledger(path)
    led.reserve("demo", Decimal("2.00"), model="m")          # still in flight
    with pytest.raises(BudgetExceeded):
        led.reserve("demo", Decimal("1.50"), model="m")


def test_a_refused_call_writes_nothing(path):
    led = Ledger(path)
    led.settle(led.reserve("demo", Decimal("3"), model="m"), Decimal("3"))
    before = path.read_text(encoding="utf-8")
    with pytest.raises(BudgetExceeded):
        led.reserve("demo", Decimal("0.01"), model="m")
    assert path.read_text(encoding="utf-8") == before


def test_total_cap_binds_even_when_the_task_cap_does_not(path):
    led = Ledger(path, caps={"a": Decimal("10"), "b": Decimal("10")},
                 total_cap=Decimal("15"))
    led.settle(led.reserve("a", Decimal("9"), model="m"), Decimal("9"))
    with pytest.raises(BudgetExceeded, match="total"):
        led.reserve("b", Decimal("7"), model="m")


def test_unknown_task_is_refused(path):
    with pytest.raises(UnknownTask):
        Ledger(path).reserve("V2", Decimal("0.01"), model="m")


def test_reserve_needs_the_owners_approval(path):
    led = Ledger(path)
    with pytest.raises(ApprovalRequired):
        led.reserve("reserve", Decimal("0.01"), model="m")
    with pytest.raises(ApprovalRequired):
        led.reserve("reserve", Decimal("0.01"), model="m", approval="  ")
    rid = led.reserve("reserve", Decimal("0.01"), model="m",
                      approval="owner, 14 Oct, REPORT_FOR_REVIEW.md Q3")
    led.settle(rid, Decimal("0.01"))


def test_an_overrun_is_recorded_as_spent_not_clipped(path):
    led = Ledger(path)
    led.settle(led.reserve("demo", Decimal("0.01"), model="m"), Decimal("0.05"))
    assert led.summary().tasks["demo"].settled == Decimal("0.05")


def test_exception_inside_charge_bills_the_full_estimate(path):
    led = Ledger(path)
    with pytest.raises(TimeoutError), led.charge("V2V3", Decimal("0.20"), model="m"):
        raise TimeoutError("response lost after sending")
    s = led.summary().tasks["V2V3"]
    assert s.settled == Decimal("0.20")
    assert s.reserved == 0


def test_forgetting_to_settle_bills_the_estimate(path):
    led = Ledger(path)
    with led.charge("V2V3", Decimal("0.20"), model="m"):
        pass
    assert led.summary().tasks["V2V3"].settled == Decimal("0.20")


def test_cancel_before_sending_costs_nothing(path):
    led = Ledger(path)
    with led.charge("V2V3", Decimal("0.20"), model="m") as c:
        c.cancel("cache hit after all")
    s = led.summary().tasks["V2V3"]
    assert s.settled == 0 and s.reserved == 0 and s.calls == 0


def test_settle_inside_charge_records_the_actual_cost(path):
    led = Ledger(path)
    with led.charge("V2V3", Decimal("0.20"), model="m") as c:
        c.settle(0.0123, prompt_tokens=100, completion_tokens=20)
    assert led.summary().tasks["V2V3"].settled == Decimal("0.0123")


def test_a_reservation_cannot_be_settled_twice(path):
    led = Ledger(path)
    rid = led.reserve("demo", Decimal("0.1"), model="m")
    led.settle(rid, Decimal("0.1"))
    with pytest.raises(Exception, match="already closed"):
        led.settle(rid, Decimal("0.1"))


def test_negative_or_nan_costs_are_refused(path):
    led = Ledger(path)
    rid = led.reserve("demo", Decimal("0.1"), model="m")
    for bad in (-0.01, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            led.settle(rid, bad)


def test_floats_do_not_drift(path):
    led = Ledger(path)
    for _ in range(10):
        led.settle(led.reserve("demo", 0.1, model="m"), 0.1)
    assert led.summary().tasks["demo"].settled == Decimal("1.0")


def test_a_second_ledger_on_the_same_file_sees_the_spend(path):
    """Two tracks, two processes, one file."""
    Ledger(path).settle(Ledger(path).reserve("demo", Decimal("2.5"), model="m"),
                        Decimal("2.5"))
    with pytest.raises(BudgetExceeded):
        Ledger(path).reserve("demo", Decimal("1"), model="m")


def test_concurrent_callers_never_exceed_the_cap(path):
    """Forty threads, each on its own Ledger, race for $3 of headroom."""
    granted: list[str] = []
    refused: list[str] = []

    def worker():
        led = Ledger(path)
        try:
            rid = led.reserve("demo", Decimal("0.25"), model="m")
        except BudgetExceeded:
            refused.append("x")
            return
        granted.append(rid)
        led.settle(rid, Decimal("0.25"))

    threads = [threading.Thread(target=worker) for _ in range(40)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(granted) == 12 and len(refused) == 28
    assert Ledger(path).summary().tasks["demo"].settled == Decimal("3.00")


def test_a_corrupt_line_is_an_error_not_a_skipped_record(path):
    led = Ledger(path)
    led.settle(led.reserve("demo", Decimal("1"), model="m"), Decimal("1"))
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"event": "settle", "task": "demo", "cost_u\n')
    with pytest.raises(LedgerCorrupt, match="line 3"):
        led.reserve("demo", Decimal("0.1"), model="m")


def test_stale_reservation_stays_counted(path):
    t0 = datetime(2026, 10, 14, tzinfo=UTC)
    clock = [t0]
    led = Ledger(path, clock=lambda: clock[0])
    led.reserve("demo", Decimal("2"), model="m")          # process died here
    clock[0] = t0 + timedelta(hours=5)
    s = led.summary().tasks["demo"]
    assert s.reserved == Decimal("2")
    with pytest.raises(BudgetExceeded):
        led.reserve("demo", Decimal("1.5"), model="m")


def test_every_line_is_json_with_task_model_and_time(path):
    led = Ledger(path)
    led.settle(led.reserve("R5", Decimal("0.1"), model="anthropic/x",
                           purpose="paraphrase 3", track="B"), Decimal("0.09"))
    lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    assert [e["event"] for e in lines] == ["reserve", "settle"]
    for e in lines:
        assert e["task"] == "R5" and e["model"] == "anthropic/x" and e["utc"]
    assert lines[0]["track"] == "B" and lines[0]["purpose"] == "paraphrase 3"


def test_env_var_overrides_the_ledger_path(path, monkeypatch):
    monkeypatch.setenv("BIMA_SPEND_LEDGER", str(path))
    assert Ledger().path == path


def test_estimate_errs_high():
    # 3,000 chars ≈ 1,000 tokens at $1/M in, 500 tokens at $5/M out.
    assert estimate_usd(3000, 500, input_per_million=1, output_per_million=5) \
        == Decimal("0.0035")


def test_zero_estimate_is_refused(path):
    with pytest.raises(ValueError):
        Ledger(path).reserve("demo", 0, model="m")
