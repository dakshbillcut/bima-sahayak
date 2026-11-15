"""Spend per provider, per day, per ledger task: the form the consoles show.

Reads the shared ledger (results/spend.jsonl, every settle event) and writes
reports/SPEND_RECONCILIATION.md so the owner can hold it against the Anthropic
console (Usage / Cost, by day, UTC) and the OpenRouter activity page (which is
where every "google/..." and "anthropic/..." model id was billed) in a few
minutes. Bare "claude-..." ids went to the Anthropic API directly (batches).

    python scripts/spend_reconciliation.py
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm.budget import CAPS, LEGACY_CAPS, Ledger  # noqa: E402

OUT = ROOT / "reports" / "SPEND_RECONCILIATION.md"


def provider(model: str, event: dict) -> str:
    if event.get("estimated_outside_ledger"):
        return "Anthropic (estimated, outside ledger)"
    if "/" in model:
        return "OpenRouter"
    if model.startswith("claude-"):
        return "Anthropic (direct)"
    if model.startswith("gemini"):
        return "Google (direct)"
    return "other"


def money(x: Decimal) -> str:
    return f"${x:,.2f}"


def main() -> None:
    led = Ledger()
    events = [json.loads(line) for line in led.path.read_text(encoding="utf-8").splitlines()
              if line.strip()]
    settles = [e for e in events if e["event"] == "settle"]
    reserved_on = {e["id"]: e["utc"][:10] for e in events if e["event"] == "reserve"}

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
    by_model = defaultdict(lambda: [Decimal(0), 0])
    for e in settles:
        p = provider(e.get("model") or "", e)
        cost = Decimal(e["cost_usd"])
        by_day[(p, day_of(e))] += cost
        by_task[(p, e["task"])] += cost
        by_model[(p, e.get("model") or "?")][0] += cost
        by_model[(p, e.get("model") or "?")][1] += 1
    summary = led.summary()
    lines = [
        "# Spend reconciliation",
        "",
        f"Built by `python scripts/spend_reconciliation.py` from `{led.path.name}` "
        f"({len(settles):,} settled calls or batches). Dates are UTC, as both consoles show them.",
        "",
        "**How to check in five minutes.** Open the Anthropic console (Usage → Cost, "
        "group by day) and compare it with the *Anthropic (direct)* rows below; open "
        "OpenRouter → Activity and compare with the *OpenRouter* rows. The ledger "
        "records what each response's usage cost at the price recorded in the ledger "
        "(`python -m bima.llm.budget prices`), so small differences from rounding and "
        "batch discounts are expected; a difference of more than a few cents on a day "
        "means a call was not recorded.",
        "",
        "## By provider and day",
        "",
        "| Provider | Day (UTC) | Ledger spend |",
        "|---|---|---|",
    ]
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
    open_total = sum((t.reserved for t in summary.tasks.values()), Decimal(0))
    lines += [
        "",
        "## Notes",
        "",
        f"* Open reservations now: {money(open_total)}. The $0.33 that sat open on the "
        "closed R5 task (8 reservations from the 14 Oct run that died at 01:43) was "
        "closed on 16 Nov at its estimate; it was already counted in R5's total.",
        "* `oct22_trackA_untracked` ($30) is Track A's 22 Oct model ladder, which ran "
        "outside the ledger. It is an estimate from token counts, not a billed figure, "
        "and is the one row the consoles may not match exactly.",
        "* The owner's $200 November budget is the open tasks; October tasks are closed "
        "at what they spent.",
        f"* Ledger total committed: {money(summary.committed)}.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines[:40]))


if __name__ == "__main__":
    main()
