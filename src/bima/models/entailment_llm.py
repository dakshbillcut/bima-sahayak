"""A3's LLM arm: the other half of the cost column.

A3 measured five fine-tuned encoders on clause-denial entailment. The finding
was that a 109M-parameter transfer chain matches a 396M model at a quarter of
the latency — but a cost comparison with only fine-tuned models on it answers a
question nobody asks. The real alternative to fine-tuning a small encoder is
not fine-tuning a large one; it is calling an API and training nothing.

So this arm exists to put a price and a latency next to the F1. A fine-tuned
InLegalBERT runs at 4.5 ms an example on a GPU you already own, forever, after
one training run. An API call runs at hundreds of milliseconds and costs money
every single time. If the API wins on accuracy the trade is worth arguing
about; if it does not, the argument is over.

**Zero-shot and few-shot, both.** Zero-shot alone would be an unfair comparison
with a model that saw 2,812 training examples, and the few-shot arm is the
honest upper bound on what prompting buys without training. The examples are
drawn from the *train* split, never from dev or test, and they are fixed rather
than retrieved per query, so the arm cannot smuggle in a retriever.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from ..eval.metrics import classification_report
from .llm import LlmClient

LABELS = ["ENTAILED", "CONTRADICTED", "NOT_MENTIONED"]

SYSTEM = (
    "You decide whether an Indian insurance ombudsman's award supports a "
    "statement about why a claim was denied. You answer with one label and "
    "nothing else."
)

TASK = """Read the award extract, then decide how it bears on the statement.

ENTAILED       the award supports the statement: this ground was pleaded AND
               the ombudsman accepted it, so the denial on this ground stood.
CONTRADICTED   the award contradicts the statement: this ground was pleaded
               and the ombudsman rejected it, or held the denial bad.
NOT_MENTIONED  the award does not deal with this ground at all.

The distinction that matters is between CONTRADICTED and NOT_MENTIONED: a
ground the ombudsman considered and threw out is not the same as one nobody
raised."""

PROMPT = """{task}
{shots}
AWARD EXTRACT
-------------
{premise}

STATEMENT
---------
{hypothesis}

Answer with exactly one of ENTAILED, CONTRADICTED, NOT_MENTIONED."""

SHOT = """
EXAMPLE {n}
AWARD EXTRACT
-------------
{premise}

STATEMENT
---------
{hypothesis}

Answer: {label}
"""

#: How much of an award to show. The encoders see 2,000 characters of the
#: observations section; giving the LLM materially more would be comparing
#: a different task.
PREMISE_CHARS = 2_000

#: The label has to be matched as a whole token. "NOT_MENTIONED" contains
#: neither of the other two, but a bare search for "ENTAILED" also matches
#: inside a model that wrote "NOT ENTAILED", which is how a three-class task
#: quietly becomes a two-class one.
LABEL_PAT = re.compile(
    r"(?<![A-Z_])(NOT[\s_]*MENTIONED|(?<!NOT[\s_])(?:CONTRADICTED|ENTAILED))"
    r"(?![A-Z_])")


def parse_label(text: str) -> str | None:
    """The last whole label token in the reply, or None.

    Last rather than first: a model that reasons before answering restates the
    options on the way. ``NOT_MENTIONED`` is checked before the others by the
    alternation order, because "NOT MENTIONED" written with a space would
    otherwise be read as a bare mention of neither.
    """
    matches = LABEL_PAT.findall((text or "").upper())
    if not matches:
        return None
    return re.sub(r"[\s_]+", "_", matches[-1])


def build_shots(train_rows: list[dict], k: int) -> str:
    """One fixed example per label, cycling, drawn from train only.

    Balanced on purpose. Sampling the train split at random would hand the
    model the 56/99/198 prior as well as the format, and a prompt that encodes
    the answer distribution is measuring the prior, not the reasoning.
    """
    if k <= 0:
        return ""
    by_label: dict[str, list[dict]] = {label: [] for label in LABELS}
    for row in train_rows:
        if row["label"] in by_label:
            by_label[row["label"]].append(row)

    picked: list[dict] = []
    while len(picked) < k:
        added = False
        for label in LABELS:
            pool = by_label[label]
            index = len(picked) // len(LABELS)
            if index < len(pool) and len(picked) < k:
                picked.append(pool[index])
                added = True
        if not added:
            break

    return "".join(
        SHOT.format(n=i, premise=row["premise"][:PREMISE_CHARS],
                    hypothesis=row["hypothesis"], label=row["label"])
        for i, row in enumerate(picked, 1)
    )


@dataclass
class LlmEntailmentResult:
    arm: str
    model: str
    n: int
    macro_f1: float
    accuracy: float
    per_class_f1: dict[str, float]
    #: Replies from which no label could be read. These are scored as wrong
    #: rather than dropped: an arm that answers nothing on a third of the set
    #: and is perfect on the rest has not scored well.
    unparsed: int
    unparsed_rate: float
    cost_usd: float
    cost_per_1k_usd: float
    ms_per_example: float
    confusion: dict = field(default_factory=dict)
    predictions: list[dict] = field(default_factory=list)


def run(
    client: LlmClient,
    test_rows: list[dict],
    *,
    shots: str = "",
    arm: str = "zero_shot",
    budget_usd: float = 1.0,
) -> LlmEntailmentResult:
    gold: list[str] = []
    pred: list[str] = []
    predictions: list[dict] = []
    unparsed = 0
    start = time.perf_counter()

    for row in test_rows:
        if client.usage.cost_usd >= budget_usd:
            break
        response = client.complete(
            PROMPT.format(task=TASK, shots=shots,
                          premise=row["premise"][:PREMISE_CHARS],
                          hypothesis=row["hypothesis"]),
            system=SYSTEM, max_tokens=1_000, temperature=0.0,
        )
        label = parse_label(response.text) if response.ok else None
        if label not in LABELS:
            unparsed += 1
            # Scored as a definite miss. Dropping it would let an arm improve
            # its F1 by refusing the hard examples, which is the failure mode
            # that made A1's empty-output arm look like the most accurate one.
            label = next(x for x in LABELS if x != row["label"])
        gold.append(row["label"])
        pred.append(label)
        predictions.append({"example_id": row["example_id"],
                            "gold": row["label"], "pred": label,
                            "error": response.error})

    elapsed_ms = (time.perf_counter() - start) * 1000
    report = classification_report(gold, pred, LABELS)
    n = max(len(gold), 1)
    return LlmEntailmentResult(
        arm=arm, model=client.model, n=len(gold),
        macro_f1=report.macro_f1, accuracy=report.accuracy,
        per_class_f1={k: v["f1"] for k, v in report.per_class.items()},
        unparsed=unparsed, unparsed_rate=unparsed / n,
        cost_usd=client.usage.cost_usd,
        cost_per_1k_usd=client.usage.cost_usd / n * 1_000,
        ms_per_example=elapsed_ms / n,
        confusion=report.confusion,
        predictions=predictions,
    )


def to_json(results: list[LlmEntailmentResult]) -> str:
    return json.dumps([r.__dict__ for r in results], indent=2, default=str)
