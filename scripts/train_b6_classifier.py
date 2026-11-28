"""B6 step 5: clause classifiers for dicey wording, trained on silver labels.

    python scripts/train_b6_classifier.py            # InLegalBERT and ModernBERT-large, seeds 0-4

One multi-label head over the five flags; binary cross-entropy with masked
targets (a flag the two pre-labelling families disagreed on contributes no
loss). Up to 4 epochs; after each, macro-F1 at threshold 0.5 on silver-dev
over the flags that have dev positives; the best epoch is kept and saved
(safetensors, sha256 in the run record). Each saved model then writes its
probabilities for the 300 human-gold texts (``data/benchmarks/b6/gold_texts.json``),
which ``scripts/eval_b6.py`` scores once the human labels exist. The gold
texts and their near-duplicates were removed from training by
``scripts/build_b6_silver.py``. Resumes run by run.

    python scripts/train_b6_classifier.py --silver v2 --arms ModernBERT-large

retrains on the relabelled silver labels (``silver_{train,dev}_v2.json``, B6 item 3,
reports/B6_dicey_terms.md §2.3) with the same hyperparameters and epoch selection; records go
to ``runs/b6_model_v2/`` and weights to ``models/b6_v2/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

DATA = ROOT / "data" / "benchmarks" / "b6"
RUNS = ROOT / "runs" / "b6_model"
MODELS = ROOT / "models" / "b6"
BASES = {"InLegalBERT": "law-ai/InLegalBERT", "ModernBERT-large": "answerdotai/ModernBERT-large"}
REVISIONS: dict[str, str] = {}   # arm -> pinned Hugging Face commit; unset arms load the default branch
LR, BATCH, ACCUM, MAX_LEN, MAX_EPOCHS, PATIENCE = 2e-5, 8, 2, 512, 4, 2


def f1s(probs, labels, flags_idx):
    out = []
    for j in flags_idx:
        pairs = [(p[j] >= 0.5, y[j]) for p, y in zip(probs, labels, strict=True) if y[j] != -1]
        tp = sum(a and b == 1 for a, b in pairs)
        fp = sum(a and b == 0 for a, b in pairs)
        fn = sum((not a) and b == 1 for a, b in pairs)
        out.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    return out


def train_one(name: str, seed: int) -> None:
    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    tag = f"{name}-s{seed}"
    record = RUNS / f"{tag}.json"
    if record.exists():
        return
    train = json.loads((DATA / f"silver_train{SUFFIX}.json").read_text("utf-8"))
    dev = json.loads((DATA / f"silver_dev{SUFFIX}.json").read_text("utf-8"))
    gold = json.loads((DATA / "gold_texts.json").read_text("utf-8"))
    torch.manual_seed(seed)
    np.random.seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.cuda.reset_peak_memory_stats()
    dev_ = torch.device("cuda")
    rev = REVISIONS.get(name)
    tok = AutoTokenizer.from_pretrained(BASES[name], revision=rev)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASES[name], revision=rev, num_labels=len(FLAGS),
        problem_type="multi_label_classification").to(dev_)

    def enc(rows, with_labels=True):
        e = tok([r["text"] for r in rows], truncation=True, max_length=MAX_LEN,
                padding="max_length", return_tensors="pt")
        items = [{k: v[i] for k, v in e.items()} for i in range(len(rows))]
        if with_labels:
            for it, r in zip(items, rows, strict=True):
                it["labels"] = torch.tensor([r["labels"][f] for f in FLAGS], dtype=torch.float)
        return items

    tr, dv, gd = enc(train), enc(dev), enc(gold, with_labels=False)
    loader = DataLoader(tr, batch_size=BATCH, shuffle=True)
    opt = torch.optim.AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    steps = max(len(loader) // ACCUM, 1) * MAX_EPOCHS
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=LR, total_steps=steps, pct_start=0.1)
    scaler = torch.amp.GradScaler("cuda")
    bce = torch.nn.BCEWithLogitsLoss(reduction="none")

    @torch.no_grad()
    def predict(items, model=model):
        model.eval()
        out = []
        for i in range(0, len(items), 32):
            batch = {k: torch.stack([x[k] for x in items[i:i + 32]]).to(dev_)
                     for k in items[0] if k != "labels"}
            with torch.autocast("cuda", dtype=torch.float16):
                out += torch.sigmoid(model(**batch).logits.float()).cpu().tolist()
        return out

    dev_labels = [[r["labels"][f] for f in FLAGS] for r in dev]
    scored = [j for j, f in enumerate(FLAGS) if any(y[j] == 1 for y in dev_labels)]
    best, best_epoch, bad, best_state, curve = -1.0, 0, 0, None, []
    start = time.perf_counter()
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        opt.zero_grad(set_to_none=True)
        for step, batch in enumerate(loader):
            y = batch.pop("labels").to(dev_)
            batch = {k: v.to(dev_) for k, v in batch.items()}
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(**batch).logits.float()
            mask = (y != -1).float()
            loss = (bce(logits, y.clamp(min=0)) * mask).sum() / mask.sum().clamp(min=1) / ACCUM
            scaler.scale(loss).backward()
            if (step + 1) % ACCUM == 0:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                if sched.last_epoch < steps - 1:
                    sched.step()
        per = f1s(predict(dv), dev_labels, scored)
        score = sum(per) / len(per)
        curve.append({"epoch": epoch, "macro_f1": round(score, 4),
                      "per_flag": {FLAGS[j]: round(v, 4) for j, v in zip(scored, per, strict=True)}})
        print(f"  {tag} epoch {epoch}: silver-dev macro-F1 {score:.4f}", flush=True)
        if score > best:
            best, best_epoch, bad = score, epoch, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                break
    secs = time.perf_counter() - start
    model.load_state_dict(best_state)
    save = MODELS / tag
    save.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(save, safe_serialization=True)
    tok.save_pretrained(save)
    sha = hashlib.sha256((save / "model.safetensors").read_bytes()).hexdigest()
    gold_probs = predict(gd)
    write_json(record, {
        "model": BASES[name], **({"revision": rev} if rev else {}), "arm": name, "seed": seed, "lr": LR, "batch": BATCH * ACCUM,
        "max_len": MAX_LEN, "best_epoch": best_epoch, "best_silver_dev_macro_f1": round(best, 4),
        "curve": curve, "train_seconds": round(secs, 1), "device": torch.cuda.get_device_name(0),
        "peak_gpu_mem_mb": round(torch.cuda.max_memory_allocated() / 2**20, 1),
        "saved_to": str(save), "weights_sha256": sha, "flags": FLAGS,
        "gold_predictions": {g["text_id"]: p for g, p in zip(gold, gold_probs, strict=True)}},
        script=__file__, seed=seed,
        inputs=[DATA / f"silver_train{SUFFIX}.json", DATA / f"silver_dev{SUFFIX}.json"])
    del model, best_state
    torch.cuda.empty_cache()
    print(f"{tag}: best epoch {best_epoch}, silver-dev {best:.4f}, {secs / 60:.1f} min", flush=True)


SUFFIX = ""


def main() -> None:
    global RUNS, MODELS, SUFFIX
    ap = argparse.ArgumentParser()
    ap.add_argument("--silver", default="v1", choices=["v1", "v2"])
    ap.add_argument("--arms", nargs="*", default=list(BASES))
    args = ap.parse_args()
    if args.silver == "v2":
        SUFFIX = "_v2"
        RUNS, MODELS = ROOT / "runs" / "b6_model_v2", ROOT / "models" / "b6_v2"
    RUNS.mkdir(parents=True, exist_ok=True)
    for name in args.arms:
        for seed in range(5):
            train_one(name, seed)


if __name__ == "__main__":
    main()
