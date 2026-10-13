"""Re-score every A3 health arm on the part of the test set that is not in train.

Found 14 October 2026: the A3 health test document
``GIC__mediclaim__Mediclaim-Book14.pdf`` is a casing-variant copy of the train
document ``GIC__mediclaim__MediClaim-Book14.pdf``. ``dedupe_books.py`` dropped
the variant from ``cio_books/``, but a byte-identical copy came back through
``cio_awards/``. Award ids hash the filename, so the copy's awards got new ids
and every by-id leakage check passed. The split was by document, and these
were two "documents".

This script needs no training and no API call. Every run file stores its
per-example predictions, so each arm is re-scored on three subsets:

    full     the 353 examples as reported
    leaked   test examples whose premise (whitespace-normalised) occurs in train
    clean    the rest

with an award-clustered percentile bootstrap (10,000 resamples) on the clean
subset, and a paired bootstrap for the fine-tuned-minus-prompted gaps the
paper relies on.

    python scripts/audit_a3_leakage.py [--data-root PATH]

``--data-root`` is the checkout holding ``data/processed`` and ``runs`` (both
gitignored, so a worktree may not have them). Writes
``results/a3_leakage_audit.json`` in this checkout.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.runprov import write_json  # noqa: E402

LABELS = ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED")
N_BOOT = 10_000
SEED = 20261014


def norm(text: str) -> str:
    return " ".join(text.split())


def macro_f1(gold: np.ndarray, pred: np.ndarray) -> float:
    scores = []
    for lab in LABELS:
        tp = np.sum((gold == lab) & (pred == lab))
        fp = np.sum((gold != lab) & (pred == lab))
        fn = np.sum((gold == lab) & (pred != lab))
        denom = 2 * tp + fp + fn
        scores.append(2 * tp / denom if denom else 0.0)
    return float(np.mean(scores))


def load_arms(data_root: Path) -> dict[str, dict[int, dict[str, str]]]:
    """arm label -> seed -> {example_id: prediction}. Seeded runs only."""
    arms: dict[str, dict[int, dict[str, str]]] = defaultdict(dict)
    for f in sorted((data_root / "runs" / "a3").glob("*.json")):
        run = json.loads(f.read_text(encoding="utf-8"))
        if not str(run.get("stage", "")).startswith("ombudsman") or run.get("seed") is None:
            continue
        label = run["model"].split("/")[-1] + (" +CNLI" if "after" in run["stage"] else "")
        arms[label][run["seed"]] = dict(zip(run["example_ids"], run["predictions"],
                                            strict=True))
    prompted = json.loads((data_root / "runs" / "a3_llm" / "results.json")
                          .read_text(encoding="utf-8"))
    for arm in prompted:
        # An unparsed answer counts as wrong, as in the original scoring.
        arms[arm["arm"]][0] = {p["example_id"]: p["pred"] or "UNPARSED"
                               for p in arm["predictions"]}
    return arms


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", type=Path, default=ROOT)
    args = ap.parse_args()
    split = args.data_root / "data" / "processed" / "a3_entailment"

    def rows(name):
        return [json.loads(x) for x in (split / f"{name}.jsonl").read_text(
            encoding="utf-8").splitlines() if x.strip()]

    train, test = rows("train"), rows("test")
    train_premises = {norm(r["premise"]) for r in train}
    train_triples = {(norm(r["premise"]), norm(r["hypothesis"]), r["label"]) for r in train}
    leaked_ids = {r["example_id"] for r in test if norm(r["premise"]) in train_premises}
    exact_ids = {r["example_id"] for r in test
                 if (norm(r["premise"]), norm(r["hypothesis"]), r["label"]) in train_triples}
    by_doc: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for r in test:
        by_doc[r["source_doc"]][0] += 1
        by_doc[r["source_doc"]][1] += r["example_id"] in leaked_ids

    gold = {r["example_id"]: r["label"] for r in test}
    award = {r["example_id"]: r["award_id"] for r in test}
    subsets = {
        "full": [r["example_id"] for r in test],
        "leaked": [r["example_id"] for r in test if r["example_id"] in leaked_ids],
        "clean": [r["example_id"] for r in test if r["example_id"] not in leaked_ids],
    }
    clean = subsets["clean"]
    clean_awards = sorted({award[e] for e in clean})
    members = {a: [e for e in clean if award[e] == a] for a in clean_awards}
    rng = np.random.default_rng(SEED)
    draws = [rng.integers(0, len(clean_awards), len(clean_awards)) for _ in range(N_BOOT)]

    def boot_ids(draw):
        return [e for i in draw for e in members[clean_awards[i]]]

    arms = load_arms(args.data_root)

    def scores(arm, ids):
        """Seed-mean macro-F1 and accuracy of an arm on a list of example ids."""
        g = np.array([gold[e] for e in ids])
        f1s, accs = [], []
        for preds in arms[arm].values():
            p = np.array([preds[e] for e in ids])
            f1s.append(macro_f1(g, p))
            accs.append(float(np.mean(g == p)))
        return float(np.mean(f1s)), float(np.mean(accs))

    out_arms = {}
    boot_f1: dict[str, np.ndarray] = {}
    for arm in arms:
        entry = {"seeds": sorted(arms[arm])}
        for name, ids in subsets.items():
            f1, acc = scores(arm, ids)
            entry[name] = {"n": len(ids), "macro_f1": round(f1, 4), "accuracy": round(acc, 4)}
        samples = np.array([scores(arm, boot_ids(d))[0] for d in draws])
        boot_f1[arm] = samples
        lo, hi = np.percentile(samples, [2.5, 97.5])
        entry["clean"]["macro_f1_ci"] = [round(float(lo), 4), round(float(hi), 4)]
        entry["drop_full_to_clean"] = round(entry["clean"]["macro_f1"] - entry["full"]["macro_f1"], 4)
        out_arms[arm] = entry
        print(f"{arm:<28} full {entry['full']['macro_f1']:.3f}  leaked "
              f"{entry['leaked']['macro_f1']:.3f}  clean {entry['clean']['macro_f1']:.3f} "
              f"[{lo:.3f}, {hi:.3f}]")

    finetuned = [a for a in arms if "@" not in a]
    prompted = [a for a in arms if "@" in a]
    comparisons = []
    for a in finetuned:
        for b in prompted:
            diff = boot_f1[a] - boot_f1[b]
            lo, hi = np.percentile(diff, [2.5, 97.5])
            point = out_arms[a]["clean"]["macro_f1"] - out_arms[b]["clean"]["macro_f1"]
            comparisons.append({"comparison": f"{a} - {b}", "subset": "clean",
                                "diff": round(point, 4),
                                "ci": [round(float(lo), 4), round(float(hi), 4)],
                                "excludes_zero": bool(lo > 0 or hi < 0)})
    for a in finetuned:
        for b in finetuned:
            if a < b:
                diff = boot_f1[a] - boot_f1[b]
                lo, hi = np.percentile(diff, [2.5, 97.5])
                point = out_arms[a]["clean"]["macro_f1"] - out_arms[b]["clean"]["macro_f1"]
                comparisons.append({"comparison": f"{a} - {b}", "subset": "clean",
                                    "diff": round(point, 4),
                                    "ci": [round(float(lo), 4), round(float(hi), 4)],
                                    "excludes_zero": bool(lo > 0 or hi < 0)})

    payload = {
        "leakage": {
            "test_examples": len(test),
            "premise_in_train": len(leaked_ids),
            "exact_triple_in_train": len(exact_ids),
            "test_awards": len({r["award_id"] for r in test}),
            "awards_with_leaked_premise": len({award[e] for e in leaked_ids}),
            "clean_examples": len(clean),
            "clean_awards": len(clean_awards),
            "by_test_document": {d: {"examples": n, "premise_in_train": k}
                                 for d, (n, k) in sorted(by_doc.items())},
            "cause": ("GIC__mediclaim__Mediclaim-Book14.pdf (test) is a casing variant "
                      "of GIC__mediclaim__MediClaim-Book14.pdf (train)"),
        },
        "arms": out_arms,
        "comparisons_clean": comparisons,
        "bootstrap": {"resamples": N_BOOT, "cluster": "award", "seed": SEED,
                      "note": "seed-mean over the arm's seeds on each resample; "
                              "prompted arms have one run"},
    }
    write_json(ROOT / "results" / "a3_leakage_audit.json", payload,
               script=__file__, seed=SEED,
               inputs=[split / "train.jsonl", split / "test.jsonl"])
    print(f"\nleaked {len(leaked_ids)}/{len(test)} (exact triples {len(exact_ids)}); "
          f"clean {len(clean)} examples in {len(clean_awards)} awards")


if __name__ == "__main__":
    main()
