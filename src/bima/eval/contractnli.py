"""Load ContractNLI into the same (premise, hypothesis, label) shape as A3.

ContractNLI is the intermediate task in the transfer chain, and it is the
right one because it is structurally identical to what we ask of the
ombudsman corpus: a fixed set of hypotheses tested against a whole contract,
answered with Entailment / Contradiction / **NotMentioned**.

That third class is the reason for choosing it over any 2-way NLI set.
Insurers deny on grounds a policy does not contain, so a model that can only
say "supported" or "refuted" has nowhere to put the commonest real answer.

The label names are mapped onto ours exactly:

    Entailment    -> ENTAILED
    Contradiction -> CONTRADICTED
    NotMentioned  -> NOT_MENTIONED
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

LABEL_MAP = {
    "Entailment": "ENTAILED",
    "Contradiction": "CONTRADICTED",
    "NotMentioned": "NOT_MENTIONED",
}


@dataclass
class NliExample:
    example_id: str
    premise: str
    hypothesis: str
    label: str
    hypothesis_key: str
    document_id: str
    split: str


def load_split(path: Path, split: str, *, max_premise_chars: int = 20_000) -> list[NliExample]:
    """Read one ContractNLI json file into flat examples.

    An NDA runs to tens of thousands of characters while an encoder sees 512
    tokens, so the premise is truncated. The tail is kept, matching what the
    ombudsman builder does, so the two stages of the transfer chain present
    the same shape of input.
    """
    payload = json.loads(path.read_text(encoding="utf-8"))
    hypotheses = {
        key: meta["hypothesis"] for key, meta in payload["labels"].items()
    }

    out: list[NliExample] = []
    for doc in payload["documents"]:
        text = doc["text"]
        if len(text) > max_premise_chars:
            text = text[-max_premise_chars:]
        for annotation_set in doc.get("annotation_sets", []):
            for key, annotation in annotation_set.get("annotations", {}).items():
                choice = annotation.get("choice")
                label = LABEL_MAP.get(choice)
                if label is None or key not in hypotheses:
                    continue
                out.append(NliExample(
                    example_id=f"cnli-{doc['id']}-{key}",
                    premise=text,
                    hypothesis=hypotheses[key],
                    label=label,
                    hypothesis_key=key,
                    document_id=str(doc["id"]),
                    split=split,
                ))
    return out


def load(root: Path) -> dict[str, list[NliExample]]:
    """Load train/dev/test. Handles the zip's nested directory."""
    base = root / "contract-nli"
    if not base.exists():
        base = root
    return {
        split: load_split(base / f"{split}.json", split)
        for split in ("train", "dev", "test")
        if (base / f"{split}.json").exists()
    }


def main() -> None:
    from collections import Counter

    root = Path(__file__).resolve().parents[3] / "data" / "raw" / "transfer" / "contractnli"
    out_dir = Path(__file__).resolve().parents[3] / "data" / "processed" / "contractnli"
    out_dir.mkdir(parents=True, exist_ok=True)

    splits = load(root)
    if not splits:
        print(f"no ContractNLI files under {root}")
        return

    for split, examples in splits.items():
        labels = Counter(e.label for e in examples)
        docs = len({e.document_id for e in examples})
        print(f"{split:<6} {len(examples):6d} examples, {docs:4d} documents, "
              f"{len({e.hypothesis_key for e in examples}):2d} hypotheses")
        for label, n in labels.most_common():
            print(f"         {label:<16} {n:6d}  {n / len(examples):5.1%}")

        path = out_dir / f"{split}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for ex in examples:
                fh.write(json.dumps(ex.__dict__, ensure_ascii=False) + "\n")
        print(f"         -> {path}")

    total = sum(len(v) for v in splits.values())
    print(f"\ntotal {total} examples "
          f"(the paper reports 10,319 across 607 NDAs x 17 hypotheses)")


if __name__ == "__main__":
    main()
