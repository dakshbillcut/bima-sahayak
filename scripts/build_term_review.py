"""B6 step 4: the human gold set and its labelling page, tools/term_review/.

300 distinct clause texts, stratified by pre-label agreement and insurer,
seed 20261115: 100 where both model families flagged something and agree,
100 where both say clear, 100 where they disagree; within each stratum,
insurers in proportion to the pool. Texts both models call not_a_clause are
left out. The 300 are split 100 dev / 200 test (stratified), and neither is
ever used for training: ``gold_sample.json`` lists their ids, and the
classifier's training builder drops them and every near-duplicate of them.

The page shows one clause at a time with its source (insurer, document type,
page), checkboxes for the five flags and not_a_clause, a box for the words
that earn each flag, and a note. It saves progress in the browser and
exports ``term_labels_<name>.csv``. **Pre-labels are not shown** (blind).

    BIMA_DATA_ROOT=<data checkout> python scripts/build_term_review.py
"""
from __future__ import annotations

import json
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.parsing.clauses import doc_sources, source_of  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
TEXTS = DATA / "data" / "processed" / "clauses" / "distinct_texts.jsonl"
CLAUSES = DATA / "data" / "processed" / "clauses" / "health_clauses.jsonl"
RUNS = ROOT / "runs" / "b6" / "full"
OUT = ROOT / "tools" / "term_review"
SEED, PER_STRATUM = 20261115, 100


def load(path: Path) -> dict[str, dict]:
    return {r["text_id"]: r for r in map(json.loads, path.read_text("utf-8").splitlines())}


def main() -> None:
    texts = load(TEXTS)
    sources = doc_sources(map(json.loads, CLAUSES.open(encoding="utf-8")))
    c, g = load(RUNS / "claude.jsonl"), load(RUNS / "gemini.jsonl")
    strata: dict[str, list] = defaultdict(list)
    for tid, t in texts.items():
        if tid not in c or tid not in g or not (c[tid]["ok"] and g[tid]["ok"]):
            continue
        if c[tid]["not_a_clause"] and g[tid]["not_a_clause"]:
            continue
        same = set(c[tid]["flags"]) == set(g[tid]["flags"])
        key = ("agree_flagged" if same and c[tid]["flags"] else
               "agree_clear" if same else "disagree")
        strata[key].append(t)
    rng = random.Random(SEED)
    sample = []
    for key in ("agree_flagged", "agree_clear", "disagree"):
        pool = sorted(strata[key], key=lambda t: t["text_id"])
        by_ins: dict[str, list] = defaultdict(list)
        for t in pool:
            # The stratum key is the alphabetically first insurer printing the text: frozen,
            # because the committed sample was drawn with it. It is not the clause's insurer.
            by_ins[t["insurers"][0]].append(t)
        quota = {i: round(PER_STRATUM * len(v) / len(pool)) for i, v in by_ins.items()}
        while sum(quota.values()) != PER_STRATUM:          # fix rounding
            big = max(quota, key=lambda i: len(by_ins[i]))
            quota[big] += 1 if sum(quota.values()) < PER_STRATUM else -1
        picked = []
        for i in sorted(by_ins):
            picked += rng.sample(by_ins[i], min(quota[i], len(by_ins[i])))
        rng.shuffle(picked)
        for n, t in enumerate(picked):
            src = source_of(t, sources)    # insurer and doc type of clause_ids[0]'s own document
            sample.append({"text_id": t["text_id"], "stratum": key,
                           "split": "dev" if n % 3 == 0 else "test",
                           "insurer": src["insurer"], "doc_type": src["doc_type"],
                           "clause_id": src["clause_id"], "text": t["text"]})
    rng.shuffle(sample)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "gold_sample.json").write_bytes(json.dumps(
        {"seed": SEED, "strata": {k: len(v) for k, v in strata.items()},
         "items": [{k: v for k, v in s.items() if k != "text"} for s in sample]},
        indent=1).encode("utf-8"))
    items = [{"id": s["text_id"], "src": f"{s['insurer']} · {s['doc_type']} · {s['clause_id']}",
              "text": s["text"]} for s in sample]
    page = PAGE.replace("__ITEMS__", json.dumps(items, ensure_ascii=False)) \
               .replace("__FLAGS__", json.dumps(FLAGS))
    (OUT / "index.html").write_bytes(page.encode("utf-8"))
    print(f"{len(sample)} clauses; pools: { {k: len(v) for k, v in strata.items()} }")


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Clause labelling</title>
<style>
:root { --fg:#1b1b1b; --bg:#fafaf8; --card:#fff; --muted:#5f5f5f; --line:#d4d4d0; --accent:#1f5fbf; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --fg:#ececec; --bg:#141414; --card:#1d1d1d; --muted:#a6a6a6; --line:#3a3a3a; --accent:#7aa7ff; } }
body { margin:0; font:15px/1.5 system-ui, sans-serif; color:var(--fg); background:var(--bg); }
main { max-width: 860px; margin: 0 auto; padding: 16px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:16px; margin:12px 0; }
.clause { white-space:pre-wrap; font: 14px/1.55 Georgia, serif; }
.src { color:var(--muted); font-size:13px; }
label.flag { display:block; margin:6px 0; }
input[type=text], textarea { width:100%; box-sizing:border-box; padding:6px; background:var(--bg);
  color:var(--fg); border:1px solid var(--line); border-radius:4px; }
button { padding:8px 14px; border-radius:6px; border:1px solid var(--line); background:var(--card); color:var(--fg); cursor:pointer; }
button.primary { background:var(--accent); color:#fff; border-color:var(--accent); }
.row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
.bar { height:6px; background:var(--line); border-radius:3px; overflow:hidden; }
.bar > div { height:100%; background:var(--accent); }
small { color:var(--muted); }
</style></head><body><main>
<h1>Clause labelling: dicey terms in health policies</h1>
<div class="card" id="intro">
<p>For each clause, tick <b>every</b> flag that applies (none = clear) and copy the words that earn it.
Guideline: <code>docs/TERM_LABELS.md</code> (read it first; about 10 minutes). Work alone; do not discuss
clauses with the other labeller until both files are handed in.</p>
<p><b>Time:</b> about 30 to 40 seconds a clause, so 2.5 to 3.5 hours for all 300. Progress saves in this
browser; you can stop and resume.</p>
<div class="row"><label>Your name: <input id="who" type="text" style="width:180px"></label>
<button class="primary" onclick="start()">Start / resume</button></div>
</div>
<div id="work" hidden>
  <div class="row"><span id="pos"></span><div class="bar" style="flex:1"><div id="prog"></div></div></div>
  <div class="card"><div class="src" id="src"></div><div class="clause" id="text"></div></div>
  <div class="card" id="flags"></div>
  <div class="card"><label>Note (optional)<textarea id="note" rows="2"></textarea></label></div>
  <div class="row"><button onclick="move(-1)">Back</button><button class="primary" onclick="move(1)">Save and next</button>
  <button onclick="exportCsv()">Export CSV</button><small id="saved"></small></div>
</div>
</main>
<script>
const ITEMS = __ITEMS__;
const FLAGS = __FLAGS__.concat(["not_a_clause"]);
const HELP = {ambiguous:"two reasonable readings, different outcomes", discretionary:"insurer's opinion/discretion decides, no criterion",
 undefined_term:"deciding term undefined, circular, or an open standard", conflicting:"contradicts another clause, no stated winner",
 hidden_limitation:"cap/exclusion/condition outside where readers look", not_a_clause:"table/list residue or unreadable"};
let who = "", i = 0, store = {};
function key() { return "term_review::" + who; }
function load() { try { store = JSON.parse(localStorage.getItem(key()) || "{}"); } catch (e) { store = {}; } }
function persist() { try { localStorage.setItem(key(), JSON.stringify(store)); document.getElementById("saved").textContent = "saved"; } catch (e) { document.getElementById("saved").textContent = "not saved: export often"; } }
function start() { who = document.getElementById("who").value.trim(); if (!who) { alert("Enter your name"); return; }
  load(); i = Math.min(Object.keys(store).length, ITEMS.length - 1); document.getElementById("intro").hidden = true;
  document.getElementById("work").hidden = false; show(); }
function show() { const it = ITEMS[i], s = store[it.id] || {flags:{}, spans:{}, note:""};
  document.getElementById("pos").textContent = `${i + 1} / ${ITEMS.length}`;
  document.getElementById("prog").style.width = (100 * Object.keys(store).length / ITEMS.length) + "%";
  document.getElementById("src").textContent = it.src; document.getElementById("text").textContent = it.text;
  document.getElementById("note").value = s.note || "";
  const box = document.getElementById("flags"); box.innerHTML = "";
  for (const f of FLAGS) { const d = document.createElement("div");
    d.innerHTML = `<label class="flag"><input type="checkbox" data-f="${f}"> <b>${f}</b> <small>${HELP[f]}</small></label>` +
      (f === "not_a_clause" ? "" : `<input type="text" data-s="${f}" placeholder="words that earn it (copy from the clause)">`);
    box.appendChild(d); }
  box.querySelectorAll("input[data-f]").forEach(cb => cb.checked = !!s.flags[cb.dataset.f]);
  box.querySelectorAll("input[data-s]").forEach(t => t.value = s.spans[t.dataset.s] || ""); }
function capture() { const it = ITEMS[i], s = {flags:{}, spans:{}, note: document.getElementById("note").value};
  document.querySelectorAll("input[data-f]").forEach(cb => { if (cb.checked) s.flags[cb.dataset.f] = 1; });
  document.querySelectorAll("input[data-s]").forEach(t => { if (t.value.trim()) s.spans[t.dataset.s] = t.value.trim(); });
  store[it.id] = s; persist(); }
function move(d) { capture(); i = Math.max(0, Math.min(ITEMS.length - 1, i + d)); show(); }
function exportCsv() { capture(); const esc = v => '"' + String(v).replace(/"/g, '""') + '"';
  const head = ["text_id"].concat(FLAGS, FLAGS.filter(f => f !== "not_a_clause").map(f => f + "_span"), ["note"]);
  const lines = [head.join(",")];
  for (const it of ITEMS) { const s = store[it.id]; if (!s) continue;
    lines.push([esc(it.id)].concat(FLAGS.map(f => s.flags[f] ? 1 : 0),
      FLAGS.filter(f => f !== "not_a_clause").map(f => esc(s.spans[f] || "")), [esc(s.note || "")]).join(",")); }
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([lines.join("\n")], {type:"text/csv"}));
  a.download = `term_labels_${who.replace(/\W+/g, "_")}.csv`; a.click(); }
</script></body></html>"""


if __name__ == "__main__":
    main()
