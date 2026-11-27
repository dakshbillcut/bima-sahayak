"""Build the data for the hand-check hub (tools/handchecks/), the one page where people
do every remaining hand check and their answers are saved (owner's request, 25 Nov).

The five checks the owner kept (18 Nov): C1 R6 field review, C2 "My policy" hand check,
C3 hand calculation, C4 clause labels, C7 letter review. Their content is taken from the
existing kit pages, unchanged, split into one record per item:

* C1: ``scripts/run_r6_compare.py`` writes ``c1_items.json`` and ``c1_pages.json`` here.
* C2: ``tools/handcheck_a2/index.html`` (10 sheets) and its results form (room rates).
* C3: ``tools/handcalc/index.html`` (40 sheets). No engine answer is in it.
* C4: ``tools/term_review/index.html`` (300 clauses) and ``docs/TERM_LABELS.md``.
* C7: ``tools/letter_review.html`` (30 letters, 15 lock rejections).

Each sheet keeps its HTML (made by our own kit builders) minus the kit's own answer
boxes; the hub renders its own controls and saves each person's answers in the
artifact's store, so nobody handles files. ``scripts/handcheck_answers_to_csv.py``
turns the saved answers into the CSVs the existing importers read.

    python scripts/build_handcheck_hub.py
"""
from __future__ import annotations

import csv
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
OUT = TOOLS / "handchecks"


def sections(page: str, cls: str) -> list[tuple[str, str]]:
    """(opening tag, inner html) for every <section class="cls" ...>."""
    return [(m.group(1), m.group(2)) for m in
            re.finditer(rf'(<section class="{cls}"[^>]*>)(.*?)</section>', page, re.S)]


def strip_work(inner: str) -> str:
    """Drop the kit's paper answer boxes (blank lines only); the hub renders its own."""
    inner = re.sub(r'<div class="work">.*?</div>', "", inner, flags=re.S)
    inner = re.sub(r'<p class="answer">.*?</p>', "", inner, flags=re.S)
    # paper-kit instructions about a second checker do not apply in the hub
    inner = re.sub(r"\s*Work on your own;\s*do not compare with the other checker until both forms are handed in\.", "", inner)
    return re.sub(r"<h3>\d+\. Your answer</h3>\s*<table>.*?</table>", "", inner, flags=re.S)


def text_of(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def write(name: str, payload: dict) -> None:
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, indent=0), encoding="utf-8", newline="\n")


def c2() -> dict:
    page = (TOOLS / "handcheck_a2" / "index.html").read_text(encoding="utf-8")
    rates: dict[str, list[int]] = {}
    with (TOOLS / "handcheck_a2" / "results_form.csv").open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            rates.setdefault(r["user_id"], []).append(int(r["room_rate_per_day"]))
    rules = "".join(re.findall(r"<pre>.*?</pre>", page[:page.find('<section class="sheet"')], re.S))
    items = []
    for _, inner in sections(page, "sheet"):
        uid = re.search(r"user (U\d+)", inner).group(1)
        items.append({"id": uid, "html": strip_work(inner), "rates": rates[uid]})
    assert len(items) == 10 and all(i["rates"] for i in items)
    return {"rules_html": rules, "items": items}


def c3() -> dict:
    page = (TOOLS / "handcalc" / "index.html").read_text(encoding="utf-8")
    kit = json.loads((TOOLS / "handcalc" / "kit.json").read_text(encoding="utf-8"))
    items = []
    for _, inner in sections(page, "sheet"):
        cid = re.search(r"(B3-\d{8}-\d{5})", inner).group(1)
        mins = re.search(r"about (\d+) minutes", text_of(inner))
        items.append({"id": cid, "html": strip_work(inner), "minutes": int(mins.group(1)) if mins else None})
    assert [i["id"] for i in items] == kit["claim_ids"], "sheet order differs from kit.json"
    return {"items": items, "minutes_estimate": kit["minutes_estimate"]}


def hub_guideline(md: str) -> str:
    """The hub's copy of docs/TERM_LABELS.md: the whole file, Changes included, minus the opening
    note on who labelled when (it names human annotators). tests/test_kits.py checks c4.json."""
    return re.sub(r"\nWritten 11 November.*?\n\n", "\n", md, count=1, flags=re.S)


def c4() -> dict:
    page = (TOOLS / "term_review" / "index.html").read_text(encoding="utf-8")
    items = json.loads(re.search(r"const ITEMS = (\[.*?\]);?\s*\n", page, re.S).group(1))
    gold = json.loads((TOOLS / "term_review" / "gold_sample.json").read_text(encoding="utf-8"))
    assert [i["id"] for i in items] == [g["text_id"] for g in gold["items"]], "clause order differs"
    help_js = re.search(r"const HELP = (\{.*?\});", page, re.S).group(1)
    help_ = dict(re.findall(r'(\w+):"([^"]*)"', help_js))
    flags = ["ambiguous", "discretionary", "undefined_term", "conflicting", "hidden_limitation", "not_a_clause"]
    assert set(flags) == set(help_)
    return {"flags": flags, "help": help_,
            "guideline_md": hub_guideline((ROOT / "docs" / "TERM_LABELS.md").read_text(encoding="utf-8")),
            "items": [{"id": i["id"], "src": i["src"], "text": i["text"]} for i in items]}


def c7() -> dict:
    page = (TOOLS / "letter_review.html").read_text(encoding="utf-8")
    items = []
    for opening, inner in sections(page, "letter"):
        lid = re.search(r'data-id="([^"]+)"', opening).group(1)
        choices = re.findall(r'<input type="radio" name="[^"]*" value="([^"]*)"[^>]*>\s*([^<]*)</label>', inner)
        body = re.sub(r"<fieldset>.*?</fieldset>", "", inner, flags=re.S)
        items.append({"id": lid, "part": 1 if lid.startswith("L") else 2, "html": body,
                      "choices": [[v, label.strip()] for v, label in choices]})
    assert len(items) == 45 and all(len(i["choices"]) in (2, 3) for i in items)
    return {"items": items}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, build in (("c2.json", c2), ("c3.json", c3), ("c4.json", c4), ("c7.json", c7)):
        payload = build()
        write(name, payload)
        print(f"{name}: {len(payload['items'])} items")
    missing = [n for n in ("c1_items.json", "c1_pages.json") if not (OUT / n).exists()]
    if missing:
        sys.exit(f"run scripts/run_r6_compare.py first (missing {missing})")


if __name__ == "__main__":
    main()
