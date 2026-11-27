"""A3: B6 clause-classifier probabilities for every clause, and for silver-dev.

    python scripts/predict_b6_clauses.py        # GPU, about 10 minutes

The mean sigmoid probability of B6's five ModernBERT-large seeds
(docs/TERM_FLAGS.md §2: the mean is fixed in advance so no seed is picked by
score), for

* every distinct clause text of the 133 parsed documents
  (``data/processed/clauses/distinct_texts.jsonl``, 11,447 texts), and
* the 1,311 silver-dev texts, from which the provisional thresholds are set.

Weights are Track B's (``models/b6/`` in its worktree, read-only; path from
``B6_MODELS``); their sha256 is checked against Track B's run records.
Writes ``results/a3_clause_probs.json``.

The retrained model of B6 item 3 (relabelled silver, ``scripts/train_b6_classifier.py
--silver v2``): ``B6_MODELS=models/b6_v2 B6_RECORDS=runs/b6_model_v2 B6_SILVER=v2``; silver-dev
is then the v2 file.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.models.term_prelabel import FLAGS  # noqa: E402
from bima.runprov import write_json  # noqa: E402

B6 = Path(os.environ.get("B6_MODELS", r"C:\Users\dc163\Desktop\bima-trackB\models\b6"))
RECORDS = Path(os.environ.get("B6_RECORDS", B6.parents[1] / "runs" / "b6_model"))
SILVER = os.environ.get("B6_SILVER", "v1")
TEXTS = ROOT / "data" / "processed" / "clauses" / "distinct_texts.jsonl"
DEV = ROOT / "data" / "benchmarks" / "b6" / ("silver_dev_v2.json" if os.environ.get("B6_SILVER") == "v2"
                                             else "silver_dev.json")
OUT = ROOT / "results" / "a3_clause_probs.json"
SEEDS = range(5)
MAX_LEN = 512           # as trained (scripts/train_b6_classifier.py)


def main() -> None:
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    texts = [json.loads(x) for x in TEXTS.read_text(encoding="utf-8").splitlines()]
    dev = json.loads(DEV.read_text(encoding="utf-8"))
    rows = [(t["text_id"], t["text"]) for t in texts] + [(d["text_id"], d["text"]) for d in dev]
    # Longest first, so each batch pads to a similar length.
    order = sorted(range(len(rows)), key=lambda i: -len(rows[i][1]))
    device = torch.device("cuda")
    sums = [[0.0] * len(FLAGS) for _ in rows]
    shas = {}
    start = time.perf_counter()
    for seed in SEEDS:
        path = B6 / f"ModernBERT-large-s{seed}"
        sha = hashlib.sha256((path / "model.safetensors").read_bytes()).hexdigest()
        recorded = json.loads((RECORDS / f"ModernBERT-large-s{seed}.json")
                              .read_text(encoding="utf-8"))["weights_sha256"]
        if sha != recorded:
            raise SystemExit(f"seed {seed}: weights {sha[:12]} != run record {recorded[:12]}")
        shas[f"s{seed}"] = sha
        tok = AutoTokenizer.from_pretrained(path)
        model = AutoModelForSequenceClassification.from_pretrained(path).to(device).eval()
        with torch.no_grad():
            for b in range(0, len(order), 32):
                idx = order[b:b + 32]
                enc = tok([rows[i][1] for i in idx], truncation=True, max_length=MAX_LEN,
                          padding=True, return_tensors="pt").to(device)
                with torch.autocast("cuda", dtype=torch.float16):
                    probs = torch.sigmoid(model(**enc).logits.float()).cpu().tolist()
                for i, p in zip(idx, probs, strict=True):
                    for j, v in enumerate(p):
                        sums[i][j] += v
        del model
        torch.cuda.empty_cache()
        print(f"seed {seed} done, {time.perf_counter() - start:.0f} s", flush=True)
    mean = [[round(v / len(SEEDS), 5) for v in s] for s in sums]
    n = len(texts)
    write_json(OUT, {
        "flags": FLAGS, "model": "answerdotai/ModernBERT-large (B6), mean of seeds 0-4"
                 + (", retrained on silver v2 (B6 item 3)" if SILVER == "v2" else ""),
        "silver": SILVER,
        "weights_sha256": shas, "max_len": MAX_LEN,
        "clauses": {rows[i][0]: mean[i] for i in range(n)},
        "silver_dev": {rows[i][0]: mean[i] for i in range(n, len(rows))},
        "seconds": round(time.perf_counter() - start, 1),
        "device": torch.cuda.get_device_name(0)},
        script=__file__, inputs=[TEXTS, DEV])
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
