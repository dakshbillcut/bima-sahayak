"""B8 item 2: two people re-check the V1 rule detectors (tools/b8_detectors/).

The V1 precision figures (D1 49/50, D2-D4 50/50) were judged by rules the
agent wrote, and the D3 check was circular (B1 answers, Q14). Here every hit
comes from the **production** detector logic in
``bima.parsing.dispute_signals`` over the health wordings, 50 per detector
sampled at seed 20261116, and two people judge each one: is this a correct
hit? Each item shows the detector's claim, the passage, and what is needed to
check it (D1: the document's defined terms; D3: the document's clause
numbers). Importer: ``scripts/import_b8_kits.py detectors a.csv b.csv``.

    BIMA_DATA_ROOT=<data checkout> python scripts/build_b8_detector_kit.py
"""
from __future__ import annotations

import html
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.eval.kits import build_page  # noqa: E402
from bima.parsing import dispute_signals as ds  # noqa: E402
from bima.parsing.wording_parser import _page_texts  # noqa: E402
from bima.reference.exclusions import STANDARD_EXCLUSIONS  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
WORDINGS = DATA / "data" / "raw" / "health_wordings"
OUT = ROOT / "tools" / "b8_detectors"
SEED, PER = 20261116, 50

QUESTION = {
    "D1": "The detector says <b>{term}</b> is a term used in this wording that its Definitions "
          "section does not define. Is that right: is it a term of the policy (not a heading or a "
          "name) and absent from the defined terms listed below?",
    "D2": "The detector says this passage gives the insurer <b>discretion or opinion</b> ({kind}). "
          "Is that right: does the highlighted wording let the insurer's own judgement decide "
          "something?",
    "D3": "The detector says the reference to <b>clause {number}</b> points to a clause number "
          "that does not exist in this document. Is that right? (The document's clause numbers "
          "are listed below.)",
    "D4": "The detector says this wording restates the subject of IRDAI standard exclusion "
          "<b>{code} ({title})</b> without citing the code {code}. Is that right?",
}


def ctx(text: str, start: int, end: int, pad: int = 250) -> str:
    a, b = max(0, start - pad), min(len(text), end + pad)
    return (html.escape(" ".join(text[a:start].split())) + " <mark>"
            + html.escape(" ".join(text[start:end].split())) + "</mark> "
            + html.escape(" ".join(text[end:b].split())))


def main() -> None:
    titles = {e.code: e.title for e in STANDARD_EXCLUSIONS}
    hits: dict[str, list[dict]] = {k: [] for k in ("D1", "D2", "D3", "D4")}
    for pdf in sorted(WORDINGS.glob("*.pdf")):
        try:
            pages, _ = _page_texts(pdf)
        except Exception:  # noqa: BLE001 - unreadable PDFs are skipped, as in V1
            continue
        text = "\n".join(pages)
        if len(text) <= 5000:
            continue
        doc = pdf.name
        sig = ds.analyse(text, doc, titles)
        span = ds._definitions_span(text)
        defined = sorted({m.group("term").strip() for m in
                          ds.DEFINED_TERM.finditer(text[span[0]:span[1]])}) if span else []
        for term in sig.undefined_examples:
            m = re.search(re.escape(term), text, re.I)
            if m:
                hits["D1"].append({"doc": doc, "term": term, "ctx": ctx(text, m.start(), m.end()),
                                   "extra": "Defined terms: " + "; ".join(defined[:120])})
        for name, pattern in ds.DISCRETION_PATTERNS:
            for m in pattern.finditer(text):
                hits["D2"].append({"doc": doc, "kind": name, "ctx": ctx(text, m.start(), m.end())})
        heads = list(ds.CLAUSE_HEADING.finditer(text))
        known = {h.group("num") for h in heads}
        for i, h in enumerate(heads):
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            for ref in ds.CLAUSE_REFERENCE.finditer(text, h.end(), end):
                t = ref.group("num")
                if t != h.group("num") and t not in known:
                    hits["D3"].append({"doc": doc, "number": t,
                                       "ctx": ctx(text, ref.start(), ref.end()),
                                       "extra": "Clause numbers in this document: "
                                       + ", ".join(sorted(known, key=lambda x: [
                                           int(p) for p in re.findall(r"\d+", x)])[:400])})
        for entry in sig.duplicated_standard:
            code = entry.split(":")[0].strip()
            key = titles.get(code, "").lower().split("(")[0].strip()
            m = re.search(re.escape(key), text, re.I) if key else None
            if m:
                hits["D4"].append({"doc": doc, "code": code, "title": titles[code],
                                   "ctx": ctx(text, m.start(), m.end())})
    rng = random.Random(SEED)
    items, manifest = [], {"seed": SEED, "pool": {k: len(v) for k, v in hits.items()}, "items": []}
    for det, pool in hits.items():
        for n, h in enumerate(rng.sample(pool, min(PER, len(pool)))):
            iid = f"{det}-{n:02d}"
            q = QUESTION[det].format(**{k: html.escape(str(v)) for k, v in h.items()})
            items.append({"id": iid, "html": f"<p class='muted'>{det} &middot; {html.escape(h['doc'])}"
                          f"</p><p>{q}</p><div class='text'>{h['ctx']}</div>"
                          + (f"<p class='muted'>{html.escape(h['extra'])}</p>" if "extra" in h else "")})
            manifest["items"].append({"id": iid, "detector": det, "doc": h["doc"],
                                      **{k: v for k, v in h.items() if k in ("term", "kind", "number", "code")}})
    rng.shuffle(items)
    intro = ("<p>Check whether each automatic <b>detector hit</b> in a health policy wording is "
             "correct. 200 hits: 50 from each of four detectors (undefined terms, discretion, "
             "references to missing clauses, restated standard exclusions). Answer <b>yes</b> "
             "(correct hit), <b>no</b> (false hit) or <b>can't tell</b> from what is shown.</p>"
             "<p>Work alone; do not compare answers with the other checker until both files are "
             "in. <b>Time:</b> about 30 seconds a hit, so about 1.5 to 2 hours.</p>")
    build_page(OUT / "index.html", kit="b8_detectors", title="Detector hit check",
               intro_html=intro, items=items,
               choices=[("yes", "Yes, a correct hit"), ("no", "No, a false hit"),
                        ("cant_tell", "Can't tell from what is shown")])
    (OUT / "kit.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"{len(items)} items; pools {manifest['pool']}")


if __name__ == "__main__":
    main()
