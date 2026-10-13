"""Phase 7: the life-line entailment set, and whether A3's transfer holds.

A3 established that InLegalBERT pretrained on ContractNLI matches a model 3.6
times its size on health clause-denial entailment. Whether that is a property
of the task or of the health corpus is unanswered, and the life awards are the
natural test: same forum, same document genre, entirely different law.

**The life line is better suited to this than health was.** 5,930 awards across
**69 source documents**, against health's 3,525 across 20 — so a
document-grouped split leaves far more documents on each side, and the test set
is not three bundles. Non-disclosure under Section 45 of the Insurance Act is
the dominant ground, pleaded in 2,124 of the 2,633 life awards that state one.

The builder is the same one A3 used, with ``lines=("life",)``. Reusing it is
the point: if the life set needed different machinery the comparison would be
between two pipelines rather than between two lines of business.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.eval.entailment import build, summarise  # noqa: E402
from bima.runprov import write_json  # noqa: E402
from bima.schemas.award import DenialGround  # noqa: E402

AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
OUT_DIR = ROOT / "data" / "processed" / "a3_life_entailment"
SEED = 0

#: Grounds that actually arise in life adjudication. Health-only grounds --
#: room rent, sub-limits, non-payable items -- are excluded from the negative
#: sampler, because "the insurer denied this death claim on a room-rent
#: ground" is not a hypothesis any reader would treat as uncertain. Leaving
#: them in would make NOT_MENTIONED trivially separable and inflate every
#: number reported.
LIFE_GROUNDS = {
    DenialGround.NON_DISCLOSURE,
    DenialGround.POLICY_LAPSED,
    DenialGround.PRE_EXISTING_DISEASE,
    DenialGround.FRAUD_FABRICATED_DOCUMENTS,
    DenialGround.POLICY_EXCLUSION,
    DenialGround.OUTSIDE_SCOPE,
    DenialGround.LATE_INTIMATION,
    DenialGround.LATE_SUBMISSION,
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--negatives", type=int, default=2)
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    args = ap.parse_args()

    awards = [json.loads(line) for line in AWARDS.open(encoding="utf-8")]
    life = [a for a in awards if a.get("line") == "life"]
    print(f"{len(life):,} life awards of {len(awards):,} total")

    # Restrict the negative sampler to grounds that arise in life cases.
    import bima.eval.entailment as ent
    original = list(ent.SAMPLEABLE)
    ent.SAMPLEABLE = [g for g in original if g in LIFE_GROUNDS]
    print(f"negative sampler restricted to {len(ent.SAMPLEABLE)} life grounds "
          f"(was {len(original)})")

    examples = build(life, lines=("life",), negatives_per_award=args.negatives)
    ent.SAMPLEABLE = original
    print("\n" + summarise(examples))

    args.out.mkdir(parents=True, exist_ok=True)
    counts = {}
    for split in ("train", "dev", "test"):
        rows = [e for e in examples if e.split == split]
        path = args.out / f"{split}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for ex in rows:
                fh.write(json.dumps(asdict(ex), ensure_ascii=False) + "\n")
        counts[split] = {
            "examples": len(rows),
            "awards": len({e.award_id for e in rows}),
            "documents": len({e.source_doc for e in rows}),
            "labels": dict(Counter(e.label for e in rows)),
            "grounds": dict(Counter(e.ground for e in rows).most_common(6)),
        }
        print(f"  {split:<6} {len(rows):>6} examples  "
              f"{counts[split]['awards']:>5} awards  "
              f"{counts[split]['documents']:>3} docs  {counts[split]['labels']}")

    # The integrity checks that matter, run rather than assumed.
    docs = {s: {e.source_doc for e in examples if e.split == s}
            for s in ("train", "dev", "test")}
    ids = {s: {e.example_id for e in examples if e.split == s}
           for s in ("train", "dev", "test")}
    problems = []
    for a, b in (("train", "dev"), ("train", "test"), ("dev", "test")):
        if docs[a] & docs[b]:
            problems.append(f"{a}/{b} share {len(docs[a] & docs[b])} documents")
        if ids[a] & ids[b]:
            problems.append(f"{a}/{b} share {len(ids[a] & ids[b])} example ids")
    # Between-split checks cannot see a split that repeats itself. Bug 18 hid
    # here for exactly that reason: no pair shared anything, while the test
    # split held 444 rows that were copies of another of its own rows.
    for split in ("train", "dev", "test"):
        rows = [e for e in examples if e.split == split]
        distinct = {e.example_id for e in rows}
        if len(distinct) != len(rows):
            problems.append(
                f"{split} repeats itself: {len(rows)} rows, "
                f"{len(distinct)} distinct example ids")
        triples = {(e.premise, e.hypothesis, e.label) for e in rows}
        if len(triples) != len(rows):
            problems.append(
                f"{split} has {len(rows) - len(triples)} rows identical to "
                f"another row in premise, hypothesis and label")
    print(f"\nsplit integrity: {problems or 'clean - no shared documents or ids'}")

    write_json(args.out / "manifest.json", {
        "line": "life", "n_life_awards": len(life),
        "negatives_per_award": args.negatives,
        "sampleable_grounds": [g.value for g in LIFE_GROUNDS],
        "splits": counts,
        "integrity_problems": problems,
    }, script=__file__, seed=SEED, inputs=[AWARDS])
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()
