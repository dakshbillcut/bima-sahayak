"""Two readings the v3 pre-registration promised beside the decision (reports/A1_v3_prereg.md
section 5) that score_v3 did not write: member slot accuracy by how the sex was stated
(the dialogue file's generator field), and, on the 75 complete typed scenarios, how many
replies state the engine's figure (a1_step5_scoring.scenario_engine_correct). Offline, from
the stored rows; not the decision. Writes results/a1_v3_beside.json."""
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import a1_step5_scoring as sc  # noqa: E402
from bima.runprov import write_json  # noqa: E402

BENCH, RUNS = ROOT / "data/benchmarks/a1_v3", ROOT / "runs/a1_v3"
ARMS = ("template", "claude-haiku-5-5")


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def by_sex_statement(arm):
    d = json.loads((BENCH / "a1_dialogues.json").read_text(encoding="utf-8"))["dialogues"]
    last = {}
    for r in rows(RUNS / arm / "dialogues.jsonl"):
        if r["turn"] >= last.get(r["dialogue"], {}).get("turn", -1):
            last[r["dialogue"]] = r
    tally = defaultdict(lambda: [0, 0])
    for x in d:
        got = list(((last.get(x["id"]) or {}).get("profile") or {}).get("members", {}).get("value") or [])
        pairs = list(zip(x["expected"]["members"], x["generator"]["sex_stated_by"], strict=True))
        for want, how in sorted(pairs, key=lambda p: p[0].get("sex") is None):
            i = next((j for j, g in enumerate(got) if g.get("age") == want["age"]
                      and (want.get("sex") is None or g.get("sex") == want["sex"])), None)
            key = how or "not stated"
            tally[key][1] += 1
            if i is not None:
                tally[key][0] += 1
                got.pop(i)
    return {k: {"k": a, "n": n, "rate": round(a / n, 4)} for k, (a, n) in sorted(tally.items())}


def engine_figure_stated(arm):
    items = {x["id"]: x for x in json.loads((BENCH / "a1_explainer_questions.json")
                                            .read_text(encoding="utf-8"))["items"]
             if x.get("complete") is True}
    k = n = 0
    for s in ([1] if arm == "template" else [1, 2, 3]):
        for r in rows(RUNS / arm / f"explainer_s{s}.jsonl"):
            x = items.get(r["item"])
            if x is None:
                continue
            n += 1
            k += sc.scenario_engine_correct(r["text"], x["question"], x["scenario"]["engine"])
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None,
            "note": "engine figure stated, every amount in the question or the engine's figures "
                    "(nothing allowed from tool output, so stricter than P7)"}


out = {"synthetic": True, "prereg": "reports/A1_v3_prereg.md section 5 (reported beside)",
       "member_match_by_how_sex_was_stated": {a: by_sex_statement(a) for a in ARMS},
       "complete_scenarios_engine_figure_stated": {a: engine_figure_stated(a) for a in ARMS}}
write_json(ROOT / "results/a1_v3_beside.json", out, script=__file__,
           inputs=sorted(BENCH.glob("a1_*.json")))
print(json.dumps(out, indent=1))
