"""LoRA fine-tuning of whisper-medium on the synthetic speech (docs/VOICE_ADAPT.md §7).

Never reads the 30 real clips. Selection is on the synthetic dev split only
(held-out sentences, held-out voices). Keeps only the best adapter, under
models/voice_adapt/<arm>/ (git-ignored), and writes a small training record
to reports/A1_voice_adapt_training_<arm>.json.

    python scripts/voice_adapt_train.py --arm encdec       # primary
    python scripts/voice_adapt_train.py --arm dec          # secondary
    python scripts/voice_adapt_train.py --arm encdec --lr 1e-4 --tag lr1e-4   # the one fallback
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from bima.speech.textnorm import word_errors, words  # noqa: E402
from voice_adapt_data import (  # noqa: E402
    BASE_MODEL,
    DEVICE,
    Collator,
    SpeechSet,
    items,
    transcribe,
)

TARGETS = {
    "encdec": r".*(encoder|decoder)\.layers\.\d+\.(self_attn|encoder_attn)\.(q_proj|k_proj|v_proj|out_proj)",
    "dec": r".*decoder\.layers\.\d+\.(self_attn|encoder_attn)\.(q_proj|k_proj|v_proj|out_proj)",
}


def dev_wer(model, processor, dev: SpeechSet) -> tuple[float, dict]:
    by_lang: dict[str, list[int]] = {}
    for i, r in enumerate(dev.rows):
        by_lang.setdefault(r["lang"], []).append(i)
    errs = refs = 0
    per = {}
    for lang, idx in by_lang.items():
        hyps = transcribe(model, processor, [dev.audio(i) for i in idx], lang)
        e = sum(word_errors(words(dev.rows[i]["text"]), words(h)) for i, h in zip(idx, hyps, strict=True))
        n = sum(len(words(dev.rows[i]["text"])) for i in idx)
        per[lang] = round(e / n, 4)
        errs += e
        refs += n
    return errs / refs, per


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=sorted(TARGETS), required=True)
    ap.add_argument("--lr", type=float, default=5e-4)
    ap.add_argument("--tag", default="")
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--accum", type=int, default=2)
    ap.add_argument("--eval-every", type=int, default=150)
    ap.add_argument("--patience", type=int, default=4)
    ap.add_argument("--max-steps", type=int, default=None, help="smoke test only")
    args = ap.parse_args()

    import torch
    from peft import LoraConfig, get_peft_model
    from torch.utils.data import DataLoader
    from transformers import WhisperForConditionalGeneration, WhisperProcessor
    from transformers.optimization import get_linear_schedule_with_warmup

    torch.manual_seed(0)
    np.random.seed(0)
    name = args.arm + (f"_{args.tag}" if args.tag else "")
    out_dir = ROOT / "models" / "voice_adapt" / name
    tmp_best = out_dir.with_name(name + "_best_tmp")

    processor = WhisperProcessor.from_pretrained(BASE_MODEL)
    train_rows, dev_rows = items("train"), items("dev")
    assert train_rows and dev_rows
    assert not {r["sentence_id"] for r in train_rows} & {r["sentence_id"] for r in dev_rows}
    train = SpeechSet(train_rows, processor.feature_extractor, train=True)
    dev = SpeechSet(dev_rows, processor.feature_extractor, train=False)
    print(f"train {len(train)} clips, dev {len(dev)} clips", flush=True)

    model = WhisperForConditionalGeneration.from_pretrained(BASE_MODEL, dtype=torch.bfloat16)
    model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=32, lora_alpha=64, lora_dropout=0.05,
                                             target_modules=TARGETS[args.arm], bias="none"))
    model.print_trainable_parameters()
    model.to(DEVICE)
    model.base_model.model.gradient_checkpointing_enable(
        gradient_checkpointing_kwargs={"use_reentrant": False})

    model.eval()
    with model.disable_adapter():
        base_wer, base_per = dev_wer(model, processor, dev)
    print(f"base dev WER {base_wer:.4f} {base_per}", flush=True)

    collate = Collator(processor.tokenizer)
    steps_per_epoch = math.ceil(len(train) / (args.batch * args.accum))
    total = steps_per_epoch * args.epochs if args.max_steps is None else args.max_steps
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr,
                            weight_decay=0.0)
    sched = get_linear_schedule_with_warmup(opt, 50, total)

    log = [{"step": 0, "dev_wer": base_wer, "dev_wer_by_lang": base_per, "note": "base model"}]
    best, best_step, bad = float("inf"), None, 0
    step, t0, stop = 0, time.time(), False
    for epoch in range(args.epochs):
        train.epoch = epoch
        g = torch.Generator()
        g.manual_seed(epoch)
        loader = DataLoader(train, batch_size=args.batch, shuffle=True, collate_fn=collate,
                            num_workers=4, generator=g)
        model.train()
        running = []
        for k, batch in enumerate(loader):
            batch = {key: v.to(DEVICE) for key, v in batch.items()}
            batch["input_features"] = batch["input_features"].to(torch.bfloat16)
            with torch.autocast(DEVICE, dtype=torch.bfloat16):
                loss = model(**batch).loss / args.accum
            if not torch.isfinite(loss):
                raise SystemExit(f"loss is {loss.item()} at step {step}: diverged")
            loss.backward()
            running.append(loss.item() * args.accum)
            if (k + 1) % args.accum:
                continue
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            if step % 25 == 0:
                print(f"epoch {epoch} step {step}/{total} loss {np.mean(running[-50:]):.4f} "
                      f"{time.time() - t0:.0f}s", flush=True)
            if step % args.eval_every == 0 or step == total:
                model.eval()
                w, per = dev_wer(model, processor, dev)
                model.train()
                log.append({"step": step, "epoch": epoch, "dev_wer": w, "dev_wer_by_lang": per,
                            "train_loss": float(np.mean(running[-50:])),
                            "seconds": round(time.time() - t0)})
                print(f"step {step}: dev WER {w:.4f} {per} (best {best:.4f})", flush=True)
                if w < best:
                    best, best_step, bad = w, step, 0
                    if tmp_best.exists():
                        shutil.rmtree(tmp_best)
                    model.save_pretrained(str(tmp_best))
                else:
                    bad += 1
                    if bad >= args.patience:
                        stop = True
            if stop or step >= total:
                break
        if stop or step >= total:
            break

    if out_dir.exists():
        shutil.rmtree(out_dir)
    if tmp_best.exists():
        tmp_best.rename(out_dir)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True).stdout.strip()
    record = {
        "arm": args.arm, "name": name, "base_model": BASE_MODEL,
        "lora": {"r": 32, "alpha": 64, "dropout": 0.05, "target_modules": TARGETS[args.arm]},
        "lr": args.lr, "warmup": 50, "epochs_max": args.epochs, "batch": args.batch,
        "accum": args.accum, "eval_every": args.eval_every, "patience": args.patience,
        "train_clips": len(train), "dev_clips": len(dev), "steps_run": step,
        "base_dev_wer": base_wer, "base_dev_wer_by_lang": base_per,
        "best_dev_wer": best, "best_step": best_step,
        "fallback_condition_met": bool(best > base_wer),
        "adapter_dir": str(out_dir.relative_to(ROOT)).replace("\\", "/"),
        "log": log, "gpu": torch.cuda.get_device_name(0) if DEVICE == "cuda" else "cpu",
        "seconds": round(time.time() - t0),
        "command": "python scripts/voice_adapt_train.py " + " ".join(sys.argv[1:]),
        "commit": commit, "date": f"{datetime.now(UTC):%Y-%m-%d}",
        "data": "data/voice/adapt/sentences.csv sha256 in data/manifests/voice_adapt_sentences.sha256",
    }
    rec_path = ROOT / "reports" / f"A1_voice_adapt_training_{name}.json"
    if args.max_steps is None:
        rec_path.write_bytes((json.dumps(record, indent=1) + "\n").encode())
    print(json.dumps({k: v for k, v in record.items() if k != "log"}, indent=1))


if __name__ == "__main__":
    main()
