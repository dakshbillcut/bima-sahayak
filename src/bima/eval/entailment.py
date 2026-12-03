"""Build the A3 clause-denial entailment dataset from ombudsman awards.

## The task

Isomorphic to ContractNLI, which is why the transfer chain works. A hypothesis
is tested against a document and gets one of three labels, including a
**NotMentioned** class:

    premise      the fact pattern: what happened, and what the insurer pleaded
    hypothesis   "The insurer validly denied this claim on the ground of X."
    label        ENTAILED       the ombudsman upheld the repudiation
                 CONTRADICTED   the ombudsman set it aside
                 NOT_MENTIONED  that ground was never raised in this case

The NotMentioned class is not a convenience. Insurers deny on grounds the
policy does not contain and grounds they never pleaded, so "this ground was
not in issue" has to be a first-class prediction. No 2-way NLI set gives you
that label, which is exactly why ContractNLI is the right intermediate task.

## Leakage control, which is the whole difficulty

An award states its own answer. "In the result the complaint is dismissed"
sits in the same document as the facts, so a model trained on raw award text
learns to find the verdict sentence and nothing else. That model would score
brilliantly and be worthless.

Section segmentation only fires on 44% of awards, so it cannot be the defence.
Instead every premise is **truncated before the ombudsman starts reasoning**,
by the strictest cut available:

    1. observations   cut at the observations/conclusion marker      (strictest)
    2. holding        cut at the sentence the outcome was read from
    3. ratio          cut at 60% of the text                         (weakest)

The method used is recorded per example, so results can be reported on the
strict subset alone. Denial grounds are re-extracted **from the truncated
premise only** — a ground the ombudsman mentions while rejecting it is not a
ground the insurer pleaded, and counting it would leak the answer through the
hypothesis.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from enum import Enum
from pathlib import Path

from ..parsing.award_parser import (
    SECTION_PATTERNS,
    classify_grounds,
    classify_outcome,
)
from ..schemas.award import DenialGround

#: Minimum characters a premise must retain to be usable. Below this the
#: truncation has eaten the case and the example is noise.
MIN_PREMISE_CHARS = 350

#: Maximum characters a single award may plausibly run to. Anything longer is
#: a splitter failure, not a long award: the case-number anchor was missed and
#: one block swallowed several awards, or an entire bundle. The first build
#: produced a 245,000-character "premise" this way. Such blocks are dropped
#: rather than truncated, because their outcome label belongs to whichever
#: award the holding came from and cannot be trusted for the rest.
MAX_AWARD_CHARS = 60_000

#: Encoders truncate at 512 tokens (~2,000 characters) anyway, so a premise
#: far beyond this contributes nothing but memory. Kept generous so that
#: long-context models have something to work with.
MAX_PREMISE_CHARS = 20_000

#: Outcomes that give an unambiguous 2-way signal. Partially-allowed and
#: settled awards are deliberately excluded: a partial allowance means the
#: ground was neither cleanly upheld nor cleanly rejected, and forcing it into
#: one class would teach the model a distinction the data does not support.
OUTCOME_TO_LABEL = {"dismissed": "ENTAILED", "allowed": "CONTRADICTED"}

#: Natural-language form of each ground, used to build the hypothesis. Written
#: as the insurer's plea, not as a fact, because that is what is being tested.
GROUND_HYPOTHESIS: dict[DenialGround, str] = {
    DenialGround.PRE_EXISTING_DISEASE:
        "the condition treated was a pre-existing disease",
    DenialGround.NON_DISCLOSURE:
        "the insured suppressed or misrepresented a material fact",
    DenialGround.WAITING_PERIOD:
        "the treatment fell within a waiting period",
    DenialGround.POLICY_EXCLUSION:
        "the treatment is barred by an exclusion clause in the policy",
    DenialGround.LATE_INTIMATION:
        "the claim was intimated to the insurer late",
    DenialGround.LATE_SUBMISSION:
        "the claim documents were submitted after the deadline",
    DenialGround.NOT_MEDICALLY_NECESSARY:
        "the hospitalisation was not medically necessary",
    DenialGround.ROOM_RENT_PROPORTIONATE:
        "the room rent exceeded the eligible limit, attracting proportionate deduction",
    DenialGround.SUB_LIMIT:
        "the claim exceeded a sub-limit in the policy",
    DenialGround.NON_PAYABLE_ITEMS:
        "the claim included items that are not payable",
    DenialGround.FRAUD_FABRICATED_DOCUMENTS:
        "the documents submitted in support of the claim were fabricated",
    DenialGround.POLICY_LAPSED:
        "the policy was not in force on the date of the event",
    DenialGround.OUTSIDE_SCOPE:
        "the complaint is outside the scope of this forum",
}

#: Grounds the negative sampler may draw from. OTHER is excluded because
#: "denied on some other ground" is not a testable hypothesis.
SAMPLEABLE = [g for g in GROUND_HYPOTHESIS if g is not DenialGround.OTHER]

OBSERVATION_MARKER = dict(SECTION_PATTERNS)["observations"]


class Label(str, Enum):
    ENTAILED = "ENTAILED"
    CONTRADICTED = "CONTRADICTED"
    NOT_MENTIONED = "NOT_MENTIONED"


@dataclass
class EntailmentExample:
    example_id: str
    award_id: str
    source_doc: str
    premise: str
    hypothesis: str
    label: str
    ground: str
    #: How the premise was truncated: observations | holding | ratio
    truncation: str
    outcome: str
    line: str
    insurer: str | None
    centre: str | None
    award_year: int | None
    split: str = "train"


def truncate_premise(full_text: str) -> tuple[str, str]:
    """Cut the award before the ombudsman reasons. Returns (premise, method)."""
    marker = OBSERVATION_MARKER.search(full_text)
    if marker and marker.start() >= MIN_PREMISE_CHARS:
        return full_text[: marker.start()].strip(), "observations"

    _, evidence = classify_outcome(full_text)
    if evidence:
        # The evidence snippet carries context either side of the match, so
        # locate its opening words rather than the whole span.
        needle = evidence[:60]
        idx = full_text.find(needle)
        if idx >= MIN_PREMISE_CHARS:
            return full_text[:idx].strip(), "holding"

    cut = int(len(full_text) * 0.6)
    return full_text[:cut].strip(), "ratio"


def build_hypothesis(ground: DenialGround) -> str:
    return (
        "The insurer validly denied this claim on the ground that "
        f"{GROUND_HYPOTHESIS[ground]}."
    )


def examples_for_award(
    award: dict,
    *,
    negatives_per_award: int = 2,
    rng_seed: int = 0,
) -> list[EntailmentExample]:
    """Turn one award into positive and NotMentioned examples."""
    outcome = award["outcome"]
    label_for_cited = OUTCOME_TO_LABEL.get(outcome)
    if label_for_cited is None:
        return []

    full_text = award["full_text"]
    # A block this long is several awards fused together by a missed anchor.
    # Its outcome label describes only one of them, so the whole block is
    # unusable rather than merely long.
    if len(full_text) > MAX_AWARD_CHARS:
        return []

    premise, method = truncate_premise(full_text)
    if len(premise) < MIN_PREMISE_CHARS:
        return []
    # Keep the END of the premise: the insurer's pleaded grounds sit late in
    # the fact pattern, just before the ombudsman's reasoning that was cut.
    if len(premise) > MAX_PREMISE_CHARS:
        premise = premise[-MAX_PREMISE_CHARS:]

    # Grounds re-derived from the premise only. A ground the ombudsman names
    # while rejecting it was never the insurer's plea, and including it would
    # leak the holding into the hypothesis.
    pleaded = [g for g in classify_grounds(premise) if g in GROUND_HYPOTHESIS]
    if not pleaded:
        return []

    common = dict(
        award_id=award["award_id"],
        source_doc=award["source_doc"],
        premise=premise,
        truncation=method,
        outcome=outcome,
        line=award["line"],
        insurer=award.get("insurer_normalised"),
        centre=award.get("centre"),
        award_year=award.get("award_year"),
    )

    def make(ground: DenialGround, label: str) -> EntailmentExample:
        digest = hashlib.sha1(
            f"{award['award_id']}|{ground.value}".encode()
        ).hexdigest()[:16]
        return EntailmentExample(
            example_id=digest,
            hypothesis=build_hypothesis(ground),
            label=label,
            ground=ground.value,
            **common,
        )

    out = [make(g, label_for_cited) for g in pleaded]

    # Deterministic negatives: grounds not pleaded here become NotMentioned.
    # Seeded off the award id so the set is reproducible without a global RNG.
    unpleaded = [g for g in SAMPLEABLE if g not in pleaded]
    if unpleaded:
        # Pick distinct grounds by deterministically ordering the candidates
        # and taking a prefix. The previous walk stepped by 7 through
        # `unpleaded` modulo its length, which lands on the same entry twice
        # whenever that length is 7 or 1: an award pleading one of the eight
        # life grounds leaves exactly seven, so both "negatives" were the same
        # ground and the same example_id (silent bug 19). Health's sampleable
        # set is larger, so it almost never hit the collision.
        order = sorted(
            range(len(unpleaded)),
            key=lambda j: hashlib.sha1(
                f"{award['award_id']}|{rng_seed}|{unpleaded[j].value}".encode()
            ).hexdigest(),
        )
        for j in order[:negatives_per_award]:
            out.append(make(unpleaded[j], Label.NOT_MENTIONED.value))

    # No award may emit the same example twice, whatever the sampler does.
    assert len({e.example_id for e in out}) == len(out), (
        f"award {award['award_id']} produced duplicate example ids: "
        f"{[e.ground for e in out]}")
    return out


def assign_splits(
    examples: list[EntailmentExample], *, dev_frac: float = 0.1, test_frac: float = 0.15
) -> None:
    """Split by SOURCE DOCUMENT, not by example.

    Awards from one bundle share a centre, a decade and a house style, and
    several thousand of them are near-duplicates of each other in phrasing.
    Splitting by example would put a bundle's awards on both sides and inflate
    every number reported. Splitting by document is the honest minimum; the
    stricter by-insurer and by-year splits are available in the metadata for a
    harder generalisation test.
    """
    docs = sorted({e.source_doc for e in examples})
    hashed = sorted(
        docs, key=lambda d: hashlib.sha1(d.encode()).hexdigest()
    )
    n = len(hashed)
    n_test = max(int(n * test_frac), 1)
    n_dev = max(int(n * dev_frac), 1)
    test_docs = set(hashed[:n_test])
    dev_docs = set(hashed[n_test:n_test + n_dev])

    for ex in examples:
        if ex.source_doc in test_docs:
            ex.split = "test"
        elif ex.source_doc in dev_docs:
            ex.split = "dev"
        else:
            ex.split = "train"


def build(
    awards: Iterable[dict],
    *,
    lines: tuple[str, ...] = ("health",),
    negatives_per_award: int = 2,
) -> list[EntailmentExample]:
    examples: list[EntailmentExample] = []
    # One example set per *award*, not per row. The corpus holds awards that
    # were printed twice in the same bundle: 2,622 of the 5,930 life rows are
    # exact duplicates of another row, same id and same text. Iterating rows
    # emitted every hypothesis twice, so a test set of 738 rows held 294
    # distinct examples, the repeats carried double weight in macro-F1, and
    # every interval was computed against an n that did not exist
    # (silent bug 18). Health has no duplicate rows, which is why it never
    # showed. Deduplication is by award id, which is what the duplicates share.
    seen: set[str] = set()
    for award in awards:
        if lines and award["line"] not in lines:
            continue
        award_id = award.get("award_id")
        if award_id in seen:
            continue
        seen.add(award_id)
        examples.extend(
            examples_for_award(award, negatives_per_award=negatives_per_award)
        )
    assign_splits(examples)
    return examples


def summarise(examples: list[EntailmentExample]) -> str:
    lines = [f"{len(examples)} examples from "
             f"{len({e.award_id for e in examples})} awards"]

    def block(title: str, counter: Counter) -> None:
        lines.append(f"\n{title}")
        lines.append("-" * 52)
        for k, n in counter.most_common():
            lines.append(f"  {str(k):<30} {n:6d}  {n / len(examples):5.1%}")

    block("label", Counter(e.label for e in examples))
    block("split", Counter(e.split for e in examples))
    block("truncation method", Counter(e.truncation for e in examples))
    block("ground", Counter(e.ground for e in examples))

    lengths = sorted(len(e.premise) for e in examples)
    lines.append(f"\npremise length: median {lengths[len(lengths) // 2]}, "
                 f"p90 {lengths[int(len(lengths) * 0.9)]}, max {lengths[-1]}")

    # Guard against the split leaking: no award may appear on both sides.
    by_split: dict[str, set[str]] = {}
    for e in examples:
        by_split.setdefault(e.split, set()).add(e.award_id)
    overlap = (by_split.get("train", set()) & by_split.get("test", set()))
    lines.append(f"train/test award overlap: {len(overlap)} (must be 0)")
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parents[3]
    src = root / "data" / "processed" / "awards.jsonl"
    out_dir = root / "data" / "processed" / "a3_entailment"
    out_dir.mkdir(parents=True, exist_ok=True)

    awards = [json.loads(line) for line in src.open(encoding="utf-8")]
    print(f"read {len(awards)} awards")

    examples = build(awards, lines=("health",))
    print(summarise(examples))

    for split in ("train", "dev", "test"):
        rows = [e for e in examples if e.split == split]
        path = out_dir / f"{split}.jsonl"
        with path.open("w", encoding="utf-8") as fh:
            for ex in rows:
                fh.write(json.dumps(asdict(ex), ensure_ascii=False) + "\n")
        print(f"  {split:<6} {len(rows):6d} -> {path}")


if __name__ == "__main__":
    main()
