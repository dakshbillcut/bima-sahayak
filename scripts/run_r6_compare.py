"""R6: compare the two annotators, score the parser before review, build the C1 review page.

Follows docs/R6_SCORING.md (committed before this script first ran). For every
(policy, field) cell: both annotators' values anchored (v2: quote on the page
in PyMuPDF or pdftotext text, value supported by the quote) under view U
(strict) and view N (empty-quoted 0 / "none" on co-pay and cataract counts as
"none"); the outcome (agree-value, agree-unknown, one-sided, disagree);
agreement per policy set (all25, hosp21, hosp19) with Wilson and
policy-cluster bootstrap intervals; the parser's precision and recall against
the pre-review silver set and against each annotator alone.

Writes results/r6_compare.json and tools/r6/review.html (no parser output on it).

    BIMA_DATA_ROOT=<data checkout with data/raw/health_wordings> python scripts/run_r6_compare.py
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.r6 import (  # noqa: E402
    FIELDS,
    NONE_BY_ABSENCE,
    PLACEHOLDER_QUOTES,
    agree,
    anchor,
    anchor2,
    canon,
    norm,
    outcome,
    parser_value,
)
from bima.eval.stats import cluster_bootstrap, wilson  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
PDFS = DATA / "data" / "raw" / "health_wordings"
R6 = ROOT / "tools" / "r6"
SPECS = ROOT / "data" / "policy_specs" / "wordings"
OUT = ROOT / "results" / "r6_compare.json"
PAGE_OUT = R6 / "review.html"
ART = ROOT / "tools" / "handchecks"     # the published hand-check hub (C1 data)
SEED = 20261118
N_AUDIT = 20

#: Policy sets (rule section 1). Ids are p01..p25 in selection order; each is
#: checked against a fragment of its file name so a reordering cannot slip by.
NONHOSP4 = {"p02": "group-secure", "p03": "Saral Suraksha", "p04": "Policy_Wordings_9748ec0ecc",
            "p08": "download_center__secure---"}
ALSO_OUT_19 = {"p06": "student-explore", "p17": "Group_OPD_Care"}


def pages_mupdf(pdf: Path) -> list[str]:
    import pymupdf
    with pymupdf.open(pdf) as doc:
        return [doc[i].get_text("text") for i in range(doc.page_count)]


def pages_pdftotext(pdf: Path) -> list[str] | None:
    exe = os.environ.get("PDFTOTEXT") or shutil.which("pdftotext")
    if not exe:
        return None
    out = subprocess.run([exe, "-enc", "UTF-8", str(pdf), "-"], capture_output=True, check=True)
    return out.stdout.decode("utf-8", "replace").split("\f")


def page_no(p) -> int | None:
    try:
        return int(p)
    except (TypeError, ValueError):
        return None


def read_value(field: str, ann: dict, texts: list[list[str] | None]) -> dict:
    """One annotator's value for one cell, anchored, in both views."""
    v, q, pg = ann.get("value"), ann.get("quote") or "", page_no(ann.get("page"))
    if q.strip().lower() in PLACEHOLDER_QUOTES:                  # amendment 1
        q = ""
    on_page = [t[pg - 1] for t in texts if t and pg and 0 < pg <= len(t)]
    ok, why = anchor2(field, v, q, on_page)
    c = canon(field, v)
    u = c if ok else None
    n = u
    if (u is None and not q.strip() and field in NONE_BY_ABSENCE and c in ("n:0", "none")):
        n = c
    ok1 = anchor(v, q, on_page[0] if on_page else "")[0]
    return {"raw": v, "quote": q, "page": pg, "canon": c, "anchored": ok, "why": why,
            "U": u, "N": n, "anchored_v1": ok1}


def dropped(x: dict, view: str) -> bool:
    """The annotator gave a value that does not count in this view."""
    return x["canon"] is not None and x[view] is None


def silver_of(field: str, a: str | None, b: str | None, o: str) -> tuple[str, str | None]:
    """Pre-review silver for one cell: ('value', v), ('ns', None) or ('undecided', None)."""
    if o == "agree-unknown":
        return "ns", None
    if o == "agree-value":
        return "value", (a if len(a) >= len(b) else b)      # 'age:61' over 'age'
    return "undecided", None


def interval_w(k: int, n: int):
    if not n:
        return None
    iv = wilson(k, n)
    return [round(iv.lo, 4), round(iv.hi, 4)]


def boot(vals: list[float], clusters: list[str]):
    if not vals:
        return None
    iv = cluster_bootstrap(np.array(vals, float), clusters, np.mean, seed=SEED)
    return {"point": round(iv.point, 4), "ci": [round(iv.lo, 4), round(iv.hi, 4)],
            "n": len(vals), "clusters": iv.n_clusters, "fragile": iv.fragile}


def agreement(cells: list[dict], view: str) -> dict:
    res = {"cells": len(cells)}
    cnt = Counter(c[f"outcome_{view}"] for c in cells)
    res["outcomes"] = dict(cnt)
    agree_cell = [1.0 if c[f"outcome_{view}"].startswith("agree") else 0.0 for c in cells]
    known = [c for c in cells if c[f"outcome_{view}"] != "agree-unknown"]
    res["cell_agreement"] = boot(agree_cell, [c["policy"] for c in cells])
    res["value_agreement"] = boot([1.0 if c[f"outcome_{view}"] == "agree-value" else 0.0 for c in known],
                                  [c["policy"] for c in known])
    per = {}
    for f in FIELDS:
        fc = [c for c in cells if c["field"] == f]
        k = sum(c[f"outcome_{view}"].startswith("agree") for c in fc)
        fk = [c for c in fc if c[f"outcome_{view}"] != "agree-unknown"]
        kv = sum(c[f"outcome_{view}"] == "agree-value" for c in fk)
        per[f] = {"cells": len(fc), "cell_agree": k, "cell_ci": interval_w(k, len(fc)),
                  "value_n": len(fk), "value_agree": kv, "value_ci": interval_w(kv, len(fk)),
                  "outcomes": dict(Counter(c[f"outcome_{view}"] for c in fc))}
    res["per_field"] = per
    return res


def reference(cell: dict, ref: str, view: str) -> tuple[str, str | None]:
    if ref == "silver_pre":
        return silver_of(cell["field"], cell["a"][view], cell["b"][view], cell[f"outcome_{view}"])
    x = cell["a" if ref == "annotator_a" else "b"]
    if x[view] is not None:
        return "value", x[view]
    return ("undecided", None) if dropped(x, view) else ("ns", None)


def parser_scores(cells: list[dict], ref: str, view: str) -> dict:
    p_vals, p_cl, r_vals, r_cl = [], [], [], []
    per = {f: {"tp": 0, "pred": 0, "ref_values": 0, "undecided": 0} for f in FIELDS}
    for c in cells:
        kind, rv = reference(c, ref, view)
        f, pv = c["field"], c["parser"]
        if kind == "undecided":
            per[f]["undecided"] += 1
            continue
        right = kind == "value" and pv is not None and agree(f, pv, rv)
        if pv is not None:
            per[f]["pred"] += 1
            per[f]["tp"] += right
            p_vals.append(float(right))
            p_cl.append(c["policy"])
        if kind == "value":
            per[f]["ref_values"] += 1
            r_vals.append(float(right))
            r_cl.append(c["policy"])
    for d in per.values():
        d["precision"] = round(d["tp"] / d["pred"], 4) if d["pred"] else None
        d["precision_ci"] = interval_w(d["tp"], d["pred"])
        d["recall"] = round(d["tp"] / d["ref_values"], 4) if d["ref_values"] else None
        d["recall_ci"] = interval_w(d["tp"], d["ref_values"])
    return {"precision": boot(p_vals, p_cl), "recall": boot(r_vals, r_cl), "per_field": per}


# ------------------------------------------------------------------ review page

def review_items(cells: list[dict], hosp21: set[str]) -> list[dict]:
    flagged = [c for c in cells
               if not c["outcome_U"].startswith("agree") or not c["outcome_N"].startswith("agree")]
    pool = [c for c in cells if c["policy"] in hosp21
            and c["outcome_U"] == "agree-value" and c["outcome_N"] == "agree-value"]
    rng = random.Random(SEED)
    audit = rng.sample(sorted(pool, key=lambda c: c["id"]), min(N_AUDIT, len(pool)))
    for c in flagged:
        c["review"] = "disagreement"
    for c in audit:
        c["review"] = "audit"
    items = flagged + audit
    items.sort(key=lambda c: (c["policy"] not in hosp21, c["policy"], list(FIELDS).index(c["field"])))
    return items


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>R6 Field Review</title>
<style>
:root { --fg:#1b1b1b; --bg:#fafaf8; --card:#fff; --muted:#5f5f5f; --line:#d4d4d0; --accent:#1f5fbf; --a:#7a3fb0; --b:#0f7a5a; --warn:#a14a00; }
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --fg:#ececec; --bg:#141414; --card:#1d1d1d; --muted:#a6a6a6; --line:#3a3a3a; --accent:#7aa7ff; --a:#c79bf2; --b:#5fd3ad; --warn:#f0a35e; } }
:root[data-theme="dark"] { --fg:#ececec; --bg:#141414; --card:#1d1d1d; --muted:#a6a6a6; --line:#3a3a3a; --accent:#7aa7ff; --a:#c79bf2; --b:#5fd3ad; --warn:#f0a35e; }
body { margin:0; font:15px/1.5 system-ui, sans-serif; color:var(--fg); background:var(--bg); }
main { max-width: 1100px; margin: 0 auto; padding: 16px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:8px; padding:14px 16px; margin:12px 0; overflow-wrap:anywhere; }
.muted { color:var(--muted); font-size:13px; }
.row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
.cols { display:grid; grid-template-columns: 1fr 1fr; gap:12px; }
@media (max-width: 760px) { .cols { grid-template-columns: 1fr; } }
.ann h3 { margin:0 0 4px; font-size:15px; } .ann.a h3 { color:var(--a); } .ann.b h3 { color:var(--b); }
.val { font-size:17px; font-weight:600; margin:2px 0 6px; }
.quote { font: 13.5px/1.5 Georgia, serif; border-left:3px solid var(--line); padding-left:8px; }
.pagetext { white-space:pre-wrap; font: 12.5px/1.45 Georgia, serif; max-height: 260px; overflow:auto; border:1px solid var(--line); border-radius:4px; padding:8px; margin-top:6px; }
.warn { color:var(--warn); font-size:13px; }
label.choice { display:block; margin:6px 0; }
input[type=text], textarea { width:100%; box-sizing:border-box; padding:6px; background:var(--bg); color:var(--fg); border:1px solid var(--line); border-radius:4px; }
button { padding:8px 14px; border-radius:6px; border:1px solid var(--line); background:var(--card); color:var(--fg); cursor:pointer; }
button.primary { background:var(--accent); color:#fff; border-color:var(--accent); }
.bar { height:6px; background:var(--line); border-radius:3px; overflow:hidden; flex:1; min-width:120px; }
.bar > div { height:100%; background:var(--accent); }
.tag { display:inline-block; font-size:12px; padding:1px 8px; border-radius:10px; border:1px solid var(--line); margin-left:6px; }
mark { background:#ffe58a; color:#111; }
details summary { cursor:pointer; }
</style></head><body><main>
<h1>R6 field review (C1)</h1>
<div class="card" id="intro">__INTRO__
<div class="row"><label>Your name: <input id="who" type="text" style="width:180px"></label>
<label>PDF folder: <input id="pdfdir" type="text" style="width:360px"></label>
<button class="primary" onclick="start()">Start / resume</button></div></div>
<div id="work" hidden>
 <div class="row"><span id="pos"></span><div class="bar"><div id="prog"></div></div>
  <label class="muted"><input type="checkbox" id="skipdone" checked> jump to unanswered</label></div>
 <div class="card" id="head"></div>
 <div class="cols"><div class="card ann a" id="annA"></div><div class="card ann b" id="annB"></div></div>
 <div class="card" id="choices"></div>
 <div class="card"><label>Note (optional)<textarea id="note" rows="2"></textarea></label></div>
 <div class="row"><button onclick="move(-1)">Back</button><button class="primary" onclick="move(1)">Save and next</button>
 <button onclick="exportCsv()">Export CSV</button><span class="muted" id="saved"></span></div>
</div></main>
<script>
const ITEMS = __ITEMS__, PAGES = __PAGES__, FIELDS = __FIELDS__;
let who = "", i = 0, store = {};
const key = () => "r6_review::" + who;
function load() { try { store = JSON.parse(localStorage.getItem(key()) || "{}"); } catch (e) { store = {}; } }
function persist() { try { localStorage.setItem(key(), JSON.stringify(store)); saved.textContent = "saved"; } catch (e) { saved.textContent = "not saved: export often"; } }
try { pdfdir.value = localStorage.getItem("r6_pdfdir") || "../../data/raw/health_wordings/"; } catch (e) { pdfdir.value = "../../data/raw/health_wordings/"; }
function start() { who = document.getElementById("who").value.trim(); if (!who) { alert("Enter your name"); return; }
  try { localStorage.setItem("r6_pdfdir", pdfdir.value); } catch (e) {}
  load(); i = ITEMS.findIndex(it => !store[it.id]); if (i < 0) i = 0; intro.hidden = true; work.hidden = false; show(); }
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function marked(text, quote) {
  const words = String(quote || "").match(/[A-Za-z0-9%]+/g);
  if (!text) return '<span class="muted">(page text not available)</span>';
  if (!words || !words.length) return esc(text);
  const re = new RegExp(words.map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("[^A-Za-z0-9%]+"), "i");
  const m = re.exec(text);
  if (!m) return esc(text);
  return esc(text.slice(0, m.index)) + "<mark>" + esc(m[0]) + "</mark>" + esc(text.slice(m.index + m[0].length));
}
function pdfLink(file, page) { const d = pdfdir.value.replace(/\/?$/, "/"); return d + encodeURIComponent(file) + (page ? "#page=" + page : ""); }
function annHtml(name, it, x) {
  const q = x.quote ? `<div class="quote">“${esc(x.quote)}”</div>` : '<div class="muted">(no quote)</div>';
  const chk = x.anchored ? '<span class="muted">quote checked: found on the page</span>'
    : `<span class="warn">quote check: ${esc(x.why)}${x.N && !x.U ? " (counts only when an unquoted 'none' is read as none)" : ""}</span>`;
  const pt = x.page ? `<details ${x.anchored ? "" : "open"}><summary>Page ${x.page} text${x.quote ? ", quote highlighted" : ""}</summary><div class="pagetext">${marked(PAGES[it.policy + ":" + x.page], x.quote)}</div></details>
    <div class="muted"><a href="${pdfLink(it.file, x.page)}" target="_blank" rel="noopener">open the PDF at page ${x.page}</a></div>` : "";
  return `<h3>Annotator ${name}</h3><div class="val">${esc(x.raw ?? "unknown")}</div>${q}<div>${chk}</div>${pt}`;
}
function show() { const it = ITEMS[i], s = store[it.id] || {};
  const done = ITEMS.filter(t => store[t.id] && store[t.id].answer).length;
  pos.textContent = `${i + 1} / ${ITEMS.length} (answered ${done})`; prog.style.width = (100 * done / ITEMS.length) + "%";
  head.innerHTML = `<div class="row"><strong>${esc(it.policy)}</strong> <span>${esc(it.insurer)}</span>
    ${it.nonhosp ? '<span class="tag">not a hospitalisation policy (optional)</span>' : ""}
    ${it.review === "audit" ? '<span class="tag">agreed value: check it</span>' : '<span class="tag">annotators differ</span>'}</div>
    <div class="muted">${esc(it.file)} · <a href="${pdfLink(it.file, null)}" target="_blank" rel="noopener">open the PDF</a></div>
    <h2 style="margin:8px 0 2px">${esc(it.field)}</h2><div class="muted">${esc(FIELDS[it.field])}</div>`;
  annA.innerHTML = annHtml("A", it, it.a); annB.innerHTML = annHtml("B", it, it.b);
  const opts = [];
  if (it.same) opts.push(["both", `Both are right: <b>${esc(it.a.raw)}</b>`]);
  else {
    if (it.a.raw !== null && it.a.raw !== "unknown" && it.a.raw !== "") opts.push(["a", `A is right: <b>${esc(it.a.raw)}</b>`]);
    if (it.b.raw !== null && it.b.raw !== "unknown" && it.b.raw !== "") opts.push(["b", `B is right: <b>${esc(it.b.raw)}</b>`]);
  }
  opts.push(["other", 'Another value (type it): <input type="text" id="otherval" style="width:50%">']);
  opts.push(["not_stated", "Not stated in the document"]);
  opts.push(["cant_tell", "Can't tell"]);
  choices.innerHTML = "<strong>What does the document say?</strong>" + opts.map(([v, l]) =>
    `<label class="choice"><input type="radio" name="c" value="${v}" ${s.answer === v ? "checked" : ""}> ${l}</label>`).join("");
  const ov = document.getElementById("otherval"); if (ov) { ov.value = s.value && s.answer === "other" ? s.value : "";
    ov.addEventListener("input", () => { document.querySelector('input[name="c"][value="other"]').checked = true; }); }
  note.value = s.note || ""; window.scrollTo(0, 0); }
function capture() { const it = ITEMS[i], c = document.querySelector('input[name="c"]:checked');
  if (!c && !note.value) { persist(); return; }
  const ans = c ? c.value : "";
  let value = "";
  if (ans === "a") value = it.a.raw; else if (ans === "b") value = it.b.raw; else if (ans === "both") value = it.a.raw;
  else if (ans === "other") value = (document.getElementById("otherval") || {}).value || "";
  if (ans === "other" && !value) { alert("Type the value, or pick another answer"); return false; }
  store[it.id] = {answer: ans, value: value, note: note.value}; persist(); return true; }
function move(d) { if (capture() === false) return;
  let j = i + d;
  if (d > 0 && skipdone.checked) { while (j < ITEMS.length && store[ITEMS[j].id] && store[ITEMS[j].id].answer) j++; }
  i = Math.max(0, Math.min(ITEMS.length - 1, j)); show(); }
function exportCsv() { capture(); const q = v => '"' + String(v ?? "").replace(/"/g, '""') + '"';
  const rows = ["item_id,policy,field,answer,value,note"].concat(ITEMS.filter(it => store[it.id]).map(it =>
    [q(it.id), q(it.policy), q(it.field), q(store[it.id].answer), q(store[it.id].value), q(store[it.id].note)].join(",")));
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([rows.join("\n")], {type: "text/csv"}));
  a.download = `r6_review_${who.replace(/\W+/g, "_")}.csv`; a.click(); }
</script></body></html>"""


def write_artifact_data(out: list[dict], pages: dict[str, str]) -> None:
    """The same items and page texts as JSON beside tools/handchecks/index.html (the
    published hand-check hub, C1): one record per line; each item gains the insurer's own PDF URL
    from the V1 parse ledger, since a published page cannot open local files."""
    ledger = json.loads((ROOT / "results" / "v1_step1_parse.json").read_text(encoding="utf-8"))
    url_of = {d["file"]: d.get("url") for d in ledger["documents"]}
    ART.mkdir(parents=True, exist_ok=True)
    rows = [{**o, "source_url": url_of.get(o["file"]) if str(url_of.get(o["file"]) or "").startswith("https://")
             else None} for o in out]
    def one_per_line(records) -> str:
        return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in records) + "\n]\n"

    (ART / "c1_items.json").write_text(one_per_line(rows), encoding="utf-8")
    (ART / "c1_pages.json").write_text(
        one_per_line({"key": k, "text": t} for k, t in sorted(pages.items())), encoding="utf-8")


def build_page(items: list[dict], texts_by_policy: dict, nonhosp: set[str]) -> int:
    pages: dict[str, str] = {}
    out = []
    for c in items:
        for side in ("a", "b"):
            pg = c[side]["page"]
            if pg:
                k = f"{c['policy']}:{pg}"
                if k not in pages:
                    tt = texts_by_policy[c["policy"]]
                    # the text in which this side's quote was found, else PyMuPDF
                    best = tt[0][pg - 1] if tt[0] and 0 < pg <= len(tt[0]) else ""
                    for t in tt:
                        if t and 0 < pg <= len(t) and c[side]["quote"] and \
                                norm(c[side]["quote"]) in \
                                norm(t[pg - 1]):
                            best = t[pg - 1]
                            break
                    pages[k] = best
        out.append({"id": c["id"], "policy": c["policy"], "file": c["file"], "insurer": c["insurer"],
                    "field": c["field"], "review": c["review"], "nonhosp": c["policy"] in nonhosp,
                    "same": c["a"]["canon"] is not None and agree(c["field"], c["a"]["canon"], c["b"]["canon"]),
                    "a": {k: c["a"][k] for k in ("raw", "quote", "page", "anchored", "why", "U", "N")},
                    "b": {k: c["b"][k] for k in ("raw", "quote", "page", "anchored", "why", "U", "N")}})
    write_artifact_data(out, pages)
    minutes = round(len(out) * 1.0)
    intro = (f"<p>For each field below, two annotators (A: Claude; B: Gemini) read the same policy "
             f"wording and gave a value with a quote and page. Pick what the document actually says. "
             f"<b>{len(out)} items</b>: every field where they differ ({sum(o['review'] == 'disagreement' for o in out)}), "
             f"plus {sum(o['review'] == 'audit' for o in out)} where they agree, to check the agreed ones. "
             f"About a minute each (≈{minutes // 60} h {minutes % 60:02d} min); progress is kept in this browser, "
             f"and you can stop and resume. Fields of the four policies that are not hospitalisation policies "
             f"come last and are optional ({sum(o['nonhosp'] for o in out)} items).</p>"
             "<p><b>Rules from the annotation guide:</b> base product only (not optional covers or add-ons); "
             "if a value differs by plan or sum insured, the one for the <b>lowest sum insured</b>; when two "
             "clauses disagree, the operative section, not the definitions. If the wording sends you to a "
             "schedule or benefit table that is not in the PDF, answer <i>Not stated in the document</i>. "
             "Room limits may be a category (e.g. single private room) or a % of the deductible: type them "
             "as stated.</p>"
             "<p class='muted'>The PDF links open the file from the folder below (relative to this page, "
             "or a full <code>file:///</code> path). The page text shown is the extracted text of that page, "
             "with the quote highlighted when it can be found. No parser output is shown. When done, press "
             "<b>Export CSV</b> and put the file in <code>tools/r6/</code>.</p>")
    page = PAGE.replace("__INTRO__", intro) \
        .replace("__ITEMS__", json.dumps(out, ensure_ascii=False)) \
        .replace("__PAGES__", json.dumps(pages, ensure_ascii=False)) \
        .replace("__FIELDS__", json.dumps({k: d for k, (_, d) in FIELDS.items()}, ensure_ascii=False))
    PAGE_OUT.write_text(page, encoding="utf-8")
    return len(out)


def main() -> None:
    sel = json.loads((R6 / "selection.json").read_text(encoding="utf-8"))["policies"]
    ann_a = json.loads((R6 / "annotator_a.json").read_text(encoding="utf-8"))
    ann_b = json.loads((R6 / "annotator_b.json").read_text(encoding="utf-8"))
    specs = {}
    for f in SPECS.glob("*.json"):
        s = json.loads(f.read_text(encoding="utf-8"))
        specs[s["doc_id"]] = s
    pids = [f"p{i + 1:02d}" for i in range(len(sel))]
    for group in (NONHOSP4, ALSO_OUT_19):
        for pid, frag in group.items():
            assert frag.lower() in sel[pids.index(pid)]["file"].lower(), (pid, frag)
    nonhosp = set(NONHOSP4)
    sets = {"all25": set(pids), "hosp21": set(pids) - nonhosp,
            "hosp19": set(pids) - nonhosp - set(ALSO_OUT_19)}
    tool = "pdftotext" if (os.environ.get("PDFTOTEXT") or shutil.which("pdftotext")) else None

    cells, texts_by_policy = [], {}
    for pid, p, a in zip(pids, sel, ann_a, strict=True):
        assert a["file"] == p["file"], (pid, a["file"])
        b = ann_b[p["file"]]
        pdf = PDFS / p["file"]
        texts = [pages_mupdf(pdf), pages_pdftotext(pdf)]
        texts_by_policy[pid] = texts
        spec = specs.get(p["sha256"][:16])
        for f in FIELDS:
            ra = read_value(f, a["fields"].get(f) or {}, texts)
            rb = read_value(f, b["fields"].get(f) or {}, texts)
            pv = parser_value(f, spec) if spec else None
            cells.append({"id": f"{pid}:{f}", "policy": pid, "file": p["file"], "insurer": p["insurer"],
                          "field": f, "a": ra, "b": rb, "parser": pv, "parser_spec": spec is not None,
                          "outcome_U": outcome(f, ra["U"], rb["U"], dropped(ra, "U"), dropped(rb, "U")),
                          "outcome_N": outcome(f, ra["N"], rb["N"], dropped(ra, "N"), dropped(rb, "N"))})

    res: dict = {"rule": "docs/R6_SCORING.md", "second_text_extractor": tool,
                 "sets": {k: sorted(v) for k, v in sets.items()},
                 "anchoring": {}, "agreement": {}, "parser": {}}
    for side in ("a", "b"):
        filled = [c for c in cells if c[side]["canon"] is not None]
        res["anchoring"][side] = {
            "filled": len(filled), "anchored_v2": sum(c[side]["anchored"] for c in filled),
            "anchored_v1": sum(c[side]["anchored_v1"] for c in filled),
            "why_not": dict(Counter(c[side]["why"] for c in filled if not c[side]["anchored"])),
            "empty_quote_none_accepted_in_N": sum(c[side]["N"] is not None and c[side]["U"] is None for c in cells)}
    for sname, members in sets.items():
        sc = [c for c in cells if c["policy"] in members]
        res["agreement"][sname] = {v: agreement(sc, v) for v in ("U", "N")}
        res["parser"][sname] = {v: {ref: parser_scores(sc, ref, v)
                                    for ref in ("silver_pre", "annotator_a", "annotator_b")}
                                for v in ("U", "N")}
    items = review_items(cells, sets["hosp21"])
    n_items = build_page(items, texts_by_policy, nonhosp)
    res["review_page"] = {"path": str(PAGE_OUT.relative_to(ROOT)).replace("\\", "/"), "items": n_items,
                          "disagreements": sum(c["review"] == "disagreement" for c in items),
                          "audit": sum(c["review"] == "audit" for c in items),
                          "nonhosp_items": sum(c["policy"] in nonhosp for c in items),
                          "audit_seed": SEED}
    res["cells"] = cells
    write_json(OUT, res, script=__file__, seed=SEED,
               inputs=[R6 / "selection.json", R6 / "annotator_a.json", R6 / "annotator_b.json"])
    for sname in sets:
        for v in ("U", "N"):
            g = res["agreement"][sname][v]
            pr = res["parser"][sname][v]["silver_pre"]
            print(f"{sname} view {v}: cells {g['cells']} {g['outcomes']}; cell agreement "
                  f"{g['cell_agreement']['point']} {g['cell_agreement']['ci']}; value agreement "
                  f"{g['value_agreement']['point']} {g['value_agreement']['ci']}; parser vs silver P "
                  f"{pr['precision'] and pr['precision']['point']} R {pr['recall'] and pr['recall']['point']}")
    print(f"anchoring: {json.dumps(res['anchoring'])}")
    print(f"review page: {res['review_page']}")
    by = defaultdict(int)
    for c in items:
        by[c["policy"]] += 1
    print(dict(by))


if __name__ == "__main__":
    main()
