"""RENC (review, O1c): InLegalBERT and legal-bert with the exact B6 item 3 recipe.

    python scripts/train_b6_legal_encoders.py            # GPU, both arms, seeds 0-4
    python scripts/train_b6_legal_encoders.py --arms legal-bert

Design: reports/review/RENC_design.md (committed before the first run). Calls
``scripts/train_b6_classifier.py``'s ``train_one`` unchanged: silver v2, lr 2e-5, effective batch 16,
max length 512, up to 4 epochs with the epoch chosen on silver-dev, seeds 0-4. Only the arms (with
pinned Hugging Face revisions), the record and weight folders, and a per-process GPU memory cap (the
A4000 is shared) are set here. Records go to ``runs/b6_legal_v2/``, weights to ``models/b6_legal_v2/``
(gitignored); ``scripts/score_b6_legal_encoders.py`` scores them.
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARMS = {"InLegalBERT": ("law-ai/InLegalBERT", "b5ecfed8ed6cf9d25a3cb8225a8c52f161f7401a"),
        "legal-bert": ("nlpaueb/legal-bert-base-uncased", "15b570cbf88259610b082a167dacc190124f60f6")}
RUNS = ROOT / "runs" / "b6_legal_v2"
MODELS = ROOT / "models" / "b6_legal_v2"
SEEDS = range(5)
GPU_CAP_GB = 5.5


def load_trainer():
    spec = importlib.util.spec_from_file_location("train_b6_classifier", ROOT / "scripts" / "train_b6_classifier.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main() -> None:
    import torch

    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="*", default=list(ARMS))
    args = ap.parse_args()
    tbc = load_trainer()
    tbc.BASES = {k: v[0] for k, v in ARMS.items()}
    tbc.REVISIONS = {k: v[1] for k, v in ARMS.items()}
    tbc.SUFFIX, tbc.RUNS, tbc.MODELS = "_v2", RUNS, MODELS
    total = torch.cuda.get_device_properties(0).total_memory
    torch.cuda.set_per_process_memory_fraction(min(1.0, GPU_CAP_GB * 2**30 / total), 0)
    RUNS.mkdir(parents=True, exist_ok=True)
    for name in args.arms:
        for seed in SEEDS:
            tbc.train_one(name, seed)


if __name__ == "__main__":
    main()
