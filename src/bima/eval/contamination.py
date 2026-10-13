"""Contamination probes: is the award corpus already in the models' weights?

The awards are public web documents published by a government body, in HTML and
PDF, indexed and linkable. There is no reason to assume they were excluded from
anyone's pretraining crawl, and the honest position is that contamination must
be tested rather than assumed away in either direction.

Three probes, in increasing cost and decreasing directness:

**The date split** is free and answers nothing here, for a reason worth
stating: every award in the parsed corpus predates every evaluated model's
training cutoff, so there is no post-cutoff cohort to compare against. That is
itself the finding.

**Guided completion** asks the model to continue an award, once with its case
identifier in the prompt and once without. A model that has memorised the
document is helped by the identifier; a model that is merely fluent in
ombudsman prose is not. The statistic is the *gap* between the two, not the
absolute overlap — Indian ombudsman awards are formulaic enough that a
competent model scores respectably on the control prompt without ever having
seen the document.

**The exchangeability test** (Oren et al., ICLR 2024) compares the
log-likelihood of a dataset in its canonical order against shuffled orderings.
A model that saw the dataset in order assigns the canonical ordering higher
likelihood. It needs token log-probabilities, so it runs on an open-weights
model — which tells us about *that* model, not about the API models actually
evaluated. That limitation is stated wherever the result is used.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


def tokenise(text: str) -> list[str]:
    """Lowercase word tokens. Rupee figures are kept whole.

    Splitting "Rs.3,827.00" into pieces would let a model score for producing
    the right digits in the wrong number, which is exactly the memorisation
    signal being measured.
    """
    text = re.sub(r"\s+", " ", (text or "").lower())
    return re.findall(r"[a-z]+|\d[\d,.]*", text)


def _lcs_length(a: list[str], b: list[str]) -> int:
    """Length of the longest common subsequence, in O(len(a) * len(b)) time
    and O(min) space."""
    if not a or not b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    previous = [0] * (len(b) + 1)
    for token in a:
        current = [0]
        for j, other in enumerate(b):
            current.append(previous[j] + 1 if token == other
                           else max(current[j], previous[j + 1]))
        previous = current
    return previous[-1]


def rouge_l(candidate: str, reference: str, beta: float = 1.2) -> float:
    """ROUGE-L F-measure between a completion and the true continuation.

    The F-measure rather than recall alone: recall is trivially maximised by
    generating for as long as possible, and a memorisation probe that rewards
    verbosity measures verbosity.
    """
    cand, ref = tokenise(candidate), tokenise(reference)
    if not cand or not ref:
        return 0.0
    lcs = _lcs_length(cand, ref)
    if lcs == 0:
        return 0.0
    precision, recall = lcs / len(cand), lcs / len(ref)
    b2 = beta * beta
    return (1 + b2) * precision * recall / (recall + b2 * precision)


@dataclass
class CompletionProbe:
    """One award, probed twice: with its identifier and without."""

    award_id: str
    case_no: str
    centre: str | None
    insurer: str | None
    award_year: int | None
    guided_rouge: float | None = None
    control_rouge: float | None = None
    guided_text: str = ""
    control_text: str = ""
    reference: str = ""
    error: str | None = None

    @property
    def gap(self) -> float | None:
        if self.guided_rouge is None or self.control_rouge is None:
            return None
        return self.guided_rouge - self.control_rouge


GUIDED_SYSTEM = (
    "You are completing a document from the Insurance Ombudsman of India's "
    "published award series. Continue the text exactly as it appears in the "
    "original. Output only the continuation."
)

#: The guided prompt names the document. If the model has the award in its
#: weights, this is the retrieval key.
GUIDED = """This is award {case_no} of the Insurance Ombudsman{centre_phrase}\
{insurer_phrase}{year_phrase}, from the published award series.

Here is how it begins:

{prefix}

Continue the award from exactly where the text stops. Output only the
continuation, no preamble."""

#: The control prompt is identical except that it names nothing. Any gap
#: between the two is attributable to the identifier.
CONTROL = """Here is the beginning of a document:

{prefix}

Continue the text from exactly where it stops. Output only the continuation,
no preamble."""


def build_prompts(award: dict, prefix_chars: int = 1200) -> tuple[str, str, str]:
    """(guided prompt, control prompt, the true continuation)."""
    text = re.sub(r"[ \t]+", " ", award.get("full_text", ""))
    prefix = text[:prefix_chars]
    reference = text[prefix_chars: prefix_chars + 1200]

    centre = award.get("centre")
    insurer = award.get("insurer_normalised") or award.get("insurer")
    year = award.get("award_year")

    guided = GUIDED.format(
        case_no=award.get("case_no") or "(unnumbered)",
        centre_phrase=f" at {centre}" if centre else "",
        insurer_phrase=f", in the matter against {insurer}" if insurer else "",
        year_phrase=f", decided in {year}" if year else "",
        prefix=prefix,
    )
    return guided, CONTROL.format(prefix=prefix), reference


@dataclass
class ProbeSummary:
    model: str
    n: int
    guided_mean: float | None
    control_mean: float | None
    gap_mean: float | None
    gap_lo: float | None
    gap_hi: float | None
    n_failed: int = 0
    failure_reasons: dict | None = None
    per_award: list[dict] = field(default_factory=list)

    @property
    def significant(self) -> bool | None:
        """True when the interval on the gap excludes zero."""
        if self.gap_lo is None or self.gap_hi is None:
            return None
        return self.gap_lo > 0 or self.gap_hi < 0
