"""Turn answers saved in the hand-check hub (artifact B6GQvc1JQTX7LXVxfu8hCJ) into the CSVs
the existing importers read.

Pull first, as the owner, with the ArtifactData tool, ``list`` and ``out_dir``, one call per
collection ``reviews/<person id>/<check>`` (and ``reviews/<person id>/meta`` for the name
the person picked). That writes ``<dump>/reviews/<id>/<check>/<item>.json``. Then

    python scripts/handcheck_answers_to_csv.py <dump> <out folder>

writes, per person (by the name they picked, else their id):

* C1 ``r6_review_<name>.csv``        -> scripts/import_r6_review.py
* C2 ``results_<name>.csv``          -> scripts/import_c2_handcheck.py
* C3 ``results_<name>.csv``          -> scripts/import_handcalc.py
* C4 ``term_labels_<name>.csv``      -> scripts/import_term_review.py
* C7 ``letter_review_<name>.csv``    (letter, answer, note)

Each check's CSV goes in ``<out>/<check>/``. Blindness: for C3 and C4, do not open one
person's CSV until both people have finished (AGENT_B_MSG_HANDCHECKS.md section 3).
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["ambiguous", "discretionary", "undefined_term", "conflicting", "hidden_limitation", "not_a_clause"]


def body(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    return d.get("data", d) if isinstance(d, dict) else {}


def slug(s: str) -> str:
    return re.sub(r"\W+", "_", s).strip("_") or "unknown"


def rows_for(kit: str, docs: dict[str, dict], hub: Path) -> tuple[list[str], list[list]]:
    if kit == "c1":
        items = json.loads((hub / "c1_items.json").read_text(encoding="utf-8"))
        meta = {i["id"]: i for i in items}
        return (["item_id", "policy", "field", "answer", "value", "note"],
                [[k, meta[k]["policy"], meta[k]["field"], d.get("answer", ""), d.get("value", ""), d.get("note", "")]
                 for k, d in docs.items() if k in meta])
    if kit == "c2":
        users = json.loads((hub / "c2.json").read_text(encoding="utf-8"))["items"]
        out = []
        for u in users:
            d = docs.get(u["id"])
            if not d:
                continue
            for n, r in enumerate(u["rates"]):
                out.append([u["id"], r, d.get(f"pays_{r}", ""), (d.get("minutes") or 12) if n == 0 else "",
                            d.get("note", "") if n == 0 else ""])
        return ["user_id", "room_rate_per_day", "policy_pays_rupees", "minutes", "notes"], out
    if kit == "c3":
        # minutes: the sheet's printed estimate when none was recorded (owner's decision, 26 Nov)
        est = {i["id"]: i.get("minutes") for i in json.loads((hub / "c3.json").read_text(encoding="utf-8"))["items"]}
        return (["claim_id", "final_payable_rupees", "minutes", "repudiated", "notes"],
                [[k, d.get("payable", ""), d.get("minutes") or est.get(k) or "", "yes" if d.get("repudiated") else "no",
                  "; ".join(x for x in (f"ground: {d['ground']}" if d.get("ground") else "", d.get("note", "")) if x)]
                 for k, d in docs.items()])
    if kit == "c4":
        head = ["text_id", *FLAGS, *[f + "_span" for f in FLAGS if f != "not_a_clause"], "note"]
        return head, [[k, *[1 if (d.get("flags") or {}).get(f) else 0 for f in FLAGS],
                       *[(d.get("spans") or {}).get(f, "") for f in FLAGS if f != "not_a_clause"], d.get("note", "")]
                      for k, d in docs.items() if d.get("saved")]
    if kit == "c7":
        return ["letter", "answer", "note"], [[k, d.get("answer", ""), d.get("note", "")] for k, d in docs.items()]
    raise ValueError(kit)


NAMES = {"c1": "r6_review_{}.csv", "c2": "results_{}.csv", "c3": "results_{}.csv",
         "c4": "term_labels_{}.csv", "c7": "letter_review_{}.csv"}


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    dump, out = Path(sys.argv[1]), Path(sys.argv[2])
    hub = ROOT / "tools" / "handchecks"
    people = sorted(p for p in (dump / "reviews").iterdir() if p.is_dir())
    for person in people:
        me = person / "meta" / "me.json"
        name = slug(body(me).get("label", "")) if me.exists() else person.name
        for kit, pattern in NAMES.items():
            folder = person / kit
            if not folder.is_dir():
                continue
            # key by the item id saved inside each answer (file names swap ':' for '~')
            docs = {b.get("item") or f.stem.replace("~", ":"): b
                    for f in sorted(folder.glob("*.json")) for b in [body(f)]}
            head, rows = rows_for(kit, docs, hub)
            target = out / kit / pattern.format(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(head)
                w.writerows(rows)
            print(f"{target}: {len(rows)} rows")


if __name__ == "__main__":
    main()
