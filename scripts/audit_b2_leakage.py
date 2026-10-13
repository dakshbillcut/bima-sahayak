"""Audit the B2 setup for leakage and for a misleading test split.

Two things about the first B2 run demanded checking before any of it could be
reported:

  * the majority baseline scored 0.812 accuracy while the *training* base rate
    was 42% allowed. A test split that skewed means document-level splitting
    put homogeneous bundles on one side, and every headline number is then
    about the split rather than the model.
  * 0.917 accuracy on legal outcome prediction is far above what this task
    should permit. That is the signature of the verdict surviving into the
    features.

This script answers both directly rather than by argument.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from bima.models.outcome_prediction import assign_splits, build_examples  # noqa: E402

#: Phrases that state or strongly imply the holding. If these survive into a
#: premise, the model is reading the answer.
VERDICT_PHRASES = [
    r"complaint\s+is\s+(?:hereby\s+)?(?:dismissed|allowed)",
    r"complaint\s+stands?\s+dismissed",
    r"repudiation\s+(?:is|was)\s+(?:upheld|set\s+aside)",
    r"award\s*/\s*order",
    r"complain(?:t|ant)\s+fails?\s+to\s+succeed",
    r"complaint\s+succeeds",
    r"directed\s+to\s+(?:pay|settle)",
    r"in\s+the\s+result",
    r"no\s+relief",
    r"i\s+(?:hereby\s+)?(?:hold|direct)",
    r"decision\s+of\s+the\s+respondent\s+.{0,40}(?:upheld|set\s+aside)",
]
VERDICT_RE = re.compile("|".join(VERDICT_PHRASES), re.I)


def main() -> None:
    awards = [json.loads(x) for x in
              (ROOT / "data/processed/awards.jsonl").open(encoding="utf-8")]
    # drop_leaked=False: the audit must see the leaks the pipeline filters out.
    examples = build_examples(awards, drop_leaked=False)
    assign_splits(examples)
    train = [e for e in examples if e.split == "train"]
    test = [e for e in examples if e.split == "test"]

    print("=" * 68)
    print("1. IS THE TEST SPLIT REPRESENTATIVE?")
    print("=" * 68)
    for name, rows in (("train", train), ("test", test)):
        y = np.array([e.y for e in rows])
        print(f"  {name:<6} n={len(rows):5d}  allowed={y.mean():6.1%}  "
              f"majority-class accuracy={max(y.mean(), 1 - y.mean()):.3f}")

    print(f"\n  train documents: {len({e.source_doc for e in train})}")
    print(f"  test documents:  {len({e.source_doc for e in test})}")

    print("\n  per-document outcome homogeneity in TEST:")
    by_doc: dict[str, list[int]] = {}
    for e in test:
        by_doc.setdefault(e.source_doc, []).append(e.y)
    for doc, ys in sorted(by_doc.items(), key=lambda kv: -len(kv[1]))[:10]:
        arr = np.array(ys)
        print(f"    {doc[:52]:<54} n={len(ys):4d} allowed={arr.mean():5.1%}")

    print("\n" + "=" * 68)
    print("2. DOES THE VERDICT SURVIVE INTO THE PREMISE?")
    print("=" * 68)
    leaked = [e for e in examples if VERDICT_RE.search(e.premise)]
    print(f"  premises containing a verdict phrase: {len(leaked)}/{len(examples)} "
          f"({len(leaked) / len(examples):.1%})")

    hits = Counter()
    for e in leaked:
        for m in VERDICT_RE.finditer(e.premise):
            hits[re.sub(r"\s+", " ", m.group(0).lower())[:44]] += 1
    print("\n  most common leaked phrases:")
    for phrase, n in hits.most_common(12):
        print(f"    {n:5d}  {phrase!r}")

    print("\n  leakage rate by label:")
    # Leakage rate against label, which is what actually matters.
    for label, name in ((1, "allowed"), (0, "dismissed")):
        subset = [e for e in examples if e.y == label]
        n_leak = sum(1 for e in subset if VERDICT_RE.search(e.premise))
        print(f"    {name:<10} {n_leak:5d}/{len(subset):5d}  {n_leak / len(subset):5.1%}")

    print("\n" + "=" * 68)
    print("3. HOW MUCH OF THE SCORE IS THE LEAK WORTH?")
    print("=" * 68)
    clean = [e for e in examples if not VERDICT_RE.search(e.premise)]
    y = np.array([e.y for e in clean])
    print(f"  leak-free examples: {len(clean)}/{len(examples)} "
          f"({len(clean) / len(examples):.1%})")
    if len(clean):
        print(f"  their base rate:    allowed={y.mean():.1%}")
    print("\n  -> rerun B2 restricted to leak-free premises; any accuracy that")
    print("     survives that restriction is real.")


if __name__ == "__main__":
    main()
