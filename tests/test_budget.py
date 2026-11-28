"""The spend ledger refuses before it overspends, and never loses a record."""
from __future__ import annotations

import json
import threading
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from bima.llm.budget import (
    CAPS,
    LEAD_CAPS,
    LEGACY_CAPS,
    NEEDS_APPROVAL,
    TOTAL_CAP,
    ApprovalRequired,
    BudgetError,
    BudgetExceeded,
    Ledger,
    LedgerCorrupt,
    UnknownTask,
    estimate_usd,
)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "results" / "spend.jsonl"


#: Behaviour tests run against a fixed cap table of their own (the October
#: one), so that a change to the plan's caps changes only the caps tests below.
TEST_CAPS = {"R5": Decimal("14"), "V2V3": Decimal("5"),
             "demo": Decimal("3"), "reserve": Decimal("3")}
TEST_TOTAL = Decimal("25")


def test_caps_match_the_november_plan():
    """Part 1, section 1.4 of the November plan: $200 of new Anthropic budget."""
    new = {k: v for k, v in CAPS.items() if k not in LEGACY_CAPS and k not in LEAD_CAPS}
    # 16 Nov moves out of B6_termrisk: 0.60 to B3_ladder, B7_readers 6, B8_counterfactual 4.
    assert new == {"B3_ladder": Decimal("70.60"), "B6_termrisk": Decimal("4.40"),
                   "B7_readers": Decimal("6"), "B8_counterfactual": Decimal("4"),
                   "B4B5_docs": Decimal("10"), "B5_r6_annotator": Decimal("5"),
                   "A1_advisor": Decimal("40"), "A4A5_claims": Decimal("25"),
                   "demo_nov": Decimal("5"), "reserve_nov": Decimal("30")}
    assert sum(new.values()) == Decimal("200")
    # The owner's lead prompt (L10, L11) added $60 on top of the $200.
    assert {"B2_frontier_arms": Decimal("40"), "A1_voice_adapt": Decimal("20"),
            "R_review": Decimal("25")} == LEAD_CAPS
    assert TOTAL_CAP == sum(CAPS.values()) == sum(LEGACY_CAPS.values()) + Decimal("285")
    assert {"reserve", "reserve_nov"} <= NEEDS_APPROVAL


def test_legacy_tasks_are_closed_at_what_they_committed():
    """October tasks keep their history but take no new spend."""
    assert set(LEGACY_CAPS) == {"R5", "V2V3", "demo", "reserve",
                                "claude_direct", "claude_direct_A", "oct22_trackA_untracked"}
    assert LEGACY_CAPS["V2V3"] == LEGACY_CAPS["demo"] == LEGACY_CAPS["claude_direct_A"] == 0
    for task, cap in LEGACY_CAPS.items():
        assert CAPS[task] == cap


def test_a_closed_task_refuses_any_new_call(path):
    led = Ledger(path)
    with pytest.raises(BudgetExceeded, match="V2V3"):
        led.reserve("V2V3", Decimal("0.01"), model="m")


def test_prices_are_recorded_in_the_ledger_and_the_latest_wins(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    led.record_price("claude-x", input_per_million="1", output_per_million="5",
                     source="https://example.test/pricing", retrieved="2026-10-06")
    led.record_price("claude-x", input_per_million="0.8", output_per_million="4",
                     source="https://example.test/pricing", retrieved="2026-11-11",
                     note="price cut")
    p = led.prices()["claude-x"]
    assert (p["input_per_million"], p["output_per_million"]) == ("0.8", "4")
    assert p["retrieved"] == "2026-11-11" and p["source"]
    # price lines never count as spend
    assert led.summary().settled == 0


def test_a_price_needs_a_source_and_a_date(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with pytest.raises(ValueError):
        led.record_price("m", input_per_million="1", output_per_million="5",
                         source="", retrieved="2026-11-11")
    with pytest.raises(ValueError):
        led.record_price("m", input_per_million="1", output_per_million="5",
                         source="s", retrieved="11 Nov")


def test_settled_spend_is_recorded_and_summed(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    for cost in ("0.10", "0.25"):
        rid = led.reserve("V2V3", Decimal("0.30"), model="m")
        led.settle(rid, Decimal(cost), prompt_tokens=10, completion_tokens=5)
    s = led.summary().tasks["V2V3"]
    assert s.settled == Decimal("0.35")
    assert s.reserved == 0
    assert s.calls == 2
    assert s.remaining == Decimal("4.65")


def test_refuses_a_call_whose_estimate_would_cross_the_cap(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    rid = led.reserve("demo", Decimal("2.90"), model="m")
    led.settle(rid, Decimal("2.90"))
    with pytest.raises(BudgetExceeded, match="demo"):
        led.reserve("demo", Decimal("0.11"), model="m")
    # Exactly reaching the cap is allowed; crossing it is not.
    led.settle(led.reserve("demo", Decimal("0.10"), model="m"), Decimal("0.10"))
    assert led.summary().tasks["demo"].remaining == 0


def test_open_reservations_count_against_the_cap(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    led.reserve("demo", Decimal("2.00"), model="m")          # still in flight
    with pytest.raises(BudgetExceeded):
        led.reserve("demo", Decimal("1.50"), model="m")


def test_a_refused_call_writes_nothing(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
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
        Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).reserve("V2", Decimal("0.01"), model="m")


def test_reserve_needs_the_owners_approval(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with pytest.raises(ApprovalRequired):
        led.reserve("reserve", Decimal("0.01"), model="m")
    with pytest.raises(ApprovalRequired):
        led.reserve("reserve", Decimal("0.01"), model="m", approval="  ")
    rid = led.reserve("reserve", Decimal("0.01"), model="m",
                      approval="owner, 14 Oct, REPORT_FOR_REVIEW.md Q3")
    led.settle(rid, Decimal("0.01"))


def test_an_overrun_is_recorded_as_spent_not_clipped(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    led.settle(led.reserve("demo", Decimal("0.01"), model="m"), Decimal("0.05"))
    assert led.summary().tasks["demo"].settled == Decimal("0.05")


def test_exception_inside_charge_bills_the_full_estimate(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with pytest.raises(TimeoutError), led.charge("V2V3", Decimal("0.20"), model="m"):
        raise TimeoutError("response lost after sending")
    s = led.summary().tasks["V2V3"]
    assert s.settled == Decimal("0.20")
    assert s.reserved == 0


def test_forgetting_to_settle_bills_the_estimate(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with led.charge("V2V3", Decimal("0.20"), model="m"):
        pass
    assert led.summary().tasks["V2V3"].settled == Decimal("0.20")


def test_cancel_before_sending_costs_nothing(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with led.charge("V2V3", Decimal("0.20"), model="m") as c:
        c.cancel("cache hit after all")
    s = led.summary().tasks["V2V3"]
    assert s.settled == 0 and s.reserved == 0 and s.calls == 0


def test_settle_inside_charge_records_the_actual_cost(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    with led.charge("V2V3", Decimal("0.20"), model="m") as c:
        c.settle(0.0123, prompt_tokens=100, completion_tokens=20)
    assert led.summary().tasks["V2V3"].settled == Decimal("0.0123")


def test_a_reservation_cannot_be_settled_twice(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    rid = led.reserve("demo", Decimal("0.1"), model="m")
    led.settle(rid, Decimal("0.1"))
    with pytest.raises(Exception, match="already closed"):
        led.settle(rid, Decimal("0.1"))


def test_negative_or_nan_costs_are_refused(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    rid = led.reserve("demo", Decimal("0.1"), model="m")
    for bad in (-0.01, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            led.settle(rid, bad)


def test_floats_do_not_drift(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    for _ in range(10):
        led.settle(led.reserve("demo", 0.1, model="m"), 0.1)
    assert led.summary().tasks["demo"].settled == Decimal("1.0")


def test_a_second_ledger_on_the_same_file_sees_the_spend(path):
    """Two tracks, two processes, one file."""
    Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).settle(Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).reserve("demo", Decimal("2.5"), model="m"),
                        Decimal("2.5"))
    with pytest.raises(BudgetExceeded):
        Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).reserve("demo", Decimal("1"), model="m")


def test_concurrent_callers_never_exceed_the_cap(path):
    """Forty threads, each on its own Ledger, race for $3 of headroom."""
    granted: list[str] = []
    refused: list[str] = []

    def worker():
        led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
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
    assert Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).summary().tasks["demo"].settled == Decimal("3.00")


def test_a_corrupt_line_is_an_error_not_a_skipped_record(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    led.settle(led.reserve("demo", Decimal("1"), model="m"), Decimal("1"))
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"event": "settle", "task": "demo", "cost_u\n')
    with pytest.raises(LedgerCorrupt, match="line 3"):
        led.reserve("demo", Decimal("0.1"), model="m")


def test_stale_reservation_stays_counted(path):
    t0 = datetime(2026, 10, 14, tzinfo=UTC)
    clock = [t0]
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL, clock=lambda: clock[0])
    led.reserve("demo", Decimal("2"), model="m")          # process died here
    clock[0] = t0 + timedelta(hours=5)
    s = led.summary().tasks["demo"]
    assert s.reserved == Decimal("2")
    with pytest.raises(BudgetExceeded):
        led.reserve("demo", Decimal("1.5"), model="m")


def test_every_line_is_json_with_task_model_and_time(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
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
        Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL).reserve("demo", 0, model="m")


def test_outside_spend_is_recorded_only_on_a_closed_task_and_counts(path):
    led = Ledger(path)
    with pytest.raises(BudgetError):
        led.record_outside_ledger("B3_ladder", 1, model="m", note="x")
    led.record_outside_ledger("oct22_trackA_untracked", "30", model="ladder",
                              note="estimated from tokens")
    s = led.summary().tasks["oct22_trackA_untracked"]
    assert s.settled == Decimal("30") and s.remaining == 0
    with pytest.raises(BudgetExceeded):
        led.reserve("oct22_trackA_untracked", Decimal("0.01"), model="m")


def test_close_stale_settles_open_reservations_at_their_estimate(path):
    led = Ledger(path, caps=TEST_CAPS, total_cap=TEST_TOTAL)
    rid = led.reserve("demo", Decimal("0.25"), model="m")
    before = led.summary().tasks["demo"]
    assert before.reserved == Decimal("0.25")
    assert led.close_stale("demo", "test") == [rid]
    after = led.summary().tasks["demo"]
    assert after.reserved == 0 and after.settled == Decimal("0.25")
    assert after.committed == before.committed


def test_the_ledger_path_can_come_from_dotenv(monkeypatch, tmp_path):
    import bima.llm.budget as b
    monkeypatch.delenv("BIMA_SPEND_LEDGER", raising=False)
    monkeypatch.setattr(b, "_from_dotenv", lambda key: str(tmp_path / "shared.jsonl"))
    assert b.default_ledger_path() == tmp_path / "shared.jsonl"
    monkeypatch.setenv("BIMA_SPEND_LEDGER", str(tmp_path / "env.jsonl"))
    assert b.default_ledger_path() == tmp_path / "env.jsonl"


# ------------------------------------------- one shared ledger (lead/product)


def test_shared_ledger_needs_the_setting(monkeypatch, tmp_path):
    """A clone without BIMA_SPEND_LEDGER once wrote A1's voice spend to its
    own results/spend.jsonl. Paid voice code asks for the shared ledger by
    name and is refused when none is set, rather than writing beside itself."""
    import bima.llm.budget as b
    monkeypatch.delenv("BIMA_SPEND_LEDGER", raising=False)
    monkeypatch.setattr(b, "_from_dotenv", lambda key: None)
    with pytest.raises(b.SharedLedgerMissing):
        b.shared_ledger()
    monkeypatch.setenv("BIMA_SPEND_LEDGER", str(tmp_path / "shared.jsonl"))
    assert b.shared_ledger().path == tmp_path / "shared.jsonl"


def _clone_ledger(path):
    """Two settled calls and one open reservation, as a clone would hold."""
    led = Ledger(path)
    a = led.reserve("A1_advisor", Decimal("0.0004"), model="saaras:v4", purpose="clip 1")
    led.settle(a, Decimal("0.0004"))
    b = led.reserve("A1_advisor", Decimal("0.0006"), model="saaras:v4", purpose="clip 2")
    led.settle(b, Decimal("0.0005"))
    led.reserve("A1_advisor", Decimal("0.0010"), model="bulbul:v4-flash", purpose="tts")
    return led


def test_import_moves_a_stray_ledger_once_and_keeps_every_event(tmp_path):
    stray = _clone_ledger(tmp_path / "clone" / "spend.jsonl")
    shared = Ledger(tmp_path / "shared" / "spend.jsonl")
    shared.settle(shared.reserve("B2_frontier_arms", Decimal("1"), model="m",
                                 approval="L10"), Decimal("0.5"))

    report = shared.import_events(stray.path, note="clone ledger, 25 Nov")
    assert report == {"imported": 5, "already_present": 0,
                      "settled_usd": Decimal("0.0009"), "open_usd": Decimal("0.0010")}
    s = shared.summary().tasks["A1_advisor"]
    assert s.settled == Decimal("0.0009") and s.reserved == Decimal("0.0010")
    assert shared.summary().tasks["B2_frontier_arms"].settled == Decimal("0.5")
    events = [json.loads(x) for x in shared.path.read_text(encoding="utf-8").splitlines()]
    moved = [e for e in events if e.get("imported_from")]
    assert len(moved) == 5
    assert all(e["import_note"] == "clone ledger, 25 Nov" for e in moved)
    # the original fields are kept as they were, ids included
    originals = [json.loads(x) for x in stray.path.read_text(encoding="utf-8").splitlines()]
    assert [{k: v for k, v in e.items() if not k.startswith("import")} for e in moved] \
        == originals

    again = shared.import_events(stray.path, note="clone ledger, 25 Nov")
    assert again["imported"] == 0 and again["already_present"] == 5
    assert shared.summary().tasks["A1_advisor"].settled == Decimal("0.0009")


def test_import_refuses_an_id_that_means_something_else(tmp_path):
    stray = _clone_ledger(tmp_path / "clone.jsonl")
    shared = Ledger(tmp_path / "shared.jsonl")
    first = json.loads(stray.path.read_text(encoding="utf-8").splitlines()[1])
    shared.path.write_text(json.dumps({**first, "cost_usd": "9"}) + "\n", encoding="utf-8")
    with pytest.raises(LedgerCorrupt):
        shared.import_events(stray.path, note="x")


def test_import_refuses_a_ledger_into_itself_and_needs_a_note(tmp_path):
    led = _clone_ledger(tmp_path / "spend.jsonl")
    with pytest.raises(BudgetError):
        led.import_events(led.path, note="x")
    with pytest.raises(ValueError):
        Ledger(tmp_path / "other.jsonl").import_events(led.path, note=" ")
