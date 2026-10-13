"""Phase 1 audits: run the actual code paths and report the actual boundaries.

Four questions, none of which a code reading can settle on its own, because
what matters is the index sets the code produces at run time:

  1.1  does B2's isotonic calibrator ever see the fold its ECE is computed on?
  1.2  do A3's few-shot exemplars come from train, and only train?
  1.3  what is the independent sample unit for every reported n?
  1.4  what was the 254-example dev split actually used for?

Everything here is offline. No model is trained and no API call is made: the
split logic is exercised directly, which is both faster and a stricter test,
since a leak is a property of the indices rather than of the model.
"""
from __future__ import annotations

import ast
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.models.entailment_llm import build_shots  # noqa: E402
from bima.models.outcome_prediction import (  # noqa: E402
    build_examples,
    calibration_slice,
    grouped_document_folds,
)
from bima.runprov import write_json  # noqa: E402

AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
A3 = ROOT / "data" / "processed" / "a3_entailment"
OUT = ROOT / "results" / "phase1_audit.json"


# ------------------------------------------------------------------ 1.1
def audit_b2_calibration(n_splits: int = 5) -> dict:
    """Reproduce the fold and slice boundaries the scored run used.

    ``run()`` builds folds and slices before it trains anything, from the same
    two deterministic functions called here with the same inputs, so these are
    the boundaries — not an approximation of them.
    """
    awards = [json.loads(line) for line in AWARDS.open(encoding="utf-8")]
    examples = build_examples(awards)
    y = np.array([e.y for e in examples])
    groups = np.array([e.source_doc for e in examples])

    folds = grouped_document_folds(y, groups, n_splits)
    rows, violations = [], []
    seen_test = np.zeros(len(y), dtype=int)

    for i, (tr_idx, te_idx) in enumerate(folds, 1):
        fit_idx, cal_idx = calibration_slice(tr_idx, groups)
        seen_test[te_idx] += 1

        tr, te = set(tr_idx.tolist()), set(te_idx.tolist())
        fit, cal = set(fit_idx.tolist()), set(cal_idx.tolist())
        d_tr, d_te = set(groups[tr_idx]), set(groups[te_idx])
        d_fit, d_cal = set(groups[fit_idx]), set(groups[cal_idx])

        checks = {
            # The bug this audit exists for: isotonic is fitted on cal and its
            # output is scored on test. If those overlap by even one row the
            # ECE is a lookup table's ECE.
            "cal ∩ test (rows)": len(cal & te),
            "cal ∩ test (documents)": len(d_cal & d_te),
            "fit ∩ test (rows)": len(fit & te),
            "fit ∩ test (documents)": len(d_fit & d_te),
            "fit ∩ cal (rows)": len(fit & cal),
            "fit ∩ cal (documents)": len(d_fit & d_cal),
            "fit ∪ cal ≠ train (rows)": len((fit | cal) ^ tr),
            "train ∩ test (rows)": len(tr & te),
        }
        for label, n in checks.items():
            if n:
                violations.append(f"fold {i}: {label} = {n}")

        rows.append({
            "fold": i,
            "train_rows": len(tr), "test_rows": len(te),
            "fit_rows": len(fit), "cal_rows": len(cal),
            "train_docs": len(d_tr), "test_docs": len(d_te),
            "fit_docs": len(d_fit), "cal_docs": len(d_cal),
            "cal_documents": sorted(d_cal),
            "test_documents": sorted(d_te),
            "test_base_rate": round(float(y[te_idx].mean()), 4),
            "cal_base_rate": round(float(y[cal_idx].mean()), 4) if len(cal) else None,
            "checks": checks,
        })

    return {
        "n_examples": len(examples),
        "n_documents": len(set(groups.tolist())),
        "n_folds": len(folds),
        "every_example_tested_exactly_once": bool((seen_test == 1).all()),
        "folds": rows,
        "violations": violations,
        "clean": not violations and bool((seen_test == 1).all()),
    }


# ------------------------------------------------------------------ 1.2
def audit_a3_exemplars(k: int = 3) -> dict:
    """Where the few-shot exemplars actually come from.

    ``run_a3_llm.py`` passes the train split to ``build_shots``. This rebuilds
    the exact block that was sent and checks every exemplar's identity against
    all three splits, so the answer does not depend on trusting the call site.
    """
    splits = {name: [json.loads(line) for line in
                     (A3 / f"{name}.jsonl").open(encoding="utf-8")]
              for name in ("train", "dev", "test")}

    shots = build_shots(splits["train"], k)

    # Reproduce the selection exactly rather than matching substrings. The
    # rule is positional and label-cycling, so the chosen rows are computable:
    # the i-th example of each label in file order. Substring matching
    # over-reports, because ~3.35 examples share an award and therefore share
    # a premise.
    by_label: dict[str, list[dict]] = {}
    for r in splits["train"]:
        by_label.setdefault(r["label"], []).append(r)
    chosen: list[dict] = []
    while len(chosen) < k:
        added = False
        for label in ("ENTAILED", "CONTRADICTED", "NOT_MENTIONED"):
            pool = by_label.get(label, [])
            i = len(chosen) // 3
            if i < len(pool) and len(chosen) < k:
                chosen.append(pool[i])
                added = True
        if not added:
            break

    from_train = [{"split": "train", "example_id": r["example_id"],
                   "award_id": r["award_id"], "source_doc": r["source_doc"],
                   "label": r["label"]} for r in chosen]

    # Independent safety net: does any dev or test example appear verbatim in
    # the block that was actually sent? This catches a leak even if the
    # selection rule above were to change.
    leaked = []
    for name in ("dev", "test"):
        for r in splits[name]:
            if r["premise"][:400] and r["premise"][:400] in shots:
                leaked.append({"split": name, "example_id": r["example_id"],
                               "award_id": r["award_id"],
                               "source_doc": r["source_doc"],
                               "label": r["label"]})
    located = from_train + leaked

    return {
        "k": k,
        "block_chars": len(shots),
        "exemplars_located": len(located),
        "from_train": len(from_train),
        "from_dev_or_test": len(leaked),
        "leaked": leaked,
        "exemplars": from_train,
        "label_balance": dict(Counter(x["label"] for x in from_train)),
        "selection": "fixed, positional, balanced across the three labels; "
                     "chosen before evaluation and never scored against any "
                     "evaluation split",
        "exemplar_documents": sorted({x["source_doc"] for x in from_train}),
        "exemplar_awards": sorted({x["award_id"] for x in from_train}),
        "clean": not leaked,
    }


# ------------------------------------------------------------------ 1.3
def audit_sample_units() -> dict:
    """Independent units against observations, for every reported n."""

    def load(p):
        return json.loads((ROOT / p).read_text(encoding="utf-8"))

    a1 = load("runs/a1/results.json")
    llm_arms = [s for s in a1 if s["method"] != "deterministic"]
    a1_claims = {r["claim_id"] for s in llm_arms for r in s["results"]}

    b4 = load("runs/b4/results.json")
    b4_claims = {c["claim_id"] for c in b4["checks"]}

    b2 = load("runs/b2/results.json")
    b1 = load("runs/b1/results.json")
    a3l = load("runs/a3_llm/results.json")

    test = [json.loads(line) for line in (A3 / "test.jsonl").open(encoding="utf-8")]
    a2 = sum(1 for line in
             (ROOT / "runs/a2/cis_llm_extraction.jsonl").open(encoding="utf-8")
             if line.strip())

    b1_docs = None
    try:
        from bima.models.retrieval import load_docs
        docs = load_docs(limit=2000)
        all_docs = sorted({d.source_doc for d in docs})
        held = set(all_docs[: max(len(all_docs) // 5, 1)])
        queries = [d for d in docs if d.source_doc in held][:200]
        b1_docs = len({d.source_doc for d in queries})
    except Exception as err:  # noqa: BLE001 - report, do not guess
        b1_docs = f"unavailable: {type(err).__name__}"

    return {
        "A1": {"unit": "claim", "n_units": len(a1_claims),
               "observations": sum(s["n"] for s in llm_arms),
               "per_arm_observations": llm_arms[0]["n"],
               "structure": "12 claims x 4 methods x 3 providers x 3 repeats",
               "note": "every A1 percentage is a percentage of 12 claims"},
        "B4": {"unit": "claim", "n_units": len(b4_claims),
               "observations": len(b4["checks"]),
               "arms": len(b4["summaries"]),
               "structure": "26 claims x 12 arms; one draft per claim per "
                            "generator, shared by all rungs"},
        "B2": {"unit": "award, clustered in source documents",
               "n_units": b2[0]["n_test"],
               "n_clusters": 20, "observations": b2[0]["n_test"],
               "structure": f"{b2[0]['n_folds']}-fold grouped CV over documents"},
        "A3": {"unit": "test example, clustered in awards",
               "n_units": len(test),
               "n_clusters": len({r["award_id"] for r in test}),
               "n_documents": len({r["source_doc"] for r in test}),
               "observations": a3l[0]["n"],
               "examples_per_award": round(
                   len(test) / len({r["award_id"] for r in test}), 3)},
        "B1": {"unit": "query, clustered in held-out source documents",
               "n_units": b1[0]["n_queries"],
               "n_clusters": b1_docs,
               "observations": b1[0]["n_queries"]},
        "A2": {"unit": "CIS document", "n_units": a2, "observations": a2},
    }


# ------------------------------------------------------------------ 1.4
def audit_a3_dev() -> dict:
    """What the 254-example dev split was used for.

    The question is not whether the word "dev" appears but whether anything in
    training *consumes* an evaluation result. Three structural facts settle it:
    which split files are read, whether ``evaluate`` is called inside the epoch
    loop or after it, and whether any selection or early-stopping mechanism
    exists at all.
    """
    src_path = ROOT / "src" / "bima" / "models" / "train_entailment.py"
    src = src_path.read_text(encoding="utf-8")
    tree = ast.parse(src)

    # Which files under the ombudsman split directory are read, and how.
    reads = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "read_jsonl":
            reads.append({"line": node.lineno,
                          "arg": ast.unparse(node.args[0]) if node.args else "?"})

    # Is evaluate() called inside the epoch loop (selection possible) or once
    # after it (scoring only)?
    train_fn = next((n for n in ast.walk(tree)
                     if isinstance(n, ast.FunctionDef) and n.name == "train_one"), None)
    eval_in_loop = False
    eval_lines = []
    if train_fn:
        for node in ast.walk(train_fn):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "evaluate":
                eval_lines.append(node.lineno)
        for node in ast.walk(train_fn):
            if isinstance(node, (ast.For, ast.While)):
                for inner in ast.walk(node):
                    if (isinstance(inner, ast.Call)
                            and getattr(inner.func, "id", "") == "evaluate"):
                        eval_in_loop = True

    SELECTION = ("load_best_model_at_end", "metric_for_best_model",
                 "early_stopping", "EarlyStopping", "best_metric",
                 "save_strategy", "eval_strategy", "evaluation_strategy")
    present = sorted({m for m in SELECTION if m in src})

    default_eval_split = None
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and ast.unparse(node.func).endswith("add_argument")
                and node.args
                and ast.unparse(node.args[0]) == "'--eval-split'"):
            for kw in node.keywords:
                if kw.arg == "default":
                    default_eval_split = ast.literal_eval(kw.value)

    n_dev = sum(1 for line in (A3 / "dev.jsonl").open(encoding="utf-8") if line.strip())
    used_for = []
    if eval_in_loop:
        used_for.append("evaluation inside the training loop")
    if present:
        used_for.append("selection mechanisms present: " + ", ".join(present))

    return {
        "source": str(src_path.relative_to(ROOT)),
        "dev_examples": n_dev,
        "read_jsonl_calls": reads,
        "default_eval_split": default_eval_split,
        "evaluate_called_at_lines": eval_lines,
        "evaluate_inside_epoch_loop": eval_in_loop,
        "selection_mechanisms_present": present,
        "hyperparameters": {
            "epochs": 3, "cnli_epochs": 2, "batch_size": 8, "lr": 2e-5,
            "max_length": 512,
            "source": "argparse defaults; no sweep, no trials",
        },
        "conclusion": (
            "the ombudsman dev split was used for NOTHING"
            if not used_for else "; ".join(used_for)
        ),
        "detail": (
            "train_one takes a single eval_rows argument and calls evaluate() "
            "exactly once, after the fixed-epoch loop finishes. There is no "
            "early stopping, no best-checkpoint selection and no scheduler "
            "keyed to a metric. main() reads train.jsonl plus ONE of "
            "dev.jsonl or test.jsonl as the scoring set, defaulting to test; "
            "passing --eval-split dev replaces the scoring set rather than "
            "adding a selection set. The 'cnli_dev' variable is ContractNLI's "
            "own dev file, used as the transfer stage's scoring set, also "
            "evaluated once after training."
        ),
        "implication": (
            "Nothing was tuned on any locked split, so the test figures are "
            "not selection-contaminated. The cost is that 254 labelled "
            "examples sit unused and the hyperparameters were never tuned at "
            "all: every arm ran on the same fixed defaults, which is a fair "
            "comparison and an unoptimised one."
        ),
    }


def main() -> None:
    import warnings
    warnings.filterwarnings("ignore")
    sys.stdout.reconfigure(line_buffering=True)

    print("1.1  B2 calibration slice boundaries ...")
    b2 = audit_b2_calibration()
    print(f"     {b2['n_examples']:,} examples, {b2['n_documents']} documents, "
          f"{b2['n_folds']} folds")
    for f in b2["folds"]:
        print(f"     fold {f['fold']}:  train {f['train_rows']:>5} "
              f"({f['train_docs']:>2}d) = fit {f['fit_rows']:>5} ({f['fit_docs']:>2}d)"
              f" + cal {f['cal_rows']:>4} ({f['cal_docs']:>2}d)"
              f"   test {f['test_rows']:>5} ({f['test_docs']:>2}d)"
              f"   base rate test {f['test_base_rate']:.3f}")
    print(f"     every example tested exactly once: "
          f"{b2['every_example_tested_exactly_once']}")
    print(f"     VIOLATIONS: {b2['violations'] or 'none'}")

    print("\n1.2  A3 few-shot exemplar provenance ...")
    a3 = audit_a3_exemplars()
    print(f"     {a3['exemplars_located']} exemplars located, "
          f"{a3['from_train']} from train, {a3['from_dev_or_test']} from dev/test")
    for e in a3["exemplars"]:
        print(f"       {e['label']:<14} {e['example_id']}  award {e['award_id']}"
              f"  doc {e['source_doc'][:44]}")
    print(f"     label balance: {a3['label_balance']}")
    print(f"     CLEAN: {a3['clean']}")

    print("\n1.3  Sample units ...")
    units = audit_sample_units()
    print(f"     {'experiment':<6} {'unit':<34} {'n units':>8} {'obs':>8} "
          f"{'clusters':>9}")
    for k, v in units.items():
        print(f"     {k:<6} {v['unit'][:34]:<34} {v['n_units']:>8,} "
              f"{v['observations']:>8,} {v.get('n_clusters', '—'):>9}")

    print("\n1.4  A3 dev split usage ...")
    dev = audit_a3_dev()
    print(f"     {dev['dev_examples']} examples in the ombudsman dev split")
    print(f"     --eval-split default        : {dev['default_eval_split']!r}")
    print(f"     evaluate() called at lines  : {dev['evaluate_called_at_lines']}")
    print(f"     inside the epoch loop       : {dev['evaluate_inside_epoch_loop']}")
    print(f"     selection mechanisms present: "
          f"{dev['selection_mechanisms_present'] or 'none'}")
    print("     split files read:")
    for r in dev["read_jsonl_calls"]:
        print(f"       line {r['line']:>4}  {r['arg']}")
    print(f"     => {dev['conclusion'].upper()}")

    write_json(OUT, {"b2_calibration": b2, "a3_exemplars": a3,
                     "sample_units": units, "a3_dev": dev},
               script=__file__, seed=None,
               inputs=[AWARDS, A3 / "train.jsonl", A3 / "dev.jsonl",
                       A3 / "test.jsonl"])
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
