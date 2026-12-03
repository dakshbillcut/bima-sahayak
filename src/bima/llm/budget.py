"""The shared API spend ledger. Every paid call goes through here.

Caps by task come from the November plan (Part 1, section 1.4); the October
tasks are closed at what they spent (``LEGACY_CAPS``). This module enforces them in code: a call that *could*
take a task over its cap is refused **before** it is sent, not noticed after.

    from bima.llm.budget import Ledger

    ledger = Ledger()
    with ledger.charge("A1_advisor", estimate_usd=0.004, model="claude-haiku-4-5",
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

#: October tasks, **closed**: each cap is what the task had committed (settled
#: plus open reservations) on 11 Nov 2026, when the November plan replaced the
#: October caps. Their history stays in the ledger and in every summary; any
#: new call charged to them is refused. Before 11 Nov the caps were R5 $14,
#: V2V3 $5, demo $3, reserve $3 (the ~$25 OpenRouter top-up, build plan §4.6),
#: claude_direct $140 and claude_direct_A $45 (the owner's Anthropic credit of
#: 22 Oct, split B/A).
LEGACY_CAPS: dict[str, Decimal] = {
    "R5": Decimal("13.94768186666666666666666667"),
    "V2V3": Decimal("0"),
    "demo": Decimal("0"),
    "reserve": Decimal("1.52707283"),
    "claude_direct": Decimal("84.33959415000005236987"),
    "claude_direct_A": Decimal("0"),
    # Track A's 22 Oct model ladder ran outside the ledger. Recorded on 16 Nov
    # (owner's instruction) as one settle event marked "estimated, outside
    # ledger", so the paper's total is honest. Closed: nothing new is charged.
    "oct22_trackA_untracked": Decimal("30"),
}

#: The November plan (Part 1, section 1.4), in US dollars: $200 of Anthropic
#: budget decided by the owner on 11 Nov 2026 (decision N4). Gemini and Sarvam
#: credits are separate and not capped here.
#: Moves of 16 Nov 2026 (owner's defaults, inside the $200): B6_termrisk gave
#: $0.60 to B3_ladder (Haiku 4.5 arm on A3 v3), $6 to B7_readers and $4 to
#: B8_counterfactual, leaving it $4.40 (it had spent $2.94).
NOVEMBER_CAPS: dict[str, Decimal] = {
    "B3_ladder": Decimal("70.60"),     # B3: fresh-claim model ladder, M2, M3; B2 prompted arms
    "B6_termrisk": Decimal("4.40"),    # B6: clause pre-labels, two families; zero-shot baseline
    "B7_readers": Decimal("6"),        # B7: LLM bill readers, end to end
    "B8_counterfactual": Decimal("4"),  # B8 item 4: counterfactual contamination; hard stop
    "B4B5_docs": Decimal("10"),        # B4/B5: document classification, premium tables
    "B5_r6_annotator": Decimal("5"),   # B5: R6 second annotator (Gemini first)
    "A1_advisor": Decimal("40"),       # A1: advisor chatbot and explainer
    "A4A5_claims": Decimal("25"),      # A4/A5: claim extraction, letters, 450-letter eval
    "demo_nov": Decimal("5"),          # demo rehearsal and fixtures
    "reserve_nov": Decimal("30"),      # ask the owner first
}

#: Caps the owner approved on 26-27 Nov 2026 in the lead prompt (L10, L11), on top of the $200.
LEAD_CAPS: dict[str, Decimal] = {
    "B2_frontier_arms": Decimal("40"),  # L10: Sonnet 5.5 and Opus 5.5 prompted arms on the A3 v3 test
    "A1_voice_adapt": Decimal("20"),    # L11: synthetic speech of common questions, Whisper LoRA
    "R_review": Decimal("25"),          # owner 28 Nov (RUN_NEXT_28NOV.md): examiner-review evidence runs
    "demo_site": Decimal("25"),         # owner 3 Dec: the live site's AI agent (Opus 5.5), hard cap
}

CAPS: dict[str, Decimal] = {**LEGACY_CAPS, **NOVEMBER_CAPS, **LEAD_CAPS}

#: The sum of the caps. Also enforced on its own, so that adding a task to
#: ``CAPS`` cannot raise total spend without someone changing this line too.
TOTAL_CAP = (sum(LEGACY_CAPS.values(), Decimal(0)) + Decimal("200") + Decimal("60")
             + Decimal("25") + Decimal("25"))

def product_task(default: str) -> str:
    """The cap a product path (assistant, appeal letter, voice, bill reader) charges.

    ``BIMA_SITE_TASK`` when set; else, on the live site (``BIMA_SITE_MODEL`` or
    ``BIMA_SITE=1`` set), ``demo_site``, so every paid path of the hosted site
    is under its $25 cap (owner, 3 Dec 2026); else ``default`` (the laptop demo
    and the research runners keep their own caps).
    """
    explicit = (os.environ.get("BIMA_SITE_TASK") or "").strip()
    if explicit:
        return explicit
    if (os.environ.get("BIMA_SITE_MODEL") or "").strip() or             (os.environ.get("BIMA_SITE") or "").strip() in ("1", "true", "yes"):
        return "demo_site"
    return default


#: Tasks that may only be charged with the owner's explicit approval
#: (build plan §7: "spend from the reserve ... stop and ask").
NEEDS_APPROVAL = frozenset({"reserve", "reserve_nov"})

#: An open reservation older than this is treated as a call that died without
#: settling, and charged at its estimate (it stays counted, it just stops
#: being "open"). Longer than any timeout this project sets on a call.
STALE_RESERVATION_S = 3600

#: A lock file older than this is assumed left behind by a killed process.
STALE_LOCK_S = 30.0

#: Parsed ledger events per path, per process (``Ledger._events``).
_EVENT_CACHE: dict[str, dict] = {}
_EVENT_CACHE_LOCK = threading.Lock()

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


class SharedLedgerMissing(BudgetError):
    """``BIMA_SPEND_LEDGER`` is not set, so there is no shared ledger to charge."""


def _from_dotenv(key: str) -> str | None:
    """``key`` from the checkout's ``.env`` (gitignored), if set there.

    One setting makes every clone and worktree on a machine share one ledger:
    put ``BIMA_SPEND_LEDGER=<path to the shared results/spend.jsonl>`` in each
    checkout's ``.env``. The environment variable still wins.
    """
    env = Path(__file__).resolve().parents[3] / ".env"
    try:
        for line in env.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == key and value.strip():
                return value.strip().strip('"').strip("'")
    except OSError:
        return None
    return None


def default_ledger_path() -> Path:
    """``results/spend.jsonl`` in the main checkout, shared by every worktree."""
    override = os.environ.get("BIMA_SPEND_LEDGER") or _from_dotenv("BIMA_SPEND_LEDGER")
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


def shared_ledger() -> Ledger:
    """The ledger every checkout on this machine shares, or a refusal.

    ``Ledger()`` falls back to the git checkout's own ``results/spend.jsonl``
    when ``BIMA_SPEND_LEDGER`` is unset. In a separate clone (not a worktree)
    that is a second, private ledger: Track A's A1 voice spend (36 Sarvam
    calls, $0.0197, 25 Nov 2026) went there and was missing from the shared
    total until it was imported (``Ledger.import_events``). Paid code that
    must never do that again asks for this instead: the path comes from the
    environment or ``.env``, and nothing else.
    """
    path = os.environ.get("BIMA_SPEND_LEDGER") or _from_dotenv("BIMA_SPEND_LEDGER")
    if not path:
        raise SharedLedgerMissing(
            "no shared spend ledger: set BIMA_SPEND_LEDGER in .env to the "
            "shared results/spend.jsonl before making paid calls")
    return Ledger(Path(path))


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
        rows = [f"{'task':<16}{'cap':>8}{'spent':>10}{'open':>9}{'left':>9}{'calls':>7}"]
        for t in self.tasks.values():
            rows.append(f"{t.task:<16}{t.cap:>8.2f}{t.settled:>10.4f}"
                        f"{t.reserved:>9.4f}{t.remaining:>9.4f}{t.calls:>7}")
        rows.append(f"{'total':<16}{TOTAL_CAP:>8.2f}{self.settled:>10.4f}"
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
        """Every event in the ledger, in order.

        The file only grows, so each process keeps what it has parsed (per
        path, shared by every ``Ledger`` on that path) and reads only the
        lines appended since. The bytes just before the saved offset are
        compared first: a ledger rewritten or truncated in place is read again
        from the start. A last line with no newline yet is parsed every time
        and not kept, so it is never counted twice."""
        if not self.path.exists():
            return []
        key = str(self.path.resolve())
        with _EVENT_CACHE_LOCK:
            cache = _EVENT_CACHE.get(key)
            with self.path.open("rb") as fh:
                size = os.fstat(fh.fileno()).st_size
                if cache is not None:
                    start = cache["offset"] - len(cache["tail"])
                    fh.seek(start)
                    if size < cache["offset"] or fh.read(len(cache["tail"])) != cache["tail"]:
                        cache = None
                if cache is None:
                    cache = {"offset": 0, "tail": b"", "events": [], "lines": 0}
                fh.seek(cache["offset"])
                data = fh.read()
            end = data.rfind(b"\n") + 1
            whole, rest = data[:end], data[end:]
            fresh = []
            lines = whole.split(b"\n")[:-1] if whole else []
            for i, raw in enumerate(lines, start=cache["lines"] + 1):
                fresh.append(self._parse_line(raw, i))
            fresh = [e for e in fresh if e is not None]
            cache = {"offset": cache["offset"] + end,
                     "tail": (cache["tail"] + whole)[-256:],
                     "events": cache["events"] + fresh,
                     "lines": cache["lines"] + len(lines)}
            _EVENT_CACHE[key] = cache
            events = list(cache["events"])
        last = self._parse_line(rest, cache["lines"] + 1) if rest.strip() else None
        if last is not None:
            events.append(last)
        return events

    def _parse_line(self, raw: bytes, number: int) -> dict | None:
        line = raw.decode("utf-8")
        if not line.strip():
            return None
        try:
            return json.loads(line)
        except json.JSONDecodeError as err:
            raise LedgerCorrupt(
                f"{self.path} line {number} does not parse ({err}); "
                f"a skipped spend line would understate the total") from err

    def _summarise(self, events: list[dict]) -> Summary:
        summary = Summary({task: TaskSpend(task, cap)
                           for task, cap in self.caps.items()})
        open_reservations: dict[str, dict] = {}
        for ev in events:
            if ev["event"] == "price":
                continue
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

    def record_price(self, model: str, *, input_per_million: str | Decimal,
                     output_per_million: str | Decimal, source: str,
                     retrieved: str, batch_discount: str | Decimal = "0.5",
                     note: str = "") -> None:
        """Record the price used for ``model``, where it came from and when.

        Prices live in the ledger, not in code comments (November plan,
        section 1.4), so every reconciliation can see which rate a cost was
        computed at. The latest record for a model wins.
        """
        if not source.strip():
            raise ValueError("a price needs its source (a URL or document)")
        try:
            datetime.strptime(retrieved, "%Y-%m-%d")
        except ValueError as err:
            raise ValueError(f"retrieved must be YYYY-MM-DD, got {retrieved!r}") from err
        with self._locked():
            self._append({
                "event": "price", "model": model,
                "input_per_million": str(_money(input_per_million)),
                "output_per_million": str(_money(output_per_million)),
                "batch_discount": str(_money(batch_discount)),
                "source": source, "retrieved": retrieved, "note": note,
                "utc": self._clock().isoformat(),
            })

    def prices(self) -> dict[str, dict]:
        """The latest price record per model."""
        with self._locked():
            return {ev["model"]: ev for ev in self._events() if ev["event"] == "price"}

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
            if task in LEGACY_CAPS and self.caps.get(task) == LEGACY_CAPS[task]:
                raise BudgetExceeded(
                    f"{task}: closed on 11 Nov 2026 (November plan replaced the "
                    f"October caps); charge one of {sorted(NOVEMBER_CAPS)}")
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

    def record_outside_ledger(self, task: str, cost_usd: float | Decimal, *,
                              model: str, note: str) -> None:
        """Record spend that happened without a reservation (estimated).

        For history only: the task must be a closed legacy task, the note says
        how the figure was estimated, and the event is marked so a
        reconciliation never mistakes it for a billed figure.
        """
        if task not in LEGACY_CAPS:
            raise BudgetError("only a closed legacy task can carry outside spend")
        if not note.strip():
            raise ValueError("say how the figure was estimated")
        with self._locked():
            self._append({"event": "settle", "id": f"outside-{uuid.uuid4().hex}",
                          "task": task, "model": model,
                          "cost_usd": str(_money(cost_usd)),
                          "estimated_outside_ledger": True, "note": note,
                          "utc": self._clock().isoformat()})

    def close_stale(self, task: str, note: str) -> list[str]:
        """Settle every open reservation of ``task`` at its estimate.

        An unsettled reservation is already counted at its estimate; this only
        stops it showing as "open". Returns the ids closed.
        """
        with self._locked():
            events = self._events()
        closed_ids = {e["id"] for e in events if e["event"] in ("settle", "cancel")}
        open_ = [e for e in events if e["event"] == "reserve" and e["task"] == task
                 and e["id"] not in closed_ids]
        for e in open_:
            self._close(e["id"], "settle", cost_usd=e["estimate_usd"],
                        prompt_tokens=None, completion_tokens=None,
                        note=f"stale reservation closed at its estimate: {note}")
        return [e["id"] for e in open_]

    def import_events(self, source: Path | str, *, note: str) -> dict:
        """Append another ledger's events to this one, once, unchanged.

        For spend that reached the wrong file (a clone's own ledger). Every
        event of ``source`` is appended as it was, ids included, plus
        ``imported_from``, ``import_note`` and ``imported_utc``; an event
        already here (same id and event type, same fields) is skipped, so a
        second run adds nothing and nothing is counted twice. An id that is
        here with different fields is refused: two records would then claim
        one call. The source file is only read.

        Returns counts and the dollars the imported events add.
        """
        source = Path(source)
        if not note.strip():
            raise ValueError("say where the events come from and why")
        if source.resolve() == self.path.resolve():
            raise BudgetError("a ledger cannot be imported into itself")
        incoming = Ledger(source, caps=self.caps, total_cap=self.total_cap)._events()
        mark = ("imported_from", "import_note", "imported_utc")
        with self._locked():
            here: dict[tuple, dict] = {}
            for e in self._events():
                if e.get("id"):
                    here[(e["id"], e["event"])] = {k: v for k, v in e.items() if k not in mark}
            new, present = [], 0
            for e in incoming:
                if not e.get("id"):
                    raise LedgerCorrupt(f"{source}: an event without an id cannot be "
                                        f"imported safely: {e}")
                key = (e["id"], e["event"])
                if key in here:
                    if here[key] != e:
                        raise LedgerCorrupt(
                            f"{source}: {e['event']} {e['id']} is already in {self.path} "
                            f"with different fields; not importing either")
                    present += 1
                    continue
                new.append(e)
            when = self._clock().isoformat()
            for e in new:
                self._append({**e, "imported_from": str(source), "import_note": note,
                              "imported_utc": when})
        closed = {e["id"] for e in new if e["event"] in ("settle", "cancel")}
        return {"imported": len(new), "already_present": present,
                "settled_usd": sum((Decimal(e["cost_usd"]) for e in new
                                    if e["event"] == "settle"), ZERO),
                "open_usd": sum((Decimal(e["estimate_usd"]) for e in new
                                 if e["event"] == "reserve" and e["id"] not in closed),
                                ZERO)}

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
    import sys
    ledger = Ledger()
    print(f"ledger: {ledger.path}")
    if sys.argv[1:] == ["prices"]:
        for model, p in sorted(ledger.prices().items()):
            print(f"{model:<22} in ${p['input_per_million']}/M  out ${p['output_per_million']}/M"
                  f"  batch x{p['batch_discount']}  {p['retrieved']}  {p['source']}")
        return
    print(ledger.summary().format())


if __name__ == "__main__":
    main()
