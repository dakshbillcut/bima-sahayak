"""B6 item 3: relabel the silver labels for "directly or indirectly" (docs/TERM_LABELS.md, 27 Nov change).

    python scripts/relabel_b6_silver_phrase.py

The pre-registered rule (reports/B6_dicey_terms.md §2.3): the check found that both pre-label
families under-mark ``ambiguous`` on clauses with the phrase, against both annotators, so every
silver clause with the phrase gets ``ambiguous`` = 1; nothing else changes. Reads
``data/benchmarks/b6/silver_{train,dev}.json`` (kept as they are) and writes
``silver_{train,dev}_v2.json`` beside them, plus ``results/b6_silver_v2.json`` (counts, hashes).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = ROOT / "data" / "benchmarks" / "b6"
PHRASE = re.compile(r"directly\s+or\s+indirectly", re.IGNORECASE)
FLAG, VALUE = "ambiguous", 1


def relabel(rows: list[dict]) -> tuple[list[dict], dict]:
    out, changed = [], {"phrase_clauses": 0, "from_0": 0, "from_masked": 0, "already_1": 0}
    for r in rows:
        r = {**r, "labels": dict(r["labels"])}
        if PHRASE.search(r["text"]):
            changed["phrase_clauses"] += 1
            old = r["labels"][FLAG]
            changed["already_1" if old == 1 else "from_0" if old == 0 else "from_masked"] += 1
            r["labels"][FLAG] = VALUE
        out.append(r)
    return out, changed


def main() -> None:
    summary, inputs = {"rule": "ambiguous = 1 on every silver clause matching "
                               r"'directly\s+or\s+indirectly' (case-insensitive)"}, []
    for name in ("silver_train", "silver_dev"):
        src = DATA / f"{name}.json"
        rows = json.loads(src.read_text(encoding="utf-8"))
        new, changed = relabel(rows)
        body = json.dumps(new).encode("utf-8")
        (DATA / f"{name}_v2.json").write_bytes(body)
        summary[name] = {"rows": len(rows), **changed,
                         "sha256_v1": hashlib.sha256(src.read_bytes()).hexdigest(),
                         "sha256_v2": hashlib.sha256(body).hexdigest()}
        inputs.append(src)
    write_json(ROOT / "results" / "b6_silver_v2.json", summary, script=__file__, inputs=inputs)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
