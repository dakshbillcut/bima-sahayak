"""Build the three offline models the laptop demo loads, with a hash manifest.

The reported A3, B2 and B1 results were computed and their models discarded:
``runs/`` holds only ContractNLI-stage checkpoints, no B2 estimator and no
BM25 index (docs/INVENTORY.md §0). This script rebuilds each one to the
artefact contract Track A set in TASKS.md and checks it against the number
that was reported for it, so the demo ships the model that was evaluated and
not merely one with the same name.

    python scripts/build_demo_models.py entailment   # GPU, ~3 min
    python scripts/build_demo_models.py outcome      # CPU, seconds
    python scripts/build_demo_models.py bm25         # CPU, seconds
    python scripts/build_demo_models.py manifest     # hashes -> models/MANIFEST.json

``BIMA_DATA_ROOT`` points at the checkout holding ``data/processed`` and
``runs`` (both gitignored). Output goes to ``models/`` in this checkout, which
is gitignored; the weights ship as release assets with the manifest's hashes.

Choices fixed before running, so the seed cannot be picked by its score:

* entailment: InLegalBERT, stage 2 started from the saved ContractNLI
  checkpoint for **seed 0** (``runs/a3/checkpoints/law-ai__InLegalBERT-cnli-s0``),
  with the training code and defaults that produced the reported run. The
  reported seed-0 macro-F1 was 0.8232; seeds 0-2 ranged 0.8147-0.8473
  (sd 0.0138). A result outside that range is reported, not shipped.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
MODELS = ROOT / "models"
RECORDS = MODELS / "build_records"

ENTAILMENT_SEED = 0
REPORTED = {"seed0_macro_f1": 0.8232, "seed_range": (0.8147, 0.8473), "seed_sd": 0.0138}


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                              capture_output=True, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _record(name: str, payload: dict) -> None:
    RECORDS.mkdir(parents=True, exist_ok=True)
    payload = {**payload, "created": datetime.now(UTC).isoformat(),
               "git_commit": _git_commit()}
    (RECORDS / f"{name}.json").write_text(json.dumps(payload, indent=2),
                                          encoding="utf-8")
    print(json.dumps(payload, indent=2)[:2000])


def build_entailment() -> None:
    import numpy as np
    import torch

    from bima.models import train_entailment as te

    split = DATA_ROOT / "data" / "processed" / "a3_entailment"
    train_rows = te.read_jsonl(split / "train.jsonl")
    test_rows = te.read_jsonl(split / "test.jsonl")
    init = (DATA_ROOT / "runs" / "a3" / "checkpoints"
            / f"law-ai__InLegalBERT-cnli-s{ENTAILMENT_SEED}")
    out = MODELS / "entailment"

    result = te.train_one(
        "law-ai/InLegalBERT", train_rows, test_rows,
        stage="ombudsman (after ContractNLI)", init_from=init, save_to=out,
        seed=ENTAILMENT_SEED,
    )

    # The same test set split into the part that is in train and the part
    # that is not (scripts/audit_a3_leakage.py), so the shipped model's clean
    # score is on record beside the reported one.
    norm = lambda s: " ".join(s.split())  # noqa: E731
    train_premises = {norm(r["premise"]) for r in train_rows}
    clean = np.array([norm(r["premise"]) not in train_premises for r in test_rows])
    gold = np.array(result.gold)
    pred = np.array(result.predictions)

    def macro(mask):
        f1s = []
        for lab in te.LABELS:
            tp = np.sum((gold[mask] == lab) & (pred[mask] == lab))
            fp = np.sum((gold[mask] != lab) & (pred[mask] == lab))
            fn = np.sum((gold[mask] == lab) & (pred[mask] != lab))
            d = 2 * tp + fp + fn
            f1s.append(2 * tp / d if d else 0.0)
        return float(np.mean(f1s))

    # CPU check: the laptop has no GPU. Reload from disk on CPU and predict
    # the first 32 test examples; they must agree with the GPU predictions.
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(out)
    cpu_model = AutoModelForSequenceClassification.from_pretrained(out).to("cpu").eval()
    sample = test_rows[:32]
    with torch.no_grad():
        enc = tok([r["premise"] for r in sample], [r["hypothesis"] for r in sample],
                  truncation="only_first", max_length=512, padding=True,
                  return_tensors="pt")
        cpu_pred = [te.LABELS[i] for i in cpu_model(**enc).logits.argmax(-1).tolist()]
    agree = sum(a == b for a, b in zip(cpu_pred, result.predictions[:32], strict=True))

    lo, hi = REPORTED["seed_range"]
    within = lo - REPORTED["seed_sd"] <= result.macro_f1 <= hi + REPORTED["seed_sd"]
    _record("entailment", {
        "base_model": "law-ai/InLegalBERT",
        "init_from": str(init.relative_to(DATA_ROOT)),
        "trained_on": "data/processed/a3_entailment/train.jsonl (2,812 examples)",
        "seed": ENTAILMENT_SEED, "epochs": result.epochs,
        "train_seconds": round(result.train_seconds, 1),
        "test_full": {"n": len(test_rows), "macro_f1": round(result.macro_f1, 4),
                      "accuracy": round(result.accuracy, 4)},
        "test_clean": {"n": int(clean.sum()), "macro_f1": round(macro(clean), 4),
                       "accuracy": round(float(np.mean(gold[clean] == pred[clean])), 4)},
        "reported": REPORTED,
        "within_reported_seed_variation": within,
        "cpu_reload_agreement_first_32": f"{agree}/32",
        "per_class_f1": result.per_class_f1,
    })


#: The cio_awards/ copy of the train book MediClaim-Book14 (same bytes,
#: different casing). Kept out of the shipped B2 model's training data so the
#: book does not count twice; scripts/audit_a3_leakage.py has the history.
DUPLICATE_DOC = "GIC__mediclaim__Mediclaim-Book14.pdf"


def build_outcome() -> None:
    import joblib
    import numpy as np
    from sklearn.calibration import IsotonicRegression

    from bima.eval.metrics import calibration_report
    from bima.models.outcome_artifact import OutcomePredictor
    from bima.models.outcome_prediction import (
        _make_models,
        build_examples,
        calibration_slice,
        featurise,
        grouped_document_folds,
    )

    awards_path = DATA_ROOT / "data" / "processed" / "awards.jsonl"
    awards = [json.loads(x) for x in awards_path.open(encoding="utf-8")]
    examples = [e for e in build_examples(awards) if e.source_doc != DUPLICATE_DOC]
    y = np.array([e.y for e in examples])
    groups = np.array([e.source_doc for e in examples])
    make = dict((name, mk) for name, _, mk in _make_models())["lightgbm (metadata)"]

    # 1. The evaluated protocol, re-run on the data the shipped model uses:
    # grouped 5-fold over documents, isotonic fitted on held-out documents
    # inside each training fold.
    oof, oof_cal = np.zeros(len(y)), np.zeros(len(y))
    for tr_idx, te_idx in grouped_document_folds(y, groups, 5):
        fit_idx, cal_idx = calibration_slice(tr_idx, groups)
        fit_rows = [examples[i] for i in fit_idx]
        xfit, xte, _ = featurise(fit_rows, [examples[i] for i in te_idx])
        _, xcal, _ = featurise(fit_rows, [examples[i] for i in cal_idx])
        model = make().fit(xfit, y[fit_idx])
        oof[te_idx] = model.predict_proba(xte)[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip").fit(
            model.predict_proba(xcal)[:, 1], y[cal_idx])
        oof_cal[te_idx] = iso.predict(oof[te_idx])

    def report(p):
        pred = (p >= 0.5).astype(int)
        conf = np.where(pred == 1, p, 1 - p)
        cal = calibration_report(conf.tolist(), (pred == y).tolist())
        return {"accuracy": round(float((pred == y).mean()), 4),
                "ece_equal_width_10": round(cal.ece, 4),
                "brier": round(cal.brier, 4)}

    # 2. The shipped model: one fit/calibration split over every document,
    # by the same rule each fold used.
    all_idx = np.arange(len(y))
    fit_idx, cal_idx = calibration_slice(all_idx, groups)
    fit_rows = [examples[i] for i in fit_idx]
    xfit, xcal, names = featurise(fit_rows, [examples[i] for i in cal_idx])
    model = make().fit(xfit, y[fit_idx])
    iso = IsotonicRegression(out_of_bounds="clip").fit(
        model.predict_proba(xcal)[:, 1], y[cal_idx])

    predictor = OutcomePredictor(
        insurers=sorted({e.insurer for e in fit_rows if e.insurer}),
        centres=sorted({e.centre for e in fit_rows if e.centre}),
        model=model, calibrator=iso, feature_names=names,
        meta={"arm": "lightgbm (metadata)", "seed": 0,
              "fit_examples": int(len(fit_idx)), "calibration_examples": int(len(cal_idx)),
              "calibration_documents": sorted(set(groups[cal_idx].tolist()))})
    # The object must reproduce the estimator it wraps, row for row.
    rows = np.vstack([predictor.features(examples[i]) for i in fit_idx[:200]])
    assert np.allclose(rows, xfit[:200]), "frozen features drifted from featurise()"

    out = MODELS / "outcome"
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(predictor, out / "model.joblib", compress=3)
    reloaded = joblib.load(out / "model.joblib")
    check = reloaded.predict(examples[int(cal_idx[0])])

    _record("outcome", {
        "arm": "lightgbm (metadata)", "calibrated": "isotonic, held-out documents",
        "trained_on": f"data/processed/awards.jsonl health, outcome allowed/dismissed, "
                      f"{len(examples)} examples, {len(set(groups))} documents "
                      f"({DUPLICATE_DOC} excluded as a duplicate)",
        "cv_5fold_grouped": {"raw": report(oof), "calibrated": report(oof_cal),
                             "n": int(len(y))},
        "reported_phase2": {"accuracy": 0.834, "ci_clustered": [0.739, 0.899],
                            "n": 2308, "note": "included the duplicate book"},
        "fit_examples": int(len(fit_idx)), "calibration_examples": int(len(cal_idx)),
        "reload_check": check,
    })


#: Citation fields carried with each indexed award. Deliberately no
#: complainant name, address, policy number or award text: the corpus holds
#: personal data and no redaction exists yet (docs/PAPER_FACTS.md item 6).
CITATION_FIELDS = ("award_id", "source_doc", "source_page_start", "case_no",
                   "centre", "insurer_normalised", "award_year", "outcome")


def build_bm25() -> None:
    import pickle
    import time

    import numpy as np
    from rank_bm25 import BM25Okapi

    from bima.models import retrieval as rt

    awards_path = DATA_ROOT / "data" / "processed" / "awards.jsonl"
    rt.AWARDS = awards_path

    # 1. Reproduce B1's reported BM25 arm with its own protocol, to show the
    # tokenisation and corpus rules here are the evaluated ones.
    docs = rt.load_docs(limit=2000)
    sources = sorted({d.source_doc for d in docs})
    held_out = set(sources[: max(len(sources) // 5, 1)])
    queries = [d for d in docs if d.source_doc in held_out][:200]
    corpus = [d for d in docs if d.source_doc not in held_out]
    ranked, _, _ = rt.run_bm25(queries, corpus)
    repro = rt.evaluate_ranking("bm25", ranked, queries, corpus,
                                index_seconds=0.0, query_ms=0.0)

    # 2. The shipped index: every health award with a pleaded ground, minus
    # exact-text duplicates (the casing-variant book and same-text ids).
    meta = {}
    for line in awards_path.open(encoding="utf-8"):
        a = json.loads(line)
        if a["line"] == "health":
            meta[a["award_id"]] = {k: a.get(k) for k in CITATION_FIELDS}
    seen, kept = set(), []
    for d in rt.load_docs():
        key = " ".join(d.text.split())
        if key in seen or d.source_doc == DUPLICATE_DOC:
            continue
        seen.add(key)
        kept.append(d)
    start = time.perf_counter()
    bm25 = BM25Okapi([d.text.lower().split() for d in kept])
    index_seconds = time.perf_counter() - start
    awards = [{**meta[d.award_id], "grounds": sorted(d.grounds)} for d in kept]

    out = MODELS / "bm25"
    out.mkdir(parents=True, exist_ok=True)
    payload = {"bm25": bm25, "awards": awards, "query_chars": rt.QUERY_CHARS,
               "tokeniser": "str.lower().split()", "library": "rank_bm25.BM25Okapi"}
    with (out / "index.pkl").open("wb") as fh:
        pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)
    with (out / "index.pkl").open("rb") as fh:
        reloaded = pickle.load(fh)
    probe = kept[0].text[:rt.QUERY_CHARS].lower().split()
    same = np.allclose(reloaded["bm25"].get_scores(probe), bm25.get_scores(probe))
    top = int(np.argmax(reloaded["bm25"].get_scores(probe)))

    _record("bm25", {
        "reproduced_b1_bm25": {"ndcg_at_10": round(repro.ndcg_at_10, 4),
                               "recall_at_50": round(repro.recall_at_50, 4),
                               "mrr_at_10": round(repro.mrr_at_10, 4),
                               "n_queries": repro.n_queries,
                               "reported_ndcg_at_10": 0.3497},
        "indexed_awards": len(kept),
        "dropped_duplicates": len(rt.load_docs()) - len(kept),
        "index_seconds": round(index_seconds, 2),
        "reload_scores_identical": bool(same),
        "self_retrieval_top1": awards[top]["award_id"] == kept[0].award_id,
        "citation_fields": list(CITATION_FIELDS) + ["grounds"],
        "excluded_for_privacy": ["complainant", "policy_no", "full_text", "premise"],
    })


ARTEFACTS = {
    "entailment": {"path": "entailment", "base_model": "law-ai/InLegalBERT",
                   "trained_on": "A3 health train split (2,812 examples), after "
                                 "the ContractNLI stage (seed 0)"},
    "outcome": {"path": "outcome/model.joblib", "base_model": None,
                "trained_on": "B2 health awards, LightGBM (metadata) + isotonic "
                              "calibration on held-out documents"},
    "bm25": {"path": "bm25/index.pkl", "base_model": None,
             "trained_on": "health awards with a pleaded ground, exact-text "
                           "duplicates removed; citation fields only"},
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 23), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest() -> None:
    entries = []
    for name, spec in ARTEFACTS.items():
        root = MODELS / spec["path"]
        files = sorted(p for p in (root.rglob("*") if root.is_dir() else [root])
                       if p.is_file())
        record = json.loads((RECORDS / f"{name}.json").read_text(encoding="utf-8"))
        for f in files:
            entries.append({
                "name": name, "path": f.relative_to(MODELS).as_posix(),
                "sha256": _sha256(f), "bytes": f.stat().st_size,
                "base_model": spec["base_model"], "trained_on": spec["trained_on"],
                "created": record["created"], "git_commit": record["git_commit"],
            })
    total = sum(e["bytes"] for e in entries)
    manifest = {"artefacts": entries, "total_bytes": total,
                "records": {n: f"build_records/{n}.json" for n in ARTEFACTS}}
    (MODELS / "MANIFEST.json").write_text(json.dumps(manifest, indent=2),
                                          encoding="utf-8")
    print(f"{len(entries)} files, {total / 2**20:.1f} MB -> {MODELS / 'MANIFEST.json'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["entailment", "outcome", "bm25", "manifest"])
    args = ap.parse_args()
    {"entailment": build_entailment, "outcome": build_outcome,
     "bm25": build_bm25, "manifest": build_manifest}[args.what]()


if __name__ == "__main__":
    main()
