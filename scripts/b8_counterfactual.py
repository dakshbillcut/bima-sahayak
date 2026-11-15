"""B8 item 4: counterfactual contamination (reports/B8_counterfactual_design.md).

    BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py build     # sample + rewrite + checks
    BIMA_DATA_ROOT=<data> python scripts/b8_counterfactual.py run       # models (ledger: B8_counterfactual)
    python scripts/b8_counterfactual.py analyse

The rewrite is deterministic and uses no model. Rows go to
runs/b8_counterfactual/rows.jsonl as they arrive; a re-run skips what exists.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.llm import anthropic_direct as ad  # noqa: E402
from bima.llm.budget import Ledger  # noqa: E402
from bima.models.entailment_llm import (  # noqa: E402
    LABELS,
    PREMISE_CHARS,
    PROMPT,
    SYSTEM,
    TASK,
    build_shots,
    parse_label,
)
from bima.models.llm import LlmResponse  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT)) / "data" / "processed" / "a3_entailment_v3"
OUT_DIR = ROOT / "data" / "benchmarks" / "b8_counterfactual"
RUNS = ROOT / "runs" / "b8_counterfactual"
SEED = 20261116
N = 200
TASK_CAP = "B8_counterfactual"
GEMINI = "google/gemini-2.5-flash-lite"
ARMS = [("claude-haiku-5-5", "3_shot", 3), ("claude-haiku-4-5", "3_shot", 1), (GEMINI, "zero_shot", 1)]
PER_CALL = {"claude-haiku-5-5": 0.0002, "claude-haiku-4-5": 0.0009}

# ------------------------------------------------------------------ rewrite

PUBLIC = [("New India Assurance", r"(?:The\s+)?New\s+India\s+Assurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
          ("United India Insurance", r"(?:The\s+)?United\s+India\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
          ("National Insurance", r"(?:The\s+)?National\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
          ("Oriental Insurance", r"(?:The\s+)?Oriental\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?")]
PRIVATE = [("Star Health and Allied Insurance", r"Star\s+Health\s+(?:and|&)\s+Allied\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("ICICI Lombard General Insurance", r"ICICI\s+Lombard\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("HDFC ERGO General Insurance", r"HDFC\s+ERGO\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Bajaj Allianz General Insurance", r"Bajaj\s+Allianz\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Reliance General Insurance", r"Reliance\s+General\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Royal Sundaram General Insurance", r"Royal\s+Sundaram\s+(?:Alliance\s+)?(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Tata AIG General Insurance", r"Tata\s+AIG\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("IFFCO Tokio General Insurance", r"IFFCO[\s-]+Tokio\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Cholamandalam MS General Insurance", r"Cholamandalam\s+MS\s+(?:General\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Apollo Munich Health Insurance", r"Apollo\s+Munich\s+(?:Health\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Max Bupa Health Insurance", r"Max\s+Bupa\s+(?:Health\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("Future Generali India Insurance", r"Future\s+Generali\s+(?:India\s+)?Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?"),
           ("SBI General Insurance", r"SBI\s+General\s+Insurance\s+Co(?:mpany)?\.?\s*(?:Ltd\.?|Limited)?")]
INSURERS = [(name, re.compile(rx, re.I), kind) for kind, group in (("public", PUBLIC), ("private", PRIVATE))
            for name, rx in group]
HONORIFIC = re.compile(r"\b(Mr|Mrs|Ms|Miss|Smt|Shri|Sri|Kum|Dr)\.?\s+((?:[A-Z][a-z]+\.?\s?){1,3})")
MALE = ["Rakesh Iyer", "Arvind Kulkarni", "Prakash Rao", "Sanjay Bhatt", "Vinod Saxena", "Mohan Reddy",
        "Suresh Pandey", "Ramesh Gupta", "Ajay Sinha", "Dinesh Patil", "Harish Menon", "Kiran Shetty"]
FEMALE = ["Sunita Menon", "Meena Joshi", "Kavita Nair", "Rekha Pillai", "Anjali Desai", "Geeta Chauhan",
          "Lata Hegde", "Neha Bansal", "Usha Kamath", "Pooja Verma", "Asha Kulkarni", "Rita Sharma"]
MALE_TITLES = {"mr", "shri", "sri"}
FEMALE_TITLES = {"mrs", "ms", "miss", "smt", "kum"}
POLICY_NO = re.compile(r"((?:policy|certificate)\s+(?:no|number)\.?\s*:?\s*)([0-9][0-9A-Z/\-]{5,})", re.I)
CASE_NO = re.compile(r"((?:Case|Complaint|Award)\s*No\.?\s*:?\s*)([A-Z0-9][A-Z0-9/\-.]{3,})", re.I)
DATE_NUM = re.compile(r"\b(\d{1,2})([-./])(\d{1,2})\2(\d{4}|\d{2})\b")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DATE_TXT = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?,?\s+(\d{4})\b")
AMOUNT = re.compile(r"((?:Rs\.?|INR|₹)\s*)(\d[\d,]*(?:\.\d+)?)")
EVIDENCE = ["waiting period", "pre-existing", "sub-limit", "repudiat", "allowed", "dismissed"]


def _inr(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def rewrite(text: str, rng: random.Random) -> tuple[str, dict]:
    info = {"names": {}, "insurers": {}, "dates": 0, "amounts": 0, "cases": 0}
    # insurer: one replacement of the same kind, never an insurer already in
    # the text; all found on the original text first, replaced in one pass,
    # so an inserted name is never rewritten again.
    present = [(name, kind) for name, rx, kind in INSURERS if rx.search(text)]
    taken = {n for n, _ in present}
    for name, kind in present:
        pool = [n for n, _, k in INSURERS if k == kind and n not in taken]
        if not pool:  # every insurer of that kind is already named in the award
            pool = [n for n, _, _ in INSURERS if n not in taken]
            info.setdefault("insurer_kind_changed", []).append(name)
        new = rng.choice(pool)
        taken.add(new)
        info["insurers"][name] = new
    if present:
        combined = re.compile("|".join(f"(?P<i{i}>{INSURERS[i][1].pattern})"
                                       for i in range(len(INSURERS))
                                       if INSURERS[i][0] in info["insurers"]), re.I)

        def swap(m):
            i = int(m.lastgroup[1:])
            return info["insurers"][INSURERS[i][0]] + " Co. Ltd."
        text = combined.sub(swap, text)
    # people
    tokens_seen: dict[str, str] = {}
    for m in list(HONORIFIC.finditer(text)):
        old = m.group(2).strip()
        if old in info["names"]:
            continue
        title = m.group(1).lower()
        names = MALE if title in MALE_TITLES else FEMALE if title in FEMALE_TITLES else MALE + FEMALE
        new = rng.choice([n for n in names if n not in info["names"].values()])
        info["names"][old] = new
        for o_tok, n_tok in zip(old.replace(".", "").split(), (new.split() * 3)[: len(old.split())],
                                strict=True):
            if len(o_tok) >= 3:
                tokens_seen[o_tok] = n_tok
    for old, new in info["names"].items():
        text = text.replace(old, new)
    for o_tok, n_tok in tokens_seen.items():
        text = re.sub(rf"\b{re.escape(o_tok)}\b", n_tok, text)
    info["name_tokens"] = sorted(tokens_seen)
    # case numbers: same shape, digits replaced
    def case(m):
        info["cases"] += 1
        return m.group(1) + re.sub(r"\d", lambda _: str(rng.randrange(10)), m.group(2))
    text = CASE_NO.sub(case, text)

    def policy(m):
        info["policy_numbers"] = info.get("policy_numbers", 0) + 1
        return m.group(1) + re.sub(r"\d", lambda _: str(rng.randrange(10)), m.group(2))
    text = POLICY_NO.sub(policy, text)
    # dates: one shift per award
    shift = timedelta(days=rng.choice([d for d in range(-700, 701) if abs(d) >= 30]))

    def num_date(m):
        d, sep, mo, y = int(m.group(1)), m.group(2), int(m.group(3)), m.group(4)
        year = int(y) if len(y) == 4 else 2000 + int(y)
        try:
            nd = date(year, mo, d) + shift
        except ValueError:
            return m.group(0)
        info["dates"] += 1
        ys = str(nd.year) if len(y) == 4 else f"{nd.year % 100:02d}"
        return f"{nd.day:02d}{sep}{nd.month:02d}{sep}{ys}"

    def txt_date(m):
        try:
            nd = date(int(m.group(3)), MONTHS.index(m.group(2).lower()[:3]) + 1, int(m.group(1))) + shift
        except ValueError:
            return m.group(0)
        info["dates"] += 1
        return f"{nd.day} {nd.strftime('%B')} {nd.year}"
    text = DATE_NUM.sub(num_date, text)
    text = DATE_TXT.sub(txt_date, text)
    # amounts: one factor per award
    factor = rng.choice([x / 100 for x in range(80, 126) if x != 100])

    def amount(m):
        raw = m.group(2).replace(",", "")
        try:
            v = float(raw)
        except ValueError:
            return m.group(0)
        info["amounts"] += 1
        return m.group(1) + _inr(round(v * factor))
    text = AMOUNT.sub(amount, text)
    info.update(shift_days=shift.days, factor=factor)
    return text, info


def checks(orig: dict, new_premise: str, info: dict) -> list[str]:
    bad = []
    for old in info["names"]:
        if old in new_premise:
            bad.append(f"name left: {old}")
    for tok in info["name_tokens"]:
        if re.search(rf"\b{re.escape(tok)}\b", new_premise):
            bad.append(f"name token left: {tok}")
    for name, rx, _ in INSURERS:
        if name in info["insurers"] and rx.search(new_premise):
            bad.append(f"insurer left: {name}")
    for m in CASE_NO.finditer(orig["premise"]):
        if m.group(2) in new_premise:
            bad.append("case number left")
    for m in POLICY_NO.finditer(orig["premise"]):
        if m.group(2) in new_premise:
            bad.append("policy number left")
    low_o, low_n = orig["premise"].lower(), new_premise.lower()
    for w in EVIDENCE:
        if low_o.count(w) != low_n.count(w):
            bad.append(f"evidence word count changed: {w}")
    return bad


def build() -> None:
    test = [json.loads(x) for x in (DATA / "test.jsonl").open(encoding="utf-8")]
    eligible = [r for r in test if HONORIFIC.search(r["premise"][:PREMISE_CHARS])
                and any(rx.search(r["premise"][:PREMISE_CHARS]) for _, rx, _ in INSURERS)]
    rng = random.Random(SEED)
    by_label = defaultdict(list)
    for r in eligible:
        by_label[r["label"]].append(r)
    pool_share = Counter(r["label"] for r in test)
    want = {lab: round(N * pool_share[lab] / len(test)) for lab in pool_share}
    while sum(want.values()) != N:
        biggest = max(want, key=want.get)
        want[biggest] += 1 if sum(want.values()) < N else -1
    sample = []
    for lab, k in sorted(want.items()):
        sample += rng.sample(by_label[lab], min(k, len(by_label[lab])))
    award_maps: dict[str, random.Random] = {}
    pairs, dropped = [], Counter()
    for r in sample:
        arng = award_maps.setdefault(r["award_id"], random.Random(f"{SEED}-{r['award_id']}"))
        state = arng.getstate()
        new_premise, info = rewrite(r["premise"], arng)
        arng.setstate(state)            # every example of an award gets the same mapping
        problems = checks(r, new_premise, info)
        if not (info["names"] or info["insurers"]):
            problems.append("nothing rewritten")
        if problems:
            dropped[problems[0].split(":")[0]] += 1
            continue
        pairs.append({"example_id": r["example_id"], "award_id": r["award_id"], "label": r["label"],
                      "hypothesis": r["hypothesis"], "original": r["premise"], "rewritten": new_premise,
                      "rewrite": {k: v for k, v in info.items() if k != "name_tokens"}})
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n"
    (OUT_DIR / "pairs.jsonl").write_text(text, encoding="utf-8", newline="\n")
    out = {"pool": len(test), "eligible": len(eligible), "sampled": len(sample), "kept": len(pairs),
           "dropped_by_check": dict(dropped), "labels": dict(Counter(p["label"] for p in pairs)),
           "awards": len({p["award_id"] for p in pairs}),
           "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    write_json(ROOT / "results" / "b8_counterfactual_build.json", out, script=__file__,
               inputs=[DATA / "test.jsonl"])
    print(json.dumps(out, indent=1))


# ------------------------------------------------------------------ run


def _prompts(pairs, shots, arm):
    block = shots if arm == "3_shot" else ""
    for p in pairs:
        for version in ("original", "rewritten"):
            yield version, p, PROMPT.format(task=TASK, shots=block, premise=p[version][:PREMISE_CHARS],
                                            hypothesis=p["hypothesis"])


def _have():
    f = RUNS / "rows.jsonl"
    return ({(r["model"], r["run"], r["version"], r["example_id"])
             for r in map(json.loads, f.read_text(encoding="utf-8").splitlines())} if f.exists() else set())


def _write(rows):
    RUNS.mkdir(parents=True, exist_ok=True)
    with (RUNS / "rows.jsonl").open("a", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r) + "\n" for r in rows)


def _row(model, arm, run, version, p, resp: LlmResponse):
    label = parse_label(resp.text) if resp.ok else None
    return {"model": model, "arm": arm, "run": run, "version": version, "example_id": p["example_id"],
            "award_id": p["award_id"], "gold": p["label"], "pred": label if label in LABELS else None,
            "error": resp.error, "cost": resp.cost_usd}


def run() -> None:
    pairs = [json.loads(x) for x in (OUT_DIR / "pairs.jsonl").open(encoding="utf-8")]
    train = [json.loads(x) for x in (DATA / "train.jsonl").open(encoding="utf-8")]
    shots = build_shots(train, 3)
    ledger = Ledger()
    for model, arm, runs in ARMS:
        done = _have()
        if model == GEMINI:
            from bima.llm.ledgered import ledgered_client
            os.environ["BIMA_LEDGER_PURPOSE"] = "B8 counterfactual (Gemini)"
            jobs = [(v, p, q) for v, p, q in _prompts(pairs, shots, arm)
                    if (model, 0, v, p["example_id"]) not in done]
            if jobs:
                with ledgered_client(TASK_CAP, track="B")(model=model) as client:
                    resps = client.complete_many([q for *_, q in jobs], system=SYSTEM, max_tokens=50,
                                                 temperature=0.0, workers=8)
                _write([_row(model, arm, 0, v, p, r) for (v, p, _), r in zip(jobs, resps, strict=True)])
            print(f"{model}: done", flush=True)
            continue
        state_f = RUNS / f"state_{model}.json"
        state = json.loads(state_f.read_text(encoding="utf-8")) if state_f.exists() else {}
        reqs = [(f"{k}--{v}--{p['example_id']}", ad.params_for(model, q, SYSTEM))
                for v, p, q in _prompts(pairs, shots, arm) for k in range(runs)
                if (model, k, v, p["example_id"]) not in done]
        if not reqs and not state.get("id"):
            continue
        if "id" not in state:
            est = len(reqs) * PER_CALL[model] * 1.5
            rid = ledger.reserve(TASK_CAP, est, model=model, track="B",
                                 purpose=f"B8 counterfactual, {len(reqs)} requests")
            try:
                state = {"id": ad.submit_batch(reqs), "reservation": rid, "estimate": est}
            except Exception:
                ledger.cancel(rid, note="batch submission failed before sending")
                raise
            RUNS.mkdir(parents=True, exist_ok=True)
            state_f.write_text(json.dumps(state), encoding="utf-8")
            print(f"{model}: submitted {state['id']} ({len(reqs)}, est ${est:.2f})", flush=True)
        while ad.batch_status(state["id"])["processing_status"] != "ended":
            time.sleep(60)
        by = {p["example_id"]: p for p in pairs}
        rows, total = [], 0.0
        for line in ad.batch_results(state["id"]):
            k, v, eid = line["custom_id"].split("--", 2)
            res = line["result"]
            resp = (ad.to_response(model, res["message"], batch=True) if res["type"] == "succeeded"
                    else LlmResponse(text="", model=model, error=f"batch {res['type']}"))
            total += resp.cost_usd
            rows.append(_row(model, arm, int(k), v, by[eid], resp))
        if not state.get("collected"):
            _write(rows)
            ledger.settle(state["reservation"], total, note=f"batch {state['id']}")
            state.update(collected=True, cost=total)
            state_f.write_text(json.dumps(state), encoding="utf-8")
        print(f"{model}: {len(rows)} rows, ${total:.2f}", flush=True)


# ------------------------------------------------------------------ analyse


def analyse() -> None:
    import numpy as np
    from scipy.stats import binomtest
    rows = [json.loads(x) for x in (RUNS / "rows.jsonl").open(encoding="utf-8")]
    out = {"design": "reports/B8_counterfactual_design.md", "models": {}}
    pvals = {}
    for model in sorted({r["model"] for r in rows}):
        rs = [r for r in rows if r["model"] == model]
        acc = defaultdict(lambda: {"original": [], "rewritten": []})
        award = {}
        for r in rs:
            acc[r["example_id"]][r["version"]].append(r["pred"] == r["gold"])
            award[r["example_id"]] = r["award_id"]
        ids = sorted(e for e, v in acc.items() if v["original"] and v["rewritten"])
        o = np.array([np.mean(acc[e]["original"]) for e in ids])
        w = np.array([np.mean(acc[e]["rewritten"]) for e in ids])
        diff = o - w
        awards = sorted({award[e] for e in ids})
        idx = defaultdict(list)
        for i, e in enumerate(ids):
            idx[award[e]].append(i)
        rng = np.random.default_rng(SEED)
        boot = []
        for _ in range(10_000):
            pick = rng.choice(len(awards), len(awards))
            sel = [i for a in pick for i in idx[awards[a]]]
            boot.append(diff[sel].mean())
        r0 = {(r["example_id"], r["version"]): r["pred"] == r["gold"] for r in rs if r["run"] == 0}
        b = sum(r0.get((e, "original"), False) and not r0.get((e, "rewritten"), False) for e in ids)
        c = sum(r0.get((e, "rewritten"), False) and not r0.get((e, "original"), False) for e in ids)
        p = binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
        pvals[model] = p
        out["models"][model] = {
            "n_pairs": len(ids), "awards": len(awards), "runs": len({r["run"] for r in rs}),
            "acc_original": round(float(o.mean()), 4), "acc_rewritten": round(float(w.mean()), 4),
            "diff_original_minus_rewritten": round(float(diff.mean()), 4),
            "ci95_award_cluster": [round(float(np.percentile(boot, 2.5)), 4),
                                   round(float(np.percentile(boot, 97.5)), 4)],
            "mcnemar_run0": {"orig_only_right": b, "rewritten_only_right": c, "p_exact": round(p, 4)},
            "cost": round(sum(r["cost"] or 0 for r in rs), 4)}
    order = sorted(pvals, key=pvals.get)
    m = len(order)
    adj, prev = {}, 1.0
    for rank in range(m, 0, -1):
        model = order[rank - 1]
        prev = min(prev, pvals[model] * m / rank)
        adj[model] = prev
    for model, v in out["models"].items():
        v["p_bh"] = round(adj[model], 4)
        v["significant_bh"] = bool(adj[model] < 0.05)
    write_json(ROOT / "results" / "b8_counterfactual.json", out, script=__file__,
               inputs=[OUT_DIR / "pairs.jsonl", RUNS / "rows.jsonl"])
    print(json.dumps(out, indent=1))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("build", "run", "analyse"))
    {"build": build, "run": run, "analyse": analyse}[ap.parse_args().step]()


if __name__ == "__main__":
    main()
