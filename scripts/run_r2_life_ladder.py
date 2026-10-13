"""R2: the Phase 7 life ladder retrained with the recent awards folded in.

Design (fixed before running; see ``reports/R2_R3_design.md``):

* Data: ``data/processed/a3_life_entailment_r2/`` from
  ``scripts/build_life_entailment_r2.py`` — train 4,387 (Phase 7: 1,870),
  dev unused, ``test_old`` = the Phase 7 test set unchanged (415),
  ``test_recent`` = held-out recent documents (431).
* Arms: the same 4 encoders × {plain, +ContractNLI} × seeds {0, 1, 2}, with
  Phase 7's hyperparameters (3 epochs, batch 8, lr 2e-5, 512 tokens, no
  tuning). +ContractNLI arms start from the saved ContractNLI-stage
  checkpoints in ``runs/a3_life/checkpoints/`` (same seed), so only the
  ombudsman stage is retrained.
* Each run is scored on both test sets in one pass and its per-example
  predictions saved, so ``scripts/analyse_r2_life.py`` can cluster by award
  and average seeds instead of pooling them.

Resumable: a run whose results file exists is skipped.

    python scripts/run_r2_life_ladder.py          (GPU, ~2.5 h)
"""
from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.models import train_entailment as te  # noqa: E402

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SPLIT = DATA_ROOT / "data" / "processed" / "a3_life_entailment_r2"
CKPT = DATA_ROOT / "runs" / "a3_life" / "checkpoints"
OUT = ROOT / "runs" / "a3_life_r2"
MODELS = ["google-bert/bert-base-uncased", "nlpaueb/legal-bert-base-uncased",
          "law-ai/InLegalBERT", "answerdotai/ModernBERT-large"]
SEEDS = [0, 1, 2]


def main() -> None:
    train = te.read_jsonl(SPLIT / "train.jsonl")
    tests = {k: te.read_jsonl(SPLIT / f"{k}.jsonl") for k in ("test_old", "test_recent")}
    eval_rows = tests["test_old"] + tests["test_recent"]
    which = ["test_old"] * len(tests["test_old"]) + ["test_recent"] * len(tests["test_recent"])
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"R2: {len(train)} train; eval {len(tests['test_old'])} old + "
          f"{len(tests['test_recent'])} recent", flush=True)

    start = time.time()
    for model_id in MODELS:
        for cnli in (False, True):
            for seed in SEEDS:
                tag = f"{model_id.replace('/', '__')}{'-cnli' if cnli else ''}-s{seed}"
                path = OUT / f"{tag}.json"
                if path.exists():
                    print(f"skip {tag} (done)", flush=True)
                    continue
                init = CKPT / f"{model_id.replace('/', '__')}-cnli-s{seed}" if cnli else None
                if cnli and not init.exists():
                    print(f"MISSING checkpoint {init}; skipping {tag}", flush=True)
                    continue
                result = te.train_one(
                    model_id, train, eval_rows,
                    stage="ombudsman (after ContractNLI)" if cnli else "ombudsman",
                    init_from=init, seed=seed)
                record = asdict(result)
                record["test_set"] = which
                record["cnli"] = cnli
                path.write_text(json.dumps(record), encoding="utf-8")
                print(f"  {tag}: macro-F1 (both tests) {result.macro_f1:.4f}  "
                      f"[{(time.time() - start) / 60:.0f} min elapsed]", flush=True)


if __name__ == "__main__":
    main()
