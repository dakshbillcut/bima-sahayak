"""Static human-labelling pages and their importers (B8 kits; also used by B3/B6).

``build_page`` writes a self-contained HTML page: instructions, one item at a
time, a single-choice answer from a fixed list, a note box, progress kept in
the browser, and an export to ``<kit>_<name>.csv`` (item_id, answer, note).
``read_answers`` and ``cohen_kappa`` turn two people's exports into
agreement figures. No item ever shows a reference label or a model output.
"""
from __future__ import annotations

import csv
import html
import json
import os
import sys
from collections import Counter
from pathlib import Path

#: A fake export carries this in its note column (tests write them); importers
#: refuse to put a result built from one into ``results/``.
FAKE_MARK = "FAKE TEST EXPORT"

#: What each kit's result replaces in the paper (HEADLINE_NUMBERS / LIMITATIONS).
REPLACES = {
    "a3": "A3 labels were never checked by people (LIMITATIONS); adds the label error rate",
    "detectors": "V1 detector precision D1 0.98; D3/D4 1.00 withdrawn as circular (HEADLINE_NUMBERS)",
    "relevance": "B1 nDCG@10 0.3497 and Recall@50, judged by the agent's relevance rule",
    "relevance_short": "B1 nDCG@10 on the short kit (stratified 20 queries); full kit optional",
    "handcalc": "B3's ground truth is the engine's own reading (LIMITATIONS 8)",
    "term_review": "N-B6-4 (classifier scored on silver labels only); the 0.80-precision threshold",
    "r6": "V1 field precision 46/50 (agent-judged sample); adds parser precision and recall per field "
          "against the human-audited silver set (R6)",
}


def results_dir(root: Path) -> Path:
    """``results/``, or ``BIMA_KIT_RESULTS`` when set (tests, dry runs)."""
    return Path(os.environ.get("BIMA_KIT_RESULTS") or root / "results")


def guard_fake(root: Path, *paths: Path) -> bool:
    """True if any export is a fake; stops if a fake would land in ``results/``."""
    fake = any(FAKE_MARK in p.read_text(encoding="utf-8-sig") for p in paths)
    if fake and not os.environ.get("BIMA_KIT_RESULTS"):
        sys.exit("these exports are marked as fake test data; set BIMA_KIT_RESULTS to a "
                 "scratch folder (they never go into results/)")
    return fake


def cohen_kappa(a: list[str], b: list[str]) -> float | None:
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return None if pe == 1 else round((po - pe) / (1 - pe), 4)


def read_answers(path: Path) -> dict[str, dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return {r["item_id"]: {"answer": (r.get("answer") or "").strip(),
                               "note": r.get("note", "")} for r in csv.DictReader(fh)}


def build_page(path: Path, *, kit: str, title: str, intro_html: str,
               items: list[dict], choices: list[tuple[str, str]]) -> None:
    """``items``: dicts with ``id`` and ``html`` (already escaped where needed)."""
    page = PAGE.replace("__TITLE__", html.escape(title)).replace("__INTRO__", intro_html) \
        .replace("__KIT__", kit).replace("__ITEMS__", json.dumps(items, ensure_ascii=False)) \
        .replace("__CHOICES__", json.dumps(choices, ensure_ascii=False))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { --fg:#1b1b1b; --bg:#fafaf8; --card:#fff; --muted:#5f5f5f; --line:#d4d4d0; --accent:#1f5fbf; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --fg:#ececec; --bg:#141414; --card:#1d1d1d; --muted:#a6a6a6; --line:#3a3a3a; --accent:#7aa7ff; } }
body { margin:0; font:15px/1.5 system-ui, sans-serif; color:var(--fg); background:var(--bg); }
main { max-width: 900px; margin: 0 auto; padding: 16px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:16px; margin:12px 0; overflow-wrap:anywhere; }
.item pre, .item .text { white-space:pre-wrap; font: 13.5px/1.5 Georgia, serif; }
.muted { color:var(--muted); font-size:13px; }
label.choice { display:block; margin:6px 0; }
textarea, input[type=text] { width:100%; box-sizing:border-box; padding:6px; background:var(--bg); color:var(--fg); border:1px solid var(--line); border-radius:4px; }
button { padding:8px 14px; border-radius:6px; border:1px solid var(--line); background:var(--card); color:var(--fg); cursor:pointer; }
button.primary { background:var(--accent); color:#fff; border-color:var(--accent); }
.row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
.bar { height:6px; background:var(--line); border-radius:3px; overflow:hidden; flex:1; min-width:120px; }
.bar > div { height:100%; background:var(--accent); }
mark { background: #ffe58a; color:#111; }
</style></head><body><main>
<h1>__TITLE__</h1>
<div class="card" id="intro">__INTRO__
<div class="row"><label>Your name: <input id="who" type="text" style="width:180px"></label>
<button class="primary" onclick="start()">Start / resume</button></div></div>
<div id="work" hidden>
 <div class="row"><span id="pos"></span><div class="bar"><div id="prog"></div></div></div>
 <div class="card item" id="item"></div>
 <div class="card" id="choices"></div>
 <div class="card"><label>Note (optional)<textarea id="note" rows="2"></textarea></label></div>
 <div class="row"><button onclick="move(-1)">Back</button><button class="primary" onclick="move(1)">Save and next</button>
 <button onclick="exportCsv()">Export CSV</button><span class="muted" id="saved"></span></div>
</div></main>
<script>
const KIT = "__KIT__", ITEMS = __ITEMS__, CHOICES = __CHOICES__;
let who = "", i = 0, store = {};
const key = () => KIT + "::" + who;
function load() { try { store = JSON.parse(localStorage.getItem(key()) || "{}"); } catch (e) { store = {}; } }
function persist() { try { localStorage.setItem(key(), JSON.stringify(store)); saved.textContent = "saved"; } catch (e) { saved.textContent = "not saved: export often"; } }
function start() { who = document.getElementById("who").value.trim(); if (!who) { alert("Enter your name"); return; }
  load(); i = Math.min(Object.keys(store).length, ITEMS.length - 1); intro.hidden = true; work.hidden = false; show(); }
function show() { const it = ITEMS[i], s = store[it.id] || {};
  pos.textContent = `${i + 1} / ${ITEMS.length}`; prog.style.width = (100 * Object.keys(store).length / ITEMS.length) + "%";
  item.innerHTML = it.html; note.value = s.note || "";
  choices.innerHTML = CHOICES.map(([v, l]) => `<label class="choice"><input type="radio" name="c" value="${v}" ${s.answer === v ? "checked" : ""}> ${l}</label>`).join(""); }
function capture() { const c = document.querySelector('input[name="c"]:checked');
  if (c || note.value) store[ITEMS[i].id] = {answer: c ? c.value : "", note: note.value}; persist(); }
function move(d) { capture(); i = Math.max(0, Math.min(ITEMS.length - 1, i + d)); show(); }
function exportCsv() { capture(); const esc = v => '"' + String(v).replace(/"/g, '""') + '"';
  const rows = ["item_id,answer,note"].concat(ITEMS.filter(it => store[it.id]).map(it => [esc(it.id), esc(store[it.id].answer), esc(store[it.id].note || "")].join(",")));
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([rows.join("\n")], {type: "text/csv"}));
  a.download = `${KIT}_${who.replace(/\W+/g, "_")}.csv`; a.click(); }
</script></body></html>"""
