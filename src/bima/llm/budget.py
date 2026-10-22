"""The shared API spend ledger. Every paid call goes through here.

The top-up for the remaining work is about $25, split into caps by task
(build plan §4.6). This module enforces them in code: a call that *could*
take a task over its cap is refused **before** it is sent, not noticed after.

    from bima.llm.budget import Ledger

    ledger = Ledger()
    with ledger.charge("V2V3", estimate_usd=0.004, model="claude-haiku-4-5",
                       purpose="letter draft, scenario 17") as charge:
        response = client.complete(prompt)          # the paid call
        charge.settle(response.cost_usd,
                      prompt_tokens=response.prompt_tokens,
                      completion_tokens=response.completion_tokens)

How it decides
--------------

The cost of a call is not known until it returns, so a call first
**reserves** its estimate. A reservation is refused when

    settled spend + open reservations + this estimate  >  the task's cap

(or the same sum over every task exceeds the overall cap). When the call
returns, ``settle`` records the actual cost and releases the reservation. A
call that raises without settling is charged **its full estimate**, because a
request that reached the provider may have been billed even if the response
was lost. That errs towards refusing the next call, never towards overspending.
``cancel()`` before sending releases the reservation at no charge.

An actual cost above its estimate is recorded as it is (the money is spent),
so a run with optimistic estimates stops one call later than it should, not
never. The overshoot is bounded by the calls in flight at once.

Two tracks, one ledger
----------------------

Track A works in the main checkout and Track B in a separate git worktree
(build plan §4.7). A path relative to the working tree would give each track
its own ledger, and together they could spend twice the cap. The default
path is therefore the **main checkout's** ``results/spend.jsonl``, found
through git's common directory, so every worktree on the machine reads and
appends to the same file. ``BIMA_SPEND_LEDGER`` overrides it (tests use this).

Every read-check-append runs under an exclusive lock file next to the ledger,
so two processes cannot both pass the cap check on the same headroom.

The ledger is append-only JSON lines. A line that does not parse is an error,
not something to skip: a spend record that silently drops out of the total is
exactly the failure that understated A1's cost (silent bug 12).

Run ``python -m bima.llm.budget`` for spend and headroom per task.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

#: Caps from the build plan, §4.6, in US dollars. These cover the ~$25 top-up
#: only; spend before it is recorded in reports/00, 04 and 05 and is not here.
#: R5 is the Anthropic prompt-paraphrase study (~$12.93) plus guided
#: completion at n = 200 (~$1). V2V3 covers development and evaluation of the
#: letters (V2) and the explainer (V3) together, as the plan states it.
CAPS: dict[str, Decimal] = {
    "R5": Decimal("14"),
    "V2V3": Decimal("5"),
    "demo": Decimal("3"),
    "reserve": Decimal("3"),
    #: A separate account: an Anthropic API key with $190 of credit, given by
    #: the owner on 22 Oct 2026 for a thorough analysis across Claude models
    #: (direct API, not OpenRouter). $5 is kept back as a margin against any
    #: difference between token-priced estimates and Anthropic's billing.
    "claude_direct": Decimal("140"),
    #: Track A's share of the same Anthropic credit (its model-ladder study,
    #: found running outside the ledger on 22 Oct; split agreed in TASKS.md).
    "claude_direct_A": Decimal("45"),
}

#: The sum of the caps. Also enforced on its own, so that adding a task to
#: ``CAPS`` cannot raise total spend without someone changing this line too.
#: $25 OpenRouter top-up + $185 of the owner's Anthropic credit (B $140, A $45).
TOTAL_CAP = Decimal("210")

#: Tasks that may only be charged with the owner's explicit approval
#: (build plan §7: "spend from the reserve ... stop and ask").
NEEDS_APPROVAL = frozenset({"reserve"})

#: An open reservation older than this is treated as a call that died without
#: settling, and charged at its estimate (it stays counted, it just stops
#: being "open"). Longer than any timeout this project sets on a call.
STALE_RESERVATION_S = 3600

#: A lock file older than this is assumed left behind by a killed process.
STALE_LOCK_S = 30.0

ZERO = Decimal(0)


class BudgetError(RuntimeError):
    """Base class for ledger refusals."""


class BudgetExceeded(BudgetError):
    """The call could take a task, or the whole top-up, over its cap."""


class ApprovalRequired(BudgetError):
    """The task (the reserve) needs the owner's approval, and none was given."""


class UnknownTask(BudgetError):
    """No cap exists for this task, so no call may be charged to it."""


class LedgerCorrupt(BudgetError):
    """A ledger line does not parse. Fix the file; do not skip the line."""


def default_ledger_path() -> Path:
    """``results/spend.jsonl`` in the main checkout, shared by every worktree."""
    override = os.environ.get("BIMA_SPEND_LEDGER")
    if override:
        return Path(override)
    here = Path(__file__).resolve().parent
    try:
        common = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=here, capture_output=True, text=True, timeout=10, check=True,
        ).stdout.strip()
        main_checkout = Path(common).parent
    except (OSError, subprocess.SubprocessError):
        # No git (for example the laptop zip): the package's own repository.
        main_checkout = here.parents[2]
    return main_checkout / "results" / "spend.jsonl"


def _now() -> datetime:
    return datetime.now(UTC)


def _money(value: float | Decimal | str) -> Decimal:
    """Dollars as a Decimal, from whatever the provider returned.

    Floats go through ``str`` so 0.1 stays 0.1 rather than its binary
    expansion. Negative or non-finite costs are refused: a provider never
    refunds through a call's usage field, and a NaN would poison every total.
    """
    amount = Decimal(str(value))
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"cost must be a finite non-negative amount, got {value!r}")
    return amount


@dataclass
class TaskSpend:
    task: str
    cap: Decimal
    settled: Decimal = ZERO
    reserved: Decimal = ZERO
    calls: int = 0

    @property
    def committed(self) -> Decimal:
        return self.settled + self.reserved

    @property
    def remaining(self) -> Decimal:
        return self.cap - self.committed


@dataclass
class Summary:
    tasks: dict[str, TaskSpend] = field(default_factory=dict)

    @property
    def settled(self) -> Decimal:
        return sum((t.settled for t in self.tasks.values()), ZERO)

    @property
    def committed(self) -> Decimal:
        return sum((t.committed for t in self.tasks.values()), ZERO)

    def format(self) -> str:
        rows = [f"{'task':<9}{'cap':>8}{'spent':>10}{'open':>9}{'left':>9}{'calls':>7}"]
        for t in self.tasks.values():
            rows.append(f"{t.task:<9}{t.cap:>8.2f}{t.settled:>10.4f}"
                        f"{t.reserved:>9.4f}{t.remaining:>9.4f}{t.calls:>7}")
        rows.append(f"{'total':<9}{TOTAL_CAP:>8.2f}{self.settled:>10.4f}"
                    f"{self.committed - self.settled:>9.4f}"
                    f"{TOTAL_CAP - self.committed:>9.4f}")
        return "\n".join(rows)


class Ledger:
    """Append-only spend ledger with per-task caps, safe across processes."""

    def __init__(self, path: Path | str | None = None, *,
                 caps: dict[str, Decimal] | None = None,
                 total_cap: Decimal | None = None,
                 clock=_now) -> None:
        self.path = Path(path) if path is not None else default_ledger_path()
        self.caps = dict(CAPS if caps is None else caps)
        self.total_cap = TOTAL_CAP if total_cap is None else total_cap
        self._clock = clock
        self._lock_path = self.path.with_name(self.path.name + ".lock")
        self._thread_lock = threading.Lock()

    # ------------------------------------------------------------ locking --
    @contextmanager
    def _locked(self):
        """Exclusive across threads (a mutex) and processes (a lock file)."""
        with self._thread_lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            deadline = time.monotonic() + 60
            while True:
                try:
                    fd = os.open(self._lock_path,
                                 os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                    os.write(fd, str(os.getpid()).encode())
                    os.close(fd)
                    break
                except (FileExistsError, PermissionError):
                    # Windows answers PermissionError, not FileExistsError,
                    # while another process is deleting the lock file.
                    try:
                        age = time.time() - self._lock_path.stat().st_mtime
                    except FileNotFoundError:
                        continue
                    if age > STALE_LOCK_S:
                        self._lock_path.unlink(missing_ok=True)
                        continue
                    if time.monotonic() > deadline:
                        raise BudgetError(
                            f"could not lock {self._lock_path} for 60 s; if no "
                            f"other process is running, delete the lock file"
                        ) from None
                    time.sleep(0.01)
            try:
                yield
            finally:
                self._lock_path.unlink(missing_ok=True)

    # ------------------------------------------------------------ reading --
    def _events(self) -> list[dict]:
        if not self.path.exists():
            return []
        events = []
        with self.path.open(encoding="utf-8") as fh:
            for number, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError as err:
                    raise LedgerCorrupt(
                        f"{self.path} line {number} does not parse ({err}); "
                        f"a skipped spend line would understate the total") from err
        return events

    def _summarise(self, events: list[dict]) -> Summary:
        summary = Summary({task: TaskSpend(task, cap)
                           for task, cap in self.caps.items()})
        open_reservations: dict[str, dict] = {}
        for ev in events:
            task = ev["task"]
            spend = summary.tasks.setdefault(task, TaskSpend(task, ZERO))
            if ev["event"] == "reserve":
                open_reservations[ev["id"]] = ev
            elif ev["event"] in ("settle", "cancel"):
                open_reservations.pop(ev["id"], None)
                if ev["event"] == "settle":
                    spend.settled += Decimal(ev["cost_usd"])
                    spend.calls += 1
        now = self._clock()
        for ev in open_reservations.values():
            spend = summary.tasks[ev["task"]]
            age = (now - datetime.fromisoformat(ev["utc"])).total_seconds()
            # Stale or not, an unsettled reservation stays counted: the call
            # may have been billed. Staleness only matters for reporting.
            spend.reserved += Decimal(ev["estimate_usd"])
            if age > STALE_RESERVATION_S:
                spend.calls += 1
        return summary

    def summary(self) -> Summary:
        with self._locked():
            return self._summarise(self._events())

    # ------------------------------------------------------------ writing --
    def _append(self, event: dict) -> None:
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def reserve(self, task: str, estimate_usd: float | Decimal, *,
                model: str, purpose: str = "", track: str | None = None,
                approval: str | None = None) -> str:
        """Hold ``estimate_usd`` against ``task`` or refuse. Returns the id."""
        if task not in self.caps:
            raise UnknownTask(
                f"no cap for task {task!r}; known tasks: {sorted(self.caps)}")
        if task in NEEDS_APPROVAL and not (approval and approval.strip()):
            raise ApprovalRequired(
                f"task {task!r} needs the owner's approval (build plan §7); "
                f"pass approval='<who approved, when, where recorded>'")
        estimate = _money(estimate_usd)
        if estimate == 0:
            raise ValueError("a paid call needs a non-zero estimate; "
                             "cached responses should not touch the ledger")

        with self._locked():
            summary = self._summarise(self._events())
            spend = summary.tasks[task]
            if spend.committed + estimate > spend.cap:
                raise BudgetExceeded(
                    f"{task}: ${spend.settled:.4f} spent + ${spend.reserved:.4f} "
                    f"in flight + ${estimate:.4f} estimate exceeds the "
                    f"${spend.cap:.2f} cap; stop and ask (build plan §4.6)")
            if summary.committed + estimate > self.total_cap:
                raise BudgetExceeded(
                    f"total: ${summary.committed:.4f} committed + "
                    f"${estimate:.4f} exceeds the ${self.total_cap:.2f} top-up")
            reservation_id = uuid.uuid4().hex
            self._append({
                "event": "reserve", "id": reservation_id, "task": task,
                "estimate_usd": str(estimate), "model": model,
                "purpose": purpose, "track": track or os.environ.get("BIMA_TRACK"),
                "approval": approval, "pid": os.getpid(),
                "utc": self._clock().isoformat(),
            })
            return reservation_id

    def _close(self, reservation_id: str, event: str, **fields) -> None:
        with self._locked():
            events = self._events()
            opened = next((e for e in events if e.get("id") == reservation_id
                           and e["event"] == "reserve"), None)
            if opened is None:
                raise BudgetError(f"no reservation {reservation_id}")
            if any(e.get("id") == reservation_id and e["event"] != "reserve"
                   for e in events):
                raise BudgetError(f"reservation {reservation_id} already closed")
            self._append({"event": event, "id": reservation_id,
                          "task": opened["task"], "model": opened["model"],
                          "utc": self._clock().isoformat(), **fields})

    def settle(self, reservation_id: str, cost_usd: float | Decimal, *,
               prompt_tokens: int | None = None,
               completion_tokens: int | None = None,
               note: str = "") -> None:
        """Record what the call actually cost and release its reservation."""
        self._close(reservation_id, "settle", cost_usd=str(_money(cost_usd)),
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens, note=note)

    def cancel(self, reservation_id: str, note: str = "") -> None:
        """Release a reservation for a call that was never sent."""
        self._close(reservation_id, "cancel", note=note)

    @contextmanager
    def charge(self, task: str, estimate_usd: float | Decimal, *, model: str,
               purpose: str = "", track: str | None = None,
               approval: str | None = None):
        """Reserve, yield a handle to settle, and never leave a call unpaid.

        Leaving the block without ``settle`` or ``cancel`` (an exception, or
        a forgotten call) charges the full estimate: the request may have
        been billed even though its response was lost.
        """
        handle = _Charge(self, self.reserve(task, estimate_usd, model=model,
                                            purpose=purpose, track=track,
                                            approval=approval),
                         _money(estimate_usd))
        try:
            yield handle
        except BaseException as err:
            if not handle.closed:
                handle.settle(handle.estimate,
                              note=f"charged at estimate: {type(err).__name__}")
            raise
        if not handle.closed:
            handle.settle(handle.estimate,
                          note="charged at estimate: block exited without settle")


class _Charge:
    def __init__(self, ledger: Ledger, reservation_id: str, estimate: Decimal):
        self.ledger = ledger
        self.id = reservation_id
        self.estimate = estimate
        self.closed = False

    def settle(self, cost_usd: float | Decimal, **fields) -> None:
        self.ledger.settle(self.id, cost_usd, **fields)
        self.closed = True

    def cancel(self, note: str = "") -> None:
        self.ledger.cancel(self.id, note)
        self.closed = True


def estimate_usd(prompt_chars: int, max_output_tokens: int, *,
                 input_per_million: float, output_per_million: float) -> Decimal:
    """A conservative pre-call estimate from a price quote.

    Assumes 3 characters per token (English prose runs ~4; Hindi and
    rupee-heavy tables run lower) and that the full output budget is used.
    Both err high, which is the safe direction for a reservation.
    """
    tokens_in = Decimal(prompt_chars) / 3
    return ((tokens_in * Decimal(str(input_per_million))
             + Decimal(max_output_tokens) * Decimal(str(output_per_million)))
            / Decimal(1_000_000))


def main() -> None:
    ledger = Ledger()
    print(f"ledger: {ledger.path}")
    print(ledger.summary().format())


if __name__ == "__main__":
    main()
