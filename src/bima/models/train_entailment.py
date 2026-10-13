"""Train and evaluate the A3 clause-denial entailment ladder.

Two axes, both from the plan:

**The encoder ladder** — bert-base -> LegalBERT -> InLegalBERT ->
ModernBERT-large, each fine-tuned on the same data. The question is how much
of the gain comes from legal register, and how much specifically from Indian
legal register.

**The transfer chain** — InLegalBERT -> ContractNLI -> ombudsman. Each stage
is ablatable, so the contribution of each can be reported rather than
asserted. ContractNLI is the isomorphic task: hypothesis against a whole
document, with a NotMentioned class.

Every run records parameter count and inference latency alongside F1. If a
340M encoder matches an 8B LLM at a hundredth of the cost, that is the
finding, and it cannot be shown without the cost column.

**Run more than one seed.** Two runs of bert-base on identical data scored
0.746 and 0.838 macro-F1 — a 0.09 swing from classifier-head initialisation
and batch order alone. Differences between ladder rungs are smaller than
that, so any single-seed comparison between them is reading noise. ``--seeds``
repeats each rung and reports mean and standard deviation; the ladder table
is not meaningful without it.

    python -m src.bima.models.train_entailment --model law-ai/InLegalBERT
    python -m src.bima.models.train_entailment --model law-ai/InLegalBERT \
        --pretrain-contractnli
    python -m src.bima.models.train_entailment --ladder
"""
from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset

from ..eval.metrics import classification_report, mcnemar

ROOT = Path(__file__).resolve().parents[3]
A3_DIR = ROOT / "data" / "processed" / "a3_entailment"
CNLI_DIR = ROOT / "data" / "processed" / "contractnli"
RUNS_DIR = ROOT / "runs" / "a3"

LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]
LABEL_TO_ID = {label: i for i, label in enumerate(LABELS)}

#: The ladder, weakest first. Each rung adds one thing to the rung below it.
LADDER = [
    ("google-bert/bert-base-uncased", "general English, the floor"),
    ("nlpaueb/legal-bert-base-uncased", "+ legal register, non-Indian"),
    ("law-ai/InLegalBERT", "+ Indian legal register"),
    ("answerdotai/ModernBERT-large", "+ scale and long context"),
]


@dataclass
class RunResult:
    model: str
    stage: str
    n_params: int
    train_examples: int
    epochs: int
    seed: int
    accuracy: float
    macro_f1: float
    per_class_f1: dict[str, float]
    train_seconds: float
    inference_ms_per_example: float
    predictions: list[str] = field(default_factory=list)
    gold: list[str] = field(default_factory=list)
    confidences: list[float] = field(default_factory=list)
    example_ids: list[str] = field(default_factory=list)


class PairDataset(Dataset):
    """(premise, hypothesis) -> 3-way label, tokenised as a cross-encoder."""

    def __init__(self, rows: list[dict], tokenizer, max_length: int = 512):
        self.rows = rows
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.rows)

    def __getitem__(self, idx: int) -> dict:
        row = self.rows[idx]
        # only_first: never truncate the hypothesis. It is one short sentence
        # and it is the entire question being asked; losing its tail would
        # change which ground is being tested.
        enc = self.tokenizer(
            row["premise"], row["hypothesis"],
            truncation="only_first", max_length=self.max_length,
            padding="max_length", return_tensors="pt",
        )
        item = {k: v.squeeze(0) for k, v in enc.items()}
        item["labels"] = torch.tensor(LABEL_TO_ID[row["label"]], dtype=torch.long)
        return item


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def class_weights(rows: list[dict], device: torch.device) -> torch.Tensor:
    """Inverse-frequency weights.

    The A3 set is ~58% NOT_MENTIONED by construction, and an unweighted model
    learns to answer NOT_MENTIONED and collect a respectable accuracy while
    being useless on the two classes anyone cares about.
    """
    counts = np.array([
        sum(1 for r in rows if r["label"] == label) for label in LABELS
    ], dtype=float)
    counts[counts == 0] = 1.0
    weights = counts.sum() / (len(LABELS) * counts)
    return torch.tensor(weights, dtype=torch.float, device=device)


@torch.no_grad()
def evaluate(model, loader, device) -> tuple[list[str], list[str], list[float], float]:
    model.eval()
    preds, gold, confs = [], [], []
    start = time.perf_counter()
    n = 0
    for batch in loader:
        labels = batch.pop("labels")
        batch = {k: v.to(device) for k, v in batch.items()}
        with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            logits = model(**batch).logits.float()
        probs = torch.softmax(logits, dim=-1)
        conf, pred = probs.max(dim=-1)
        preds.extend(LABELS[i] for i in pred.cpu().tolist())
        confs.extend(conf.cpu().tolist())
        gold.extend(LABELS[i] for i in labels.tolist())
        n += labels.size(0)
    elapsed = time.perf_counter() - start
    return preds, gold, confs, (elapsed * 1000 / max(n, 1))


def train_one(
    model_id: str,
    train_rows: list[dict],
    eval_rows: list[dict],
    *,
    stage: str = "ombudsman",
    epochs: int = 3,
    batch_size: int = 8,
    grad_accum: int = 2,
    lr: float = 2e-5,
    max_length: int = 512,
    init_from: Path | None = None,
    save_to: Path | None = None,
    device: torch.device | None = None,
    seed: int = 0,
) -> RunResult:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    # Seed everything that varies between runs: the classifier head's
    # initialisation and the batch order. Without this the ladder's rungs
    # differ by more run-to-run than they do from one another.
    torch.manual_seed(seed)
    np.random.seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

    device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    source = str(init_from) if init_from else model_id
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    model = AutoModelForSequenceClassification.from_pretrained(
        source, num_labels=len(LABELS)
    ).to(device)

    train_ds = PairDataset(train_rows, tokenizer, max_length)
    eval_ds = PairDataset(eval_rows, tokenizer, max_length)
    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, drop_last=False)
    eval_loader = DataLoader(eval_ds, batch_size=batch_size * 2)

    optimiser = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    steps = max(len(train_loader) // grad_accum, 1) * epochs
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimiser, max_lr=lr, total_steps=steps, pct_start=0.1
    )
    loss_fn = torch.nn.CrossEntropyLoss(weight=class_weights(train_rows, device))
    scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")

    n_params = sum(p.numel() for p in model.parameters())
    print(f"\n  {model_id}  [{stage}]  {n_params / 1e6:.0f}M params, "
          f"{len(train_rows)} train, {len(eval_rows)} eval, device={device.type}")

    start = time.perf_counter()
    for epoch in range(epochs):
        model.train()
        running = 0.0
        optimiser.zero_grad(set_to_none=True)
        for step, batch in enumerate(train_loader):
            labels = batch.pop("labels").to(device)
            batch = {k: v.to(device) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.float16, enabled=device.type == "cuda"):
                logits = model(**batch).logits
            loss = loss_fn(logits.float(), labels) / grad_accum
            scaler.scale(loss).backward()
            running += loss.item() * grad_accum

            if (step + 1) % grad_accum == 0:
                scaler.unscale_(optimiser)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimiser)
                scaler.update()
                optimiser.zero_grad(set_to_none=True)
                if scheduler.last_epoch < steps - 1:
                    scheduler.step()
        print(f"    epoch {epoch + 1}/{epochs}  loss {running / max(len(train_loader), 1):.4f}")
    train_seconds = time.perf_counter() - start

    preds, gold, confs, ms = evaluate(model, eval_loader, device)
    report = classification_report(gold, preds, LABELS)
    print(report.format("    " + model_id))

    if save_to:
        save_to.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(save_to)
        tokenizer.save_pretrained(save_to)
        print(f"    saved -> {save_to}")

    result = RunResult(
        model=model_id, stage=stage, n_params=n_params,
        train_examples=len(train_rows), epochs=epochs, seed=seed,
        accuracy=report.accuracy, macro_f1=report.macro_f1,
        per_class_f1={k: v["f1"] for k, v in report.per_class.items()},
        train_seconds=train_seconds, inference_ms_per_example=ms,
        predictions=preds, gold=gold, confidences=confs,
        example_ids=[r.get("example_id", str(i)) for i, r in enumerate(eval_rows)],
    )
    del model
    if device.type == "cuda":
        torch.cuda.empty_cache()
    return result


def save_run(result: RunResult, tag: str) -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"{tag}.json"
    path.write_text(json.dumps(asdict(result), indent=2), encoding="utf-8")
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="law-ai/InLegalBERT")
    ap.add_argument("--ladder", action="store_true", help="run every rung")
    ap.add_argument("--pretrain-contractnli", action="store_true",
                    help="train on ContractNLI first, then on the ombudsman corpus")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--cnli-epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=8)
    ap.add_argument("--max-length", type=int, default=512)
    ap.add_argument("--lr", type=float, default=2e-5)
    ap.add_argument("--eval-split", default="test", choices=["dev", "test"])
    ap.add_argument("--data-dir", default=None,
                    help="split directory; defaults to the health splits")
    ap.add_argument("--runs-dir", default=None,
                    help="where to write results; defaults to runs/a3")
    ap.add_argument("--limit", type=int, default=None, help="smoke-test on N examples")
    ap.add_argument("--seeds", default="0",
                    help="comma-separated seeds; repeats each rung and reports mean +- sd")
    args = ap.parse_args()

    # Paths are resolved once, here, so a life run and a health run differ
    # only in their data and never in their code.
    global RUNS_DIR
    data_dir = Path(args.data_dir) if args.data_dir else A3_DIR
    if args.runs_dir:
        RUNS_DIR = Path(args.runs_dir)
    print(f"data: {data_dir}   results: {RUNS_DIR}")

    train_rows = read_jsonl(data_dir / "train.jsonl")
    eval_rows = read_jsonl(data_dir / f"{args.eval_split}.jsonl")
    if args.limit:
        train_rows, eval_rows = train_rows[: args.limit], eval_rows[: args.limit // 4 or 1]

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"A3 entailment: {len(train_rows)} train, {len(eval_rows)} {args.eval_split}")
    print(f"device: {device.type}"
          + (f" ({torch.cuda.get_device_name(0)})" if device.type == "cuda" else ""))

    models = [m for m, _ in LADDER] if args.ladder else [args.model]
    seeds = [int(s) for s in args.seeds.split(",")]
    results: list[RunResult] = []
    if len(seeds) > 1:
        print(f"seeds: {seeds} — each rung is repeated, and the table reports "
              f"mean ± sd")

    for model_id in models:
      for seed in seeds:
        init_from = None
        if args.pretrain_contractnli:
            cnli_train = read_jsonl(CNLI_DIR / "train.jsonl")
            cnli_dev = read_jsonl(CNLI_DIR / "dev.jsonl")
            if args.limit:
                cnli_train, cnli_dev = cnli_train[: args.limit], cnli_dev[: args.limit // 4 or 1]
            ckpt = (RUNS_DIR / "checkpoints"
                    / f"{model_id.replace('/', '__')}-cnli-s{seed}")
            stage_result = train_one(
                model_id, cnli_train, cnli_dev, stage="contractnli",
                epochs=args.cnli_epochs, batch_size=args.batch_size,
                lr=args.lr, max_length=args.max_length, save_to=ckpt,
                device=device, seed=seed,
            )
            results.append(stage_result)
            save_run(stage_result, f"{model_id.replace('/', '__')}-contractnli-s{seed}")
            init_from = ckpt

        tag = (model_id.replace("/", "__")
               + ("-cnli-then-ombudsman" if init_from else "-ombudsman")
               + f"-s{seed}")
        result = train_one(
            model_id, train_rows, eval_rows,
            stage="ombudsman" + (" (after ContractNLI)" if init_from else ""),
            epochs=args.epochs, batch_size=args.batch_size, lr=args.lr,
            max_length=args.max_length, init_from=init_from, device=device,
            seed=seed,
        )
        results.append(result)
        print(f"    -> {save_run(result, tag)}")

    ombudsman = [r for r in results if r.stage.startswith("ombudsman")]
    if len(ombudsman) < 2:
        return

    # Group by (model, stage) so repeated seeds aggregate into one row.
    groups: dict[tuple[str, str], list[RunResult]] = {}
    for r in ombudsman:
        groups.setdefault((r.model, r.stage), []).append(r)

    print("\n" + "=" * 84)
    print(f"  {'model':<38} {'params':>8} {'macro-F1':>16} {'acc':>8} "
          f"{'ms/ex':>7} {'n':>3}")
    print("-" * 84)
    rows = sorted(groups.items(),
                  key=lambda kv: -float(np.mean([r.macro_f1 for r in kv[1]])))
    for (model_id, stage), runs in rows:
        f1s = [r.macro_f1 for r in runs]
        accs = [r.accuracy for r in runs]
        label = model_id.split("/")[-1] + (" +CNLI" if "after" in stage else "")
        print(f"  {label[:36]:<38} {runs[0].n_params / 1e6:>7.0f}M "
              f"{np.mean(f1s):>8.3f} ±{np.std(f1s):<6.3f} {np.mean(accs):>8.3f} "
              f"{runs[0].inference_ms_per_example:>7.1f} {len(runs):>3}")

    if len(seeds) > 1:
        spread = max(np.std([r.macro_f1 for r in runs]) for runs in groups.values())
        gaps = [np.mean([r.macro_f1 for r in runs]) for runs in groups.values()]
        print(f"\n  Largest within-model sd: {spread:.3f}. "
              f"Spread between models: {max(gaps) - min(gaps):.3f}.")
        if spread >= (max(gaps) - min(gaps)):
            print("  The seed-to-seed spread is at least as large as the gap between")
            print("  models: on this data the ladder does not separate. Report that,")
            print("  do not pick the winning seed.")

    print("\n  Paired significance (McNemar), best vs each other, seed 0:")
    seed0 = [r for r in ombudsman if r.seed == seeds[0]]
    if len(seed0) > 1:
        best = max(seed0, key=lambda r: r.macro_f1)
        for other in seed0:
            if other is best:
                continue
            res = mcnemar(best.gold, best.predictions, other.predictions)
            print(res.format(best.model.split("/")[-1], other.model.split("/")[-1]))


if __name__ == "__main__":
    main()
