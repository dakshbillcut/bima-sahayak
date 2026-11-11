"""B2: train and score the A3 health v3 arms, as fixed in reports/B2_design.md.

    python scripts/run_a3_v3.py sweep    # 5 arms x lr {1e-5,2e-5,3e-5} x seeds 0-2, dev only
    python scripts/run_a3_v3.py final    # each arm at its chosen lr, seeds 0-4, weights saved
    python scripts/run_a3_v3.py test     # score the saved final models on test, once

Each run writes one JSON under ``runs/a3_v3/<phase>/`` as soon as it ends
(with provenance), and a finished run is never repeated, so the job resumes
after an interruption. ``sweep`` ends by writing the chosen learning rates to
``results/a3_v3_lr.json``; ``final`` refuses to start without it; ``test``
refuses unless every final model exists, and writes ``results/a3_v3_models.json``
(paths and sha256 of every evaluated model).

    BIMA_DATA_ROOT=<checkout with data/processed> python scripts/run_a3_v3.py <phase>
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.train_select import choose_lr, train_select  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA_ROOT = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SPLIT = DATA_ROOT / "data" / "processed" / "a3_entailment_v3"
CNLI = DATA_ROOT / "data" / "processed" / "contractnli"
RUNS = ROOT / "runs" / "a3_v3"
MODELS = ROOT / "models" / "a3_v3"
V2_CNLI = ROOT / "runs" / "a3_v2" / "checkpoints"

ARMS = {
    "bert-base": ("google-bert/bert-base-uncased", False),
    "legal-bert": ("nlpaueb/legal-bert-base-uncased", False),
    "InLegalBERT": ("law-ai/InLegalBERT", False),
    "ModernBERT-large": ("answerdotai/ModernBERT-large", False),
    "InLegalBERT+CNLI": ("law-ai/InLegalBERT", True),
}
LRS = [1e-5, 2e-5, 3e-5]
SWEEP_SEEDS, FINAL_SEEDS = [0, 1, 2], [0, 1, 2, 3, 4]


def rows(name: str, d: Path = SPLIT) -> list[dict]:
    return [json.loads(x) for x in (d / f"{name}.jsonl").open(encoding="utf-8")]


def cnli_checkpoint(seed: int) -> Path:
    """ContractNLI stage for this seed: v2's for seeds 0-2, trained here for others."""
    old = V2_CNLI / f"law-ai__InLegalBERT-cnli-s{seed}"
    if old.exists():
        return old
    ckpt = RUNS / "checkpoints" / f"law-ai__InLegalBERT-cnli-s{seed}"
    if not (ckpt / "config.json").exists():
        from bima.models.train_entailment import train_one
        res = train_one("law-ai/InLegalBERT", rows("train", CNLI), rows("dev", CNLI),
                        stage="contractnli", epochs=2, lr=2e-5, save_to=ckpt, seed=seed)
        write_json(RUNS / "checkpoints" / f"cnli-s{seed}.json",
                   {k: v for k, v in asdict(res).items()
                    if k not in ("predictions", "gold", "confidences", "example_ids")},
                   script=__file__)
    return ckpt


def tag(arm: str, lr: float, seed: int) -> str:
    return f"{arm}-lr{lr:g}-s{seed}"


def run(phase: str, arm: str, lr: float, seed: int, train, dev) -> dict:
    out = RUNS / phase / f"{tag(arm, lr, seed)}.json"
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    model_id, cnli = ARMS[arm]
    res = train_select(model_id, train, dev, lr=lr, seed=seed,
                       init_from=cnli_checkpoint(seed) if cnli else None,
                       save_to=MODELS / tag(arm, lr, seed) if phase == "final" else None)
    body = asdict(res) | {"arm": arm, "phase": phase}
    write_json(out, body, script=__file__, inputs=[SPLIT / "train.jsonl", SPLIT / "dev.jsonl"])
    return body


def sweep() -> None:
    train, dev = rows("train"), rows("dev")
    chosen = {}
    for arm in ARMS:
        results = [run("sweep", arm, lr, s, train, dev) for lr in LRS for s in SWEEP_SEEDS]
        chosen[arm] = {"lr": choose_lr(results),
                       "mean_best_dev_f1": {f"{lr:g}": round(sum(
                           r["best_dev_f1"] for r in results if r["lr"] == lr) / len(SWEEP_SEEDS), 4)
                           for lr in LRS}}
        print(f"{arm}: chose lr {chosen[arm]['lr']:g}  {chosen[arm]['mean_best_dev_f1']}", flush=True)
    write_json(ROOT / "results" / "a3_v3_lr.json",
               {"chosen": chosen, "rule": "highest mean best-epoch dev macro-F1 over seeds 0-2; "
                "ties to the lower lr", "test_seen": False}, script=__file__,
               inputs=[SPLIT / "train.jsonl", SPLIT / "dev.jsonl"])


def final() -> None:
    lr_file = ROOT / "results" / "a3_v3_lr.json"
    if not lr_file.exists():
        sys.exit("run the sweep first: results/a3_v3_lr.json is missing")
    chosen = json.loads(lr_file.read_text(encoding="utf-8"))["chosen"]
    train, dev = rows("train"), rows("dev")
    for arm in ARMS:
        for s in FINAL_SEEDS:
            run("final", arm, chosen[arm]["lr"], s, train, dev)


def test() -> None:
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from bima.models.train_entailment import PairDataset, evaluate

    chosen = json.loads((ROOT / "results" / "a3_v3_lr.json").read_text(encoding="utf-8"))["chosen"]
    finals = [json.loads((RUNS / "final" / f"{tag(a, chosen[a]['lr'], s)}.json")
                         .read_text(encoding="utf-8")) for a in ARMS for s in FINAL_SEEDS]
    missing = [f["saved_to"] for f in finals if not f.get("saved_to")
               or not Path(f["saved_to"], "model.safetensors").exists()]
    if missing:
        sys.exit(f"final models missing: {missing}")
    test_rows = rows("test")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    registry = []
    for f in finals:
        out = RUNS / "test" / f"{tag(f['arm'], f['lr'], f['seed'])}.json"
        if not out.exists():
            path = Path(f["saved_to"])
            tok = AutoTokenizer.from_pretrained(path)
            model = AutoModelForSequenceClassification.from_pretrained(path).to(device)
            preds, gold, conf, ms = evaluate(
                model, DataLoader(PairDataset(test_rows, tok, 512), batch_size=16), device)
            write_json(out, {"arm": f["arm"], "lr": f["lr"], "seed": f["seed"],
                             "weights_sha256": f["weights_sha256"],
                             "example_ids": [r["example_id"] for r in test_rows],
                             "predictions": preds, "gold": gold, "confidences": conf,
                             "inference_ms_per_example": ms},
                       script=__file__, inputs=[SPLIT / "test.jsonl", path / "model.safetensors"])
            del model
        registry.append({k: f[k] for k in ("arm", "model", "lr", "seed", "best_epoch",
                                           "best_dev_f1", "saved_to", "weights_sha256")})
    write_json(ROOT / "results" / "a3_v3_models.json", {"models": registry}, script=__file__)


if __name__ == "__main__":
    {"sweep": sweep, "final": final, "test": test}[sys.argv[1]]()
