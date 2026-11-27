"""Spend per provider, per day, per ledger task, reconciled into one total.

Reads the shared ledger (results/spend.jsonl, every settle event) and writes
reports/SPEND_RECONCILIATION.md so the owner can hold it against the Anthropic
console (Usage / Cost, by day, UTC) and the OpenRouter activity page (which is
where every "google/..." and "anthropic/..." model id was billed) in a few
minutes. Bare "claude-..." ids went to the Anthropic API directly (batches);
"bulbul..." and "saaras..." are Sarvam (text-to-speech, speech-to-text).

It also explains every total quoted earlier (the cumulative ledger total at
the moment each was written, and what was spent between them), lists spend
recorded outside the shared ledger, and writes the per-task table the paper's
Table 9 uses to docs/paper/figures_data/spend_by_task.csv.

    python scripts/spend_reconciliation.py
    python scripts/spend_reconciliation.py --extra-ledger <path>   # a ledger kept outside the shared one (read only)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm.budget import (  # noqa: E402
    CAPS,
    LEAD_CAPS,
    LEGACY_CAPS,
    NOVEMBER_CAPS,
    TOTAL_CAP,
    Ledger,
)

OUT = ROOT / "reports" / "SPEND_RECONCILIATION.md"
CSV_OUT = ROOT / "docs" / "paper" / "figures_data" / "spend_by_task.csv"

#: Totals quoted in the records before this reconciliation: (value, where it was quoted).
QUOTED = [
    (Decimal("226.66"), "reports/SPEND_RECONCILIATION.md of 16 Nov ('Ledger total committed')"),
    (Decimal("243.92"), "docs/PAPER_FACTS.md §20, Spend row, 16 Nov ('all-time ... recorded')"),
]

#: Spend before this ledger existed: the last reading of the old OpenRouter ledger (25 Sep), $17.79, plus $0.21 for
#: the one run after it (docs/PAPER_FACTS.md §9, "API spend"). Not in results/spend.jsonl, which starts on 13 Oct.
PRE_LEDGER = Decimal("18.00")


def provider(model: str, event: dict) -> str:
    if event.get("estimated_outside_ledger"):
        return "Anthropic (estimated, outside ledger)"
    if "/" in model:
        return "OpenRouter"
    if model.startswith("claude-"):
        return "Anthropic (direct)"
    if model.startswith("gemini"):
        return "Google (direct)"
    if model.startswith(("bulbul", "saaras")):
        return "Sarvam (direct)"
    return "other"


def money(x: Decimal) -> str:
    return f"${x:,.2f}"


def read_events(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def settles_of(events: list[dict]) -> list[dict]:
    return sorted((e for e in events if e["event"] == "settle"), key=lambda e: e["utc"])


def when_reached(settles: list[dict], value: Decimal) -> tuple[int, Decimal] | None:
    """Index of the settle event after which the running total first rounds to ``value`` (cents), and that total."""
    total = Decimal(0)
    for i, e in enumerate(settles):
        total += Decimal(e["cost_usd"])
        if total.quantize(Decimal("0.01")) == value:
            return i, total
    return None


def window(settles: list[dict], start: int, end: int) -> dict[str, tuple[Decimal, int]]:
    """Spend per task in settles[start+1 .. end]."""
    out: dict[str, list] = defaultdict(lambda: [Decimal(0), 0])
    for e in settles[start + 1:end + 1]:
        out[e["task"]][0] += Decimal(e["cost_usd"])
        out[e["task"]][1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


def cap_group(task: str) -> str:
    if task in LEAD_CAPS:
        return "lead prompt, 27 Nov (L10, L11)"
    if task in NOVEMBER_CAPS:
        return "November plan, 11 Nov ($200)"
    if task in LEGACY_CAPS:
        return "October, closed 11 Nov"
    return "not a cap"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--extra-ledger", action="append", default=[],
                    help="a ledger kept outside the shared one; read, reported, never merged")
    a = ap.parse_args()

    led = Ledger()
    events = read_events(led.path)
    settles = settles_of(events)
    reserved_on = {e["id"]: e["utc"][:10] for e in events if e["event"] == "reserve"}
    shared_ids = {e["id"] for e in events if "id" in e}
    snapshot = settles[-1]["utc"][:19] + "Z" if settles else "no events"

    def day_of(e: dict) -> str:
        # Spend is dated when it happened: a stale reservation closed later is
        # dated by its reservation; the 22 Oct outside spend by its run.
        if e["task"] == "oct22_trackA_untracked":
            return "2026-10-22"
        if str(e.get("note", "")).startswith("stale reservation closed"):
            return reserved_on.get(e["id"], e["utc"][:10])
        return e["utc"][:10]

    by_day = defaultdict(Decimal)
    by_task = defaultdict(Decimal)
    calls_task = defaultdict(int)
    by_model = defaultdict(lambda: [Decimal(0), 0])
    for e in settles:
        p = provider(e.get("model") or "", e)
        cost = Decimal(e["cost_usd"])
        by_day[(p, day_of(e))] += cost
        by_task[(p, e["task"])] += cost
        calls_task[e["task"]] += 1
        by_model[(p, e.get("model") or "?")][0] += cost
        by_model[(p, e.get("model") or "?")][1] += 1
    summary = led.summary()
    settled_total = sum((Decimal(e["cost_usd"]) for e in settles), Decimal(0))
    open_total = sum((t.reserved for t in summary.tasks.values()), Decimal(0))
    estimated = sum((Decimal(e["cost_usd"]) for e in settles if e.get("estimated_outside_ledger")), Decimal(0))

    extras = []
    for path in a.extra_ledger:
        p = Path(path)
        ev = read_events(p) if p.exists() else []
        st = settles_of(ev)
        moved = sum(1 for e in st if e["id"] in shared_ids)
        cost = sum((Decimal(e["cost_usd"]) for e in st if e["id"] not in shared_ids), Decimal(0))
        tasks = sorted({e["task"] for e in st})
        models = sorted({e.get("model") or "?" for e in st})
        days = sorted({e["utc"][:10] for e in st})
        extras.append({"path": str(p), "exists": p.exists(), "settles": len(st), "moved": moved, "cost": cost,
                       "all_cost": sum((Decimal(e["cost_usd"]) for e in st), Decimal(0)),
                       "tasks": tasks, "models": models, "days": days})
    extra_unmoved = sum((x["cost"] for x in extras), Decimal(0))
    all_time = PRE_LEDGER + settled_total + open_total + extra_unmoved

    lines = [
        "# Spend reconciliation",
        "",
        "Built by `python scripts/spend_reconciliation.py"
        + "".join(f" --extra-ledger {Path(x['path']).as_posix()}" for x in extras)
        + f"` from `{led.path.name}` ({len(settles):,} settled calls or batches; last event {snapshot}). "
        "Dates are UTC, as both consoles show them. Re-run it for current figures: runs in progress add to the "
        "ledger.",
        "",
        "## One total",
        "",
        "| Part | Amount | Where it is recorded |",
        "|---|---|---|",
        f"| Before the shared ledger (to 25 Sep, OpenRouter) | {money(PRE_LEDGER)} | old OpenRouter ledger reading "
        "$17.79 + $0.21; `docs/PAPER_FACTS.md` §9 |",
        f"| Shared ledger, settled, billed calls | {money(settled_total - estimated)} | `{led.path.name}` |",
        f"| Shared ledger, settled, estimate for spend outside it (Track A's 22 Oct model ladder) | {money(estimated)} "
        "| one settle event marked `estimated_outside_ledger`; computed from tokens, not billed |",
        f"| Shared ledger, open reservations at the snapshot | {money(open_total)} | calls in flight |",
    ]
    for x in extras:
        where = (f"`{Path(x['path']).as_posix()}` ({', '.join(x['tasks'])}; {', '.join(x['models'])}; "
                 f"{', '.join(x['days'])})")
        if x["moved"] == x["settles"]:
            lines.append(f"| Kept in another ledger, {where}: {money(x['all_cost'])} ({x['all_cost']:.4f}), "
                         f"**already moved** into the shared ledger | $0.00 here | all {x['settles']} settles found in "
                         "the shared ledger by id; counted once, in the rows above |")
        else:
            lines.append(f"| Kept outside the shared ledger, not yet moved: {where} | {money(x['cost'])} "
                         f"({x['cost']:.4f}; {x['settles'] - x['moved']} of {x['settles']} settles not in the shared "
                         "ledger) | to be moved into the shared ledger; counted here once |")
    lines += [
        f"| **All spend recorded, all time** | **{money(all_time)}** | |",
        "",
        "Not in any run's counter: the Claude judge's 100 calls on Google's drafts in B4 scaled (September; "
        "`docs/PAPER_FACTS.md` §7); whether the September ledger reading includes them is not recorded. The ledger "
        "records each response's usage at the ledger's price records, so a console can differ by rounding and batch "
        "discounts. **Only one provider-side figure has been read** (OpenRouter, 14 Oct, below); none from the "
        "Anthropic console (`docs/LIMITATIONS.md` item 20).",
        "",
        "## The totals quoted earlier",
        "",
        "Each earlier total is the running ledger total at the moment it was written. Located by replaying the "
        "settle events in time order:",
        "",
        "| Quoted | Where | Ledger reached it at (UTC) | Last task before it |",
        "|---|---|---|---|",
    ]
    marks = []
    for value, where in QUOTED:
        hit = when_reached(settles, value)
        if hit is None:
            lines.append(f"| {money(value)} | {where} | not reached exactly | — |")
            continue
        i, total = hit
        marks.append((value, i, total))
        lines.append(f"| {money(value)} | {where} | {settles[i]['utc'][:19]} (running total {total:.4f}) "
                     f"| `{settles[i]['task']}` |")
    lines.append("")
    if len(marks) == 2:
        (v1, i1, t1), (v2, i2, t2) = marks
        w = window(settles, i1, i2)
        lines += [f"**{money(v1)} to {money(v2)}** (+{money(t2 - t1)}): spent between the two moments, all on "
                  f"15 Nov UTC:", "", "| Task | Spend | Calls |", "|---|---|---|"]
        for task, (cost, n) in sorted(w.items(), key=lambda kv: -kv[1][0]):
            lines.append(f"| `{task}` | {money(cost)} ({cost:.4f}) | {n} |")
        after = settled_total - t2
        lines += ["", f"**{money(v2)} to the ledger now** ({money(settled_total)} settled): +{money(after)} after "
                  f"{settles[i2]['utc'][:19]}, by task:", "", "| Task | Spend | Calls |", "|---|---|---|"]
        for task, (cost, n) in sorted(window(settles, i2, len(settles) - 1).items(), key=lambda kv: -kv[1][0]):
            lines.append(f"| `{task}` | {money(cost)} ({cost:.4f}) | {n} |")
        lines.append("")
    # The one provider-side figure on record: OpenRouter's own usage counter, read just before the R5 PAL v4
    # re-run on 14 Oct (docs/PAPER_FACTS.md §9). Compare it with what was recorded for OpenRouter up to then.
    first_v4 = min((e["utc"] for e in events if e["event"] == "reserve" and e.get("purpose") == "R5 pal_v4"),
                   default=None)
    if first_v4:
        before = sum((Decimal(e["cost_usd"]) for e in settles
                      if e["utc"] < first_v4 and provider(e.get("model") or "", e) == "OpenRouter"), Decimal(0))
        stale = sum((Decimal(e["cost_usd"]) for e in settles if e["task"] == "R5"
                     and str(e.get("note", "")).startswith("stale reservation closed")), Decimal(0))
        rec = PRE_LEDGER + before
        lines += ["## The one provider-side reading", "",
                  f"OpenRouter's own counter read **$30.06** used just before the R5 PAL v4 re-run "
                  f"(first call {first_v4[:19]} UTC; `docs/PAPER_FACTS.md` §9). Recorded for OpenRouter up to then: "
                  f"{money(PRE_LEDGER)} before the shared ledger + {money(before)} in it = **{money(rec)}**, "
                  f"or {money(rec + stale)} with the {money(stale)} of reservations from the run that died at 01:43 IST on 14 Oct, "
                  f"closed at their estimate on 16 Nov. The counter is {money(rec - Decimal('30.06'))} to "
                  f"{money(rec + stale - Decimal('30.06'))} below what was recorded: the records do not under-count "
                  "OpenRouter at that point. No Anthropic console figure has been read.", ""]

    a4 = [e for e in settles if e["task"] == "A4A5_claims"]
    if a4:
        days = defaultdict(lambda: [Decimal(0), 0, "", ""])
        for e in a4:
            d = days[e["utc"][:10]]
            d[0] += Decimal(e["cost_usd"])
            d[1] += 1
            d[2] = d[2] or e["utc"][11:16]
            d[3] = e["utc"][11:16]
        lines += ["## The A4A5 line", "",
                  f"The 16 Nov reconciliation showed `A4A5_claims` at $0.00 because it was written at "
                  f"{settles[marks[0][1]]['utc'][11:16] if marks else '?'} UTC on 15 Nov, before Track A's first A5 "
                  f"letter call at {a4[0]['utc'][11:16]} UTC. The line now:", "",
                  "| Day (UTC) | Calls | Spend | First-last call |", "|---|---|---|---|"]
        for day, (cost, n, first, last) in sorted(days.items()):
            lines.append(f"| {day} | {n} | {money(cost)} ({cost:.4f}) | {first}-{last} |")
        tot = sum((d[0] for d in days.values()), Decimal(0))
        lines += ["", f"Total {money(tot)} of {money(CAPS['A4A5_claims'])}. The 15 Nov calls are the A5 pilot and "
                  "450-letter evaluation; the 27 Nov calls are the C7 re-check and the live-letter selection "
                  "(L8(a)). `reports/A5_appeal.md` gives the 15 Nov run as $14.92 and `PROGRESS.md` as $15.18; the "
                  "ledger has $15.18 for those calls, so $15.18 is the figure to use.", ""]

    lines += ["## Caps", "",
              f"Sum of caps {money(TOTAL_CAP)} (`TOTAL_CAP`, enforced on its own): October tasks closed at what they "
              f"spent {money(sum(LEGACY_CAPS.values(), Decimal(0)))}, the November $200, and the lead prompt's "
              f"{money(sum(LEAD_CAPS.values(), Decimal(0)))} added since the 16 Nov reconciliation.", "",
              "| Task | Cap | Group | Settled | Calls | Left |", "|---|---|---|---|---|---|"]
    csv_rows = []
    for task in CAPS:
        t = summary.tasks[task]
        lines.append(f"| `{task}` | {money(CAPS[task])} | {cap_group(task)} | {money(t.settled)} | "
                     f"{calls_task.get(task, 0):,} | {money(t.remaining)} |")
        csv_rows.append({"task": task, "cap_usd": f"{CAPS[task]:.2f}", "group": cap_group(task),
                         "settled_usd": f"{t.settled:.4f}", "open_usd": f"{t.reserved:.4f}",
                         "calls": calls_task.get(task, 0), "left_usd": f"{t.remaining:.4f}"})

    lines += ["", "## By provider and day", "", "| Provider | Day (UTC) | Ledger spend |", "|---|---|---|"]
    for (p, day), cost in sorted(by_day.items()):
        lines.append(f"| {p} | {day} | {money(cost)} |")
    totals = defaultdict(Decimal)
    for (p, _), cost in by_day.items():
        totals[p] += cost
    lines += ["", "**Totals by provider:** " + "; ".join(
        f"{p} {money(c)}" for p, c in sorted(totals.items())) + ".", "",
        "## By ledger task and provider", "",
        "| Task | Provider | Spend | Cap | Left | Status |", "|---|---|---|---|---|---|"]
    for (p, task), cost in sorted(by_task.items()):
        t = summary.tasks[task]
        status = "closed" if task in LEGACY_CAPS else "open"
        lines.append(f"| `{task}` | {p} | {money(cost)} | {money(CAPS.get(task, t.cap))} "
                     f"| {money(t.remaining)} | {status} |")
    unused = [t for t in CAPS if not any(task == t for _, task in by_task)]
    for task in unused:
        t = summary.tasks[task]
        lines.append(f"| `{task}` | — | $0.00 | {money(t.cap)} | {money(t.remaining)} | "
                     f"{'closed' if task in LEGACY_CAPS else 'open'} |")
    lines += ["", "## By model", "", "| Provider | Model | Calls or batches | Spend |",
              "|---|---|---|---|"]
    for (p, model), (cost, n) in sorted(by_model.items()):
        lines.append(f"| {p} | `{model}` | {n:,} | {money(cost)} |")
    lines += [
        "",
        "## Notes",
        "",
        f"* Open reservations at the snapshot: {money(open_total)}. The $0.33 that sat open on the "
        "closed R5 task (8 reservations from the 14 Oct run that died at 01:43 IST) was "
        "closed on 16 Nov at its estimate; it was already counted in R5's total.",
        "* `oct22_trackA_untracked` ($30) is Track A's 22 Oct model ladder, which ran "
        "outside the ledger. It is an estimate from token counts (computed as about $30.05, recorded as $30.00), "
        "not a billed figure, and is the one row the consoles may not match exactly.",
        "* `claude_direct` spent $5.84 on 11 Nov: the A3 v2 prompted batches submitted on 22 Oct and collected "
        "then; it is an October task.",
        "* `docs/PAPER_FACTS.md` §20's \"November $98.13\" is B3_ladder + B5_r6_annotator + B6_termrisk + "
        "reserve_nov at that moment, each rounded first (67.82 + 0.38 + 2.94 + 26.99); unrounded it is $98.12.",
        "* Sarvam charges are in rupees; the ledger converts at the rate in each settle note.",
        f"* Shared ledger committed now (settled + open): {money(summary.committed)}.",
    ]
    OUT.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(csv_rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(csv_rows)
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    CSV_OUT.write_bytes(buf.getvalue().encode("utf-8"))
    print("\n".join(lines[:30]))


if __name__ == "__main__":
    main()
