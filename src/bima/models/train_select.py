"""Train an A3 encoder with selection on dev (B2 design, `reports/B2_design.md`).

`train_entailment.train_one` trains a fixed number of epochs and scores the
final weights on whatever it is given. Here the dev set chooses: dev macro-F1
after every epoch, the best epoch's weights are kept (in CPU memory), and
training stops after ``patience`` epochs without improvement. The test set is
never seen by this module; scoring saved models on test is a separate step.

Settings otherwise as `train_one` (AdamW wd 0.01, OneCycle with 10% warm-up
over ``max_epochs``, batch 8 x accumulation 2, 512 tokens, fp16 autocast,
gradient clip 1.0, class-weighted cross-entropy), reusing its dataset,
weights and evaluation code.
"""
from __future__ import annotations

import hashlib
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


class EarlyStopping:
    """Track the best dev score; ``update`` returns True when training should stop."""

    def __init__(self, patience: int = 2):
        self.patience = patience
        self.best = float("-inf")
        self.best_epoch = 0
        self.bad = 0

    def update(self, epoch: int, score: float) -> bool:
        if score > self.best:
            self.best, self.best_epoch, self.bad = score, epoch, 0
            return False
        self.bad += 1
        return self.bad >= self.patience


def choose_lr(runs: list[dict]) -> float:
    """Learning rate with the highest mean best-epoch dev macro-F1 over seeds.

    Ties (to 1e-9) go to the lower learning rate. Every lr must have the same
    number of runs, or the means are not comparable.
    """
    by: dict[float, list[float]] = defaultdict(list)
    for r in runs:
        by[r["lr"]].append(r["best_dev_f1"])
    if len({len(v) for v in by.values()}) != 1:
        raise ValueError(f"unequal runs per lr: { {k: len(v) for k, v in by.items()} }")
    means = {lr: round(sum(v) / len(v), 9) for lr, v in by.items()}
    return min(means, key=lambda lr: (-means[lr], lr))


@dataclass
class SelectResult:
    model: str
    lr: float
    seed: int
    init_from: str | None
    n_params: int
    train_examples: int
    dev_examples: int
    epochs_run: int
    best_epoch: int
    best_dev_f1: float
    dev_f1_by_epoch: list[float]
    train_seconds: float
    device: str
    peak_gpu_mem_mb: float | None
    saved_to: str | None = None
    weights_sha256: str | None = None
    dev_predictions: list[str] = field(default_factory=list)


def train_select(model_id: str, train_rows: list[dict], dev_rows: list[dict], *,
                 lr: float, seed: int, max_epochs: int = 5, patience: int = 2,
                 batch_size: int = 8, grad_accum: int = 2, max_length: int = 512,
                 init_from: Path | None = None, save_to: Path | None = None) -> SelectResult:
    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    from ..eval.metrics import classification_report
    from .train_entailment import LABELS, PairDataset, class_weights, evaluate

    torch.manual_seed(seed)
    np.random.seed(seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cuda":
        torch.cuda.manual_seed_all(seed)
        torch.cuda.reset_peak_memory_stats()
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSequenceClassification.from_pretrained(
        str(init_from) if init_from else model_id, num_labels=len(LABELS)).to(device)

    train_loader = DataLoader(PairDataset(train_rows, tokenizer, max_length),
                              batch_size=batch_size, shuffle=True)
    dev_loader = DataLoader(PairDataset(dev_rows, tokenizer, max_length),
                            batch_size=batch_size * 2)
    optimiser = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = max(len(train_loader) // grad_accum, 1) * max_epochs
    scheduler = torch.optim.lr_scheduler.OneCycleLR(optimiser, max_lr=lr, total_steps=steps,
                                                    pct_start=0.1)
    loss_fn = torch.nn.CrossEntropyLoss(weight=class_weights(train_rows, device))
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    stopper, best_state, best_preds, curve = EarlyStopping(patience), None, [], []
    start = time.perf_counter()
    for epoch in range(1, max_epochs + 1):
        model.train()
        optimiser.zero_grad(set_to_none=True)
        for step, batch in enumerate(train_loader):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
                logits = model(**batch).logits
            scaler.scale(loss_fn(logits.float(), labels) / grad_accum).backward()
            if (step + 1) % grad_accum == 0:
                scaler.unscale_(optimiser)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimiser)
                scaler.update()
                optimiser.zero_grad(set_to_none=True)
                if scheduler.last_epoch < steps - 1:
                    scheduler.step()
        preds, gold, _, _ = evaluate(model, dev_loader, device)
        f1 = classification_report(gold, preds, LABELS).macro_f1
        curve.append(round(f1, 6))
        print(f"    {model_id} lr={lr} s{seed} epoch {epoch}: dev macro-F1 {f1:.4f}", flush=True)
        improved = f1 > stopper.best
        stop = stopper.update(epoch, f1)
        if improved:
            best_state = {k: v.detach().to("cpu", copy=True) for k, v in model.state_dict().items()}
            best_preds = preds
        if stop:
            break
    train_seconds = time.perf_counter() - start

    result = SelectResult(
        model=model_id, lr=lr, seed=seed, init_from=str(init_from) if init_from else None,
        n_params=sum(p.numel() for p in model.parameters()),
        train_examples=len(train_rows), dev_examples=len(dev_rows), epochs_run=len(curve),
        best_epoch=stopper.best_epoch, best_dev_f1=round(stopper.best, 6),
        dev_f1_by_epoch=curve, train_seconds=round(train_seconds, 1), device=(
            torch.cuda.get_device_name(0) if device.type == "cuda" else "cpu"),
        peak_gpu_mem_mb=(round(torch.cuda.max_memory_allocated() / 2**20, 1)
                         if device.type == "cuda" else None),
        dev_predictions=best_preds)
    if save_to is not None:
        model.load_state_dict(best_state)
        save_to.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(save_to, safe_serialization=True)
        tokenizer.save_pretrained(save_to)
        weights = save_to / "model.safetensors"
        result.saved_to = str(save_to)
        result.weights_sha256 = hashlib.sha256(weights.read_bytes()).hexdigest()
    del model, best_state
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return result
