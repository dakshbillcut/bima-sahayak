"""B6 step 3: two model families pre-label every distinct clause text.

    python scripts/run_b6_prelabels.py --limit 40 --label pilot   # parse and agreement check
    python scripts/run_b6_prelabels.py --label full

Claude Haiku 5.5 (effort low) through the Message Batches API, and Gemini
2.5 Flash-Lite through OpenRouter, the same prompt (`bima.models.term_prelabel`),
both charged to ledger task ``B6_termrisk``. Distinct texts (whitespace and
case normalised) are labelled once and mapped back to every clause id.
Rows go to ``runs/b6/<label>/{claude,gemini}.jsonl`` as they arrive; a re-run
skips texts already labelled. Summary: ``results/b6_prelabels_<label>.json``.

    BIMA_DATA_ROOT=<data checkout> python scripts/run_b6_prelabels.py ...
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.llm import LlmResponse  # noqa: E402
from bima.models.term_prelabel import FLAGS, SYSTEM, build_prompt, parse_labels  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
CLAUSES = DATA / "data" / "processed" / "clauses" / "health_clauses.jsonl"
TEXTS = DATA / "data" / "processed" / "clauses" / "distinct_texts.jsonl"
CLAUDE, GEMINI = "claude-haiku-5-5", "google/gemini-2.5-flash-lite"
TASK = "B6_termrisk"


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().lower()


def distinct_texts() -> list[dict]:
    by: dict[str, dict] = {}
    for line in CLAUSES.open(encoding="utf-8"):
        r = json.loads(line)
        tid = hashlib.sha1(norm(r["text"]).encode()).hexdigest()[:16]
        d = by.setdefault(tid, {"text_id": tid, "text": r["text"], "clause_ids": [],
                                "insurers": set(), "doc_types": set()})
        d["clause_ids"].append(r["clause_id"])
        d["insurers"].add(r["insurer"])
        d["doc_types"].add(r["doc_type"])
    out = [{**d, "insurers": sorted(d["insurers"]), "doc_types": sorted(d["doc_types"])}
           for d in by.values()]
    TEXTS.write_text("".join(json.dumps(d, ensure_ascii=False) + "\n" for d in out),
                     encoding="utf-8")
    return out


def done(path: Path) -> set[str]:
    return ({json.loads(x)["text_id"] for x in path.read_text(encoding="utf-8").splitlines()}
            if path.exists() else set())


def row(tid: str, text: str, resp: LlmResponse) -> dict:
    lab = parse_labels(resp.text if resp.ok else "", text)
    return {"text_id": tid, "ok": lab.ok, "flags": lab.flags, "spans": lab.spans,
            "not_a_clause": lab.not_a_clause, "span_misses": lab.span_misses,
            "unknown": lab.unknown, "error": resp.error, "cost": resp.cost_usd,
            "in": resp.prompt_tokens, "out": resp.completion_tokens,
            "raw": (resp.text or "")[:300]}


def run_claude(todo: list[dict], out: Path, ledger: Ledger) -> None:
    path = out / "claude.jsonl"
    have = done(path)
    todo = [t for t in todo if t["text_id"] not in have]
    if not todo:
        return
    state_path = out / "claude_state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    if "id" not in state:
        reqs = [(t["text_id"], ad.params_for(CLAUDE, build_prompt(t["text"]), SYSTEM, 2000, "low"))
                for t in todo]
        chars = sum(len(build_prompt(t["text"])) for t in todo)
        pin, pout = ad.PRICES[CLAUDE]
        est = (chars / 4 * pin + len(reqs) * 1500 * pout) / 1e6 * ad.BATCH_DISCOUNT
        rid = ledger.reserve(TASK, est, model=CLAUDE, track="B",
                             purpose=f"B6 prelabels {out.name}, {len(reqs)} requests")
        state = {"id": ad.submit_batch(reqs), "reservation": rid, "estimate": est}
        state_path.write_text(json.dumps(state), encoding="utf-8")
        print(f"claude: submitted {state['id']} ({len(reqs)} req, est ${est:.2f})", flush=True)
    while (st := ad.batch_status(state["id"]))["processing_status"] != "ended":
        print(f"  claude: {st.get('request_counts')}", flush=True)
        time.sleep(60)
    text_of = {t["text_id"]: t["text"] for t in todo}
    total, rows = 0.0, []
    for line in ad.batch_results(state["id"]):
        res = line["result"]
        resp = (ad.to_response(CLAUDE, res["message"], batch=True) if res["type"] == "succeeded"
                else LlmResponse(text="", model=CLAUDE, error=f"batch {res['type']}"))
        total += resp.cost_usd
        if line["custom_id"] in text_of:
            rows.append(row(line["custom_id"], text_of[line["custom_id"]], resp))
    with path.open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)
    if not state.get("settled"):
        ledger.settle(state["reservation"], total, note=f"batch {state['id']}")
        state.update(settled=True, cost=total)
        state_path.write_text(json.dumps(state), encoding="utf-8")
    print(f"claude: {len(rows)} rows, ${total:.2f}", flush=True)


def run_gemini(todo: list[dict], out: Path) -> None:
    path = out / "gemini.jsonl"
    have = done(path)
    todo = [t for t in todo if t["text_id"] not in have]
    if not todo:
        return
    from bima.llm.ledgered import ledgered_client
    os.environ["BIMA_LEDGER_PURPOSE"] = f"B6 prelabels {out.name} (Gemini)"
    cls = ledgered_client(TASK, track="B")
    with cls(model=GEMINI) as client:
        for i in range(0, len(todo), 400):            # write every 400 so nothing paid is lost
            chunk = todo[i:i + 400]
            resps = client.complete_many([build_prompt(t["text"]) for t in chunk], system=SYSTEM,
                                         max_tokens=500, temperature=0.0, json_mode=True,
                                         workers=8)
            with path.open("a", encoding="utf-8") as fh:
                fh.writelines(json.dumps(row(t["text_id"], t["text"], r)) + "\n"
                              for t, r in zip(chunk, resps, strict=True))
            print(f"gemini: {i + len(chunk)}/{len(todo)}", flush=True)


def kappa(a: list[bool], b: list[bool]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return None if pe == 1 else round((po - pe) / (1 - pe), 4)


def summarise(out: Path) -> dict:
    c = {r["text_id"]: r for r in map(json.loads, (out / "claude.jsonl").read_text("utf-8").splitlines())}
    g = {r["text_id"]: r for r in map(json.loads, (out / "gemini.jsonl").read_text("utf-8").splitlines())}
    both = [t for t in c if t in g and c[t]["ok"] and g[t]["ok"]]
    s = {"texts": {"claude": len(c), "gemini": len(g), "both_parsed": len(both)},
         "parse_ok": {"claude": sum(r["ok"] for r in c.values()),
                      "gemini": sum(r["ok"] for r in g.values())},
         "flag_rate": {m: {f: round(sum(f in r["flags"] for r in d.values()) / max(len(d), 1), 4)
                           for f in FLAGS}
                       for m, d in (("claude", c), ("gemini", g))},
         "kappa": {}, "agree_all_flags": 0, "span_misses": {
             "claude": sum(len(r["span_misses"]) for r in c.values()),
             "gemini": sum(len(r["span_misses"]) for r in g.values())},
         "cost": {"claude": round(sum(r["cost"] for r in c.values()), 4),
                  "gemini": round(sum(r["cost"] for r in g.values()), 4)}}
    for m, d in (("claude", c), ("gemini", g)):
        s["flag_rate"][m]["not_a_clause"] = round(
            sum(r["not_a_clause"] for r in d.values()) / max(len(d), 1), 4)
    for f in FLAGS + ["not_a_clause"]:
        get = (lambda r, f=f: r["not_a_clause"]) if f == "not_a_clause" else (
            lambda r, f=f: f in r["flags"])
        s["kappa"][f] = kappa([get(c[t]) for t in both], [get(g[t]) for t in both])
    s["agree_all_flags"] = sum(set(c[t]["flags"]) == set(g[t]["flags"])
                               and c[t]["not_a_clause"] == g[t]["not_a_clause"] for t in both)
    s["agreement_pattern"] = dict(Counter(
        "agree" if set(c[t]["flags"]) == set(g[t]["flags"]) else "disagree" for t in both))
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--label", required=True)
    a = ap.parse_args()
    texts = distinct_texts()
    texts.sort(key=lambda t: hashlib.sha256(f"b6|{t['text_id']}".encode()).hexdigest())
    todo = texts[:a.limit] if a.limit else texts
    out = ROOT / "runs" / "b6" / a.label
    out.mkdir(parents=True, exist_ok=True)
    print(f"{len(texts)} distinct texts; labelling {len(todo)}", flush=True)
    ledger = Ledger()
    run_claude(todo, out, ledger)
    run_gemini(todo, out)
    s = summarise(out)
    write_json(ROOT / "results" / f"b6_prelabels_{a.label}.json",
               {"models": {"claude": f"{CLAUDE} (effort low, batch)", "gemini": GEMINI},
                "limit": a.limit, **s, "by_insurer_texts": dict(Counter(
                    i for t in todo for i in t["insurers"]))},
               script=__file__, inputs=[CLAUSES])
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
