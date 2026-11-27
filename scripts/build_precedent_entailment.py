"""Precompute the entailment model's reading of every award the Appeal screen
can offer as a precedent (A5).

The Appeal screen offers at most three awards from the BM25 index, each
decided for the policyholder and carrying a case number. For each, it shows
what the A3 entailment model (``models/entailment``, InLegalBERT + ContractNLI,
the demo build) reads in the award about the ground the user's dispute is on:
did the insurer plead that ground and the Ombudsman reject it (CONTRADICTED),
uphold it (ENTAILED), or is it not in issue (NOT_MENTIONED).

**Why precomputed.** The model reads the award's text. The laptop does not
carry award text: the BM25 index keeps citation fields only, for privacy
(``models/build_records/bm25.json`` ``excluded_for_privacy``). So the model is
run here, once, over those awards and the 13 health ground hypotheses, and
only its outputs (labels and probabilities, no text) are committed, to
``data/precedents/entailment.json``. Same artefact, same call as the
``/api/entailment`` endpoint (tokeniser truncation at 512 tokens); the first
24 pairs are re-run through the endpoint's own code and must agree.

The premise is cut exactly as the A3 dataset cuts it (``truncate_premise``:
before the Ombudsman's reasoning), so the model sees what it was trained to
see. An award whose premise is too short after the cut gets no reading.

Each award also records whether it was in the model's **training split**: for
those, the reading is what the model learnt, not a test of it.

    python scripts/build_precedent_entailment.py            # CPU, about 10-20 min
    python scripts/build_precedent_entailment.py --limit 20 # a quick check
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.models import ENTAILMENT_LABELS, MAX_PREMISE_TOKENS, LocalProvider  # noqa: E402
from bima.eval.entailment import (  # noqa: E402
    MAX_AWARD_CHARS,
    MAX_PREMISE_CHARS,
    MIN_PREMISE_CHARS,
    SAMPLEABLE,
    build_hypothesis,
    truncate_premise,
)
from bima.runprov import write_json  # noqa: E402

MODELS = ROOT / "models"
AWARDS = ROOT / "data" / "processed" / "awards.jsonl"
A3 = ROOT / "data" / "processed" / "a3_entailment"
OUT = ROOT / "data" / "precedents" / "entailment.json"
BATCH = 16
CHECK = 24


def offered(index_awards: list[dict]) -> list[dict]:
    """The awards `api.appeal._suggest_precedents` can show."""
    return [a for a in index_awards
            if a.get("case_no") and a.get("outcome") == "allowed"]


def premise_of(full_text: str) -> str | None:
    if len(full_text) > MAX_AWARD_CHARS:
        return None
    premise, _ = truncate_premise(full_text)
    if len(premise) < MIN_PREMISE_CHARS:
        return None
    return premise[-MAX_PREMISE_CHARS:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    import torch
    provider = LocalProvider(MODELS)
    ok, why = provider.verify("entailment")
    if not ok:
        print(f"entailment model unavailable: {why}", file=sys.stderr)
        return 1
    with open(MODELS / "bm25" / "index.pkl", "rb") as fh:
        index = pickle.load(fh)                                  # noqa: S301
    awards = offered(index["awards"])[: args.limit]
    wanted = {a["award_id"] for a in awards}
    text: dict[str, str] = {}
    with open(AWARDS, encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            if row["award_id"] in wanted and row["award_id"] not in text:
                text[row["award_id"]] = row.get("full_text") or ""
    split_of: dict[str, str] = {}
    for split in ("train", "dev", "test"):
        with open(A3 / f"{split}.jsonl", encoding="utf-8") as fh:
            for line in fh:
                split_of.setdefault(json.loads(line)["award_id"], split)

    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(MODELS / "entailment"))
    model = AutoModelForSequenceClassification.from_pretrained(str(MODELS / "entailment"))
    model.eval()
    torch.manual_seed(0)

    grounds = [g.value for g in SAMPLEABLE]
    hyps = [build_hypothesis(g) for g in SAMPLEABLE]
    pairs: list[tuple[str, int, str]] = []               # award, ground index, premise
    skipped: dict[str, str] = {}
    for a in awards:
        p = premise_of(text.get(a["award_id"], ""))
        if p is None:
            skipped[a["award_id"]] = ("award text missing, too long (several awards "
                                      "fused) or too short once the reasoning is cut")
            continue
        pairs += [(a["award_id"], i, p) for i in range(len(hyps))]

    probs: dict[str, list[list[float]]] = {}
    t0 = time.time()
    with torch.no_grad():
        for start in range(0, len(pairs), BATCH):
            chunk = pairs[start:start + BATCH]
            enc = tok([p for _, _, p in chunk], [hyps[i] for _, i, _ in chunk],
                      truncation=True, max_length=MAX_PREMISE_TOKENS,
                      padding=True, return_tensors="pt")
            out = torch.softmax(model(**enc).logits, dim=-1).tolist()
            for (aid, i, _), pr in zip(chunk, out, strict=True):
                probs.setdefault(aid, [None] * len(hyps))[i] = [round(x, 4) for x in pr]
            if start % (BATCH * 40) == 0:
                print(f"  {start + len(chunk):>6} / {len(pairs)}  {time.time() - t0:6.0f} s",
                      flush=True)

    # The endpoint's own code path must agree on the first pairs.
    agree = 0
    checked = pairs[:CHECK]
    for aid, i, p in checked:
        ref = provider.entailment(p, hyps[i])
        mine = probs[aid][i]
        best = ENTAILMENT_LABELS[max(range(3), key=lambda k: mine[k])]
        agree += int(ref.value == best and abs(ref.confidence - max(mine)) < 1e-3)

    payload = {
        "model": provider.describe("entailment"),
        "labels": ENTAILMENT_LABELS,
        "grounds": grounds,
        "hypotheses": hyps,
        "awards": {aid: {"split": split_of.get(aid), "probabilities": pr}
                   for aid, pr in sorted(probs.items())},
        "skipped": skipped,
        "counts": {"offered_awards": len(awards), "read": len(probs),
                   "skipped": len(skipped), "pairs": len(pairs),
                   "in_a3_train": sum(split_of.get(a) == "train" for a in probs),
                   "in_a3_dev": sum(split_of.get(a) == "dev" for a in probs),
                   "in_a3_test": sum(split_of.get(a) == "test" for a in probs)},
        "endpoint_agreement": f"{agree}/{len(checked)}",
        "seconds": round(time.time() - t0, 1),
        "note": ("Labels and probabilities only; no award text. Premise cut as "
                 "in A3 (truncate_premise), tokeniser truncation at 512."),
    }
    write_json(OUT, payload, script=__file__,
               inputs=[MODELS / "bm25" / "index.pkl", AWARDS,
                       MODELS / "entailment" / "model.safetensors"])
    print(f"  wrote {OUT}  {payload['counts']}  endpoint agreement {agree}/{len(checked)}")
    return 0 if agree == len(checked) else 1


if __name__ == "__main__":
    sys.exit(main())
