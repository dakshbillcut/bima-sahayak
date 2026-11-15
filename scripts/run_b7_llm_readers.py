"""B7 LLM readers (reports/B7_design.md, amendment 2: arms and prompt fixed before any call).

Writes rows in the same form as ``run_b7_readers.py`` (``runs/b7/<arm>.rows.jsonl``:
case, quality, lines, reconciliation_status, seconds), so
``run_b7_readers.py --summarise`` scores every arm the same way.

    BIMA_DATA_ROOT=<data> python scripts/run_b7_llm_readers.py --arm vision_haiku55
    BIMA_DATA_ROOT=<data> python scripts/run_b7_llm_readers.py --arm ocr_llm_flashlite

Claude arms go through Message Batches (images in chunks of 50); Gemini arms
through OpenRouter at temperature 0. Every call is reserved on the ledger task
``B7_readers`` first; a refusal stops the run.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.bills.lines import classify_head  # noqa: E402
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.llm import LlmResponse  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CASES = ROOT / "data" / "benchmarks" / "b7" / "cases.json"
IMAGES = DATA / "data" / "processed" / "b7" / "images"
RUNS = ROOT / "runs" / "b7"
TASK = "B7_readers"
QUALITIES = ("clean", "scan", "poor")
FLASHLITE = "google/gemini-2.5-flash-lite"
ARMS = {
    "ocr_llm_haiku55": ("claude-haiku-5-5", "ocr", QUALITIES),
    "ocr_llm_flashlite": (FLASHLITE, "ocr", QUALITIES),
    "vision_haiku55": ("claude-haiku-5-5", "vision", QUALITIES),
    "vision_flashlite": (FLASHLITE, "vision", QUALITIES),
    "vision_sonnet55": ("claude-sonnet-5-5", "vision", ("poor",)),
}
#: Per call, batch, from measured B2/B8 rates with room for a page image and a
#: 25-line reply; the reservation is 1.5 x this.
PER_CALL = {"claude-haiku-5-5": 0.0012, "claude-sonnet-5-5": 0.02}
PROMPT = (
    "You are reading a hospital bill. List every charge line on it, in order. For each line "
    "give the description exactly as printed and the amount in rupees as a number. Do not "
    "include subtotals, totals, taxes shown as totals, advances, deposits or discounts as "
    "lines. Also give the bill's printed grand total. Reply with JSON only, in this form:\n"
    '{"lines": [{"description": "...", "amount": 1234.50}], "total": 56789.00}\n'
    "If a value cannot be read, leave the line out rather than guess.")


def parse_reply(text: str) -> tuple[list[dict], Decimal | None, str]:
    """Lines and total from a model's reply; ([], None, why) when it is not usable JSON."""
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return [], None, "no JSON object in the reply"
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        return [], None, f"invalid JSON ({exc.msg})"
    lines = []
    for it in obj.get("lines") or []:
        try:
            amount = Decimal(str(it.get("amount")).replace(",", ""))
        except (InvalidOperation, AttributeError):
            continue
        desc = str(it.get("description") or "").strip()
        if desc and amount > 0:
            lines.append({"description": desc, "head": classify_head(desc), "amount": float(amount),
                          "qty": None, "rate": None})
    try:
        total = Decimal(str(obj.get("total")).replace(",", "")) if obj.get("total") is not None else None
    except InvalidOperation:
        total = None
    return lines, total, ""


def reconciliation(lines: list[dict], total: Decimal | None) -> str:
    if total is None:
        return "no_total"
    s = sum((Decimal(str(x["amount"])) for x in lines), Decimal(0))
    return "ok" if abs(s - total) <= 1 else "mismatch"


def jobs(arm: str) -> list[dict]:
    model, kind, qualities = ARMS[arm]
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    ocr = {}
    if kind == "ocr":
        for line in (RUNS / "ocr_rules.rows.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if "text" in r:
                ocr[(r["case"], r["quality"])] = r["text"]
    out = []
    for c in cases:
        for q in qualities:
            job = {"case": c["claim_id"], "quality": q, "stratum": c["stratum"]}
            if kind == "ocr":
                if (c["claim_id"], q) not in ocr:
                    continue
                job["text"] = ocr[(c["claim_id"], q)]
            else:
                job["image"] = IMAGES / c["images"][q]["file"]
            out.append(job)
    return out


def done(arm: str) -> set[tuple[str, str]]:
    f = RUNS / f"{arm}.rows.jsonl"
    return ({(r["case"], r["quality"]) for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())}
            if f.exists() else set())


def write(arm: str, rows: list[dict]) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    with (RUNS / f"{arm}.rows.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)


def row_for(arm: str, job: dict, resp: LlmResponse, seconds: float) -> dict:
    lines, total, why = parse_reply(resp.text) if resp.ok else ([], None, resp.error or "error")
    return {"case": job["case"], "arm": arm, "quality": job["quality"], "stratum": job["stratum"],
            "lines": lines, "total_read": float(total) if total is not None else None,
            "reconciliation_status": reconciliation(lines, total) if lines else "unread",
            "parse_problem": why, "seconds": round(seconds, 2), "cost": resp.cost_usd,
            "out_tokens": resp.completion_tokens}


def claude_content(job: dict) -> list[dict]:
    if "image" in job:
        data = base64.b64encode(job["image"].read_bytes()).decode()
        return [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
                {"type": "text", "text": PROMPT}]
    return [{"type": "text", "text": PROMPT + "\n\nBill text (from OCR):\n" + job["text"]}]


def run_claude(arm: str, model: str, todo: list[dict], ledger: Ledger) -> None:
    for start in range(0, len(todo), 50):
        chunk = todo[start:start + 50]
        reqs = []
        for i, job in enumerate(chunk):
            body = ad.params_for(model, PROMPT, None, max_tokens=8000)
            body["messages"][0]["content"] = claude_content(job)
            reqs.append((f"j{start + i}", body))
        est = len(reqs) * PER_CALL[model] * 1.5
        rid = ledger.reserve(TASK, est, model=model, track="B", purpose=f"B7 {arm}, {len(reqs)} readings")
        try:
            bid = ad.submit_batch(reqs)
        except Exception:
            ledger.cancel(rid, note="batch submission failed before sending")
            raise
        t0 = time.time()
        while ad.batch_status(bid)["processing_status"] != "ended":
            time.sleep(30)
        per = (time.time() - t0) / max(len(chunk), 1)
        by = {f"j{start + i}": job for i, job in enumerate(chunk)}
        rows, total = [], 0.0
        for line in ad.batch_results(bid):
            res = line["result"]
            resp = (ad.to_response(model, res["message"], batch=True) if res["type"] == "succeeded"
                    else LlmResponse(text="", model=model, error=f"batch {res['type']}"))
            total += resp.cost_usd
            rows.append(row_for(arm, by[line["custom_id"]], resp, per))
        write(arm, rows)
        ledger.settle(rid, total, note=f"batch {bid}")
        print(f"{arm}: {start + len(chunk)}/{len(todo)}  ${total:.3f} this chunk", flush=True)


def run_openrouter(arm: str, model: str, todo: list[dict]) -> None:
    from bima.llm.ledgered import ledgered_client
    os.environ["BIMA_LEDGER_PURPOSE"] = f"B7 {arm}"
    with ledgered_client(TASK, track="B")(model=model) as client:
        for start in range(0, len(todo), 40):
            chunk = todo[start:start + 40]
            prompts = []
            for job in chunk:
                if "image" in job:
                    uri = "data:image/png;base64," + base64.b64encode(job["image"].read_bytes()).decode()
                    prompts.append([{"type": "text", "text": PROMPT},
                                    {"type": "image_url", "image_url": {"url": uri}}])
                else:
                    prompts.append(PROMPT + "\n\nBill text (from OCR):\n" + job["text"])
            t0 = time.time()
            resps = client.complete_many(prompts, max_tokens=4000, temperature=0.0, workers=4)
            per = (time.time() - t0) / max(len(chunk), 1)
            write(arm, [row_for(arm, j, r, per) for j, r in zip(chunk, resps, strict=True)])
            print(f"{arm}: {start + len(chunk)}/{len(todo)}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=sorted(ARMS), required=True)
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    model, _, _ = ARMS[a.arm]
    seen = done(a.arm)
    todo = [j for j in jobs(a.arm) if (j["case"], j["quality"]) not in seen]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{a.arm}: {len(seen)} done, {len(todo)} to do", flush=True)
    if model.startswith("claude-"):
        run_claude(a.arm, model, todo, Ledger())
    else:
        run_openrouter(a.arm, model, todo)


if __name__ == "__main__":
    main()
