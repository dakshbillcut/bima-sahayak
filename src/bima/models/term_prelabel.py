"""B6 step 3: LLM pre-labels for dicey policy wording (docs/TERM_LABELS.md).

Two model families label every distinct clause text independently with the
same prompt. Where both agree (and their spans are verbatim), the labels are
silver training labels; disagreements go to the human queue. The prompt is
the guideline condensed; the parser keeps a span only if it occurs verbatim
in the clause (case- and whitespace-insensitive), so a span cannot be
invented.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

FLAGS = ["ambiguous", "discretionary", "undefined_term", "conflicting", "hidden_limitation"]

SYSTEM = ("You label clauses of Indian health insurance policy wordings for consumer "
          "protection research. Judge the words as written. Answer with JSON only.")

GUIDE = """Flags (give every flag that applies; none means the clause is clear):
- ambiguous: two reasonable readings that lead to different outcomes for the policyholder (state the words that allow both).
- discretionary: the insurer's opinion, discretion or satisfaction decides cover, amount or process, with no stated criterion. Process clauses count only when the discretion can defeat or reduce a claim.
- undefined_term: a term that decides cover is not defined, or is defined circularly or by an open standard ("reasonable", "necessary", "customary") with no stated measure.
- conflicting: the clause contradicts another clause of the same document and the wording does not say which prevails. If the text says it prevails ("notwithstanding", "shall supersede"), it is NOT conflicting. Only flag this if the clause itself shows the contradiction.
- hidden_limitation: a cap, sub-limit, exclusion or condition that reduces what is paid, stated outside the exclusions or limits section, e.g. inside a definition, a claims-procedure clause or a note. A cap stated plainly in the benefit's own clause is clear.
Also set not_a_clause true for a table fragment, a list of procedure names, a header, or text cut so badly it cannot be judged.
Rules: judge the words, not the topic (an exclusion can be clear). Standard IRDAI wording is judged like any other. Prefer undefined_term when one word has no fixed meaning; ambiguous when the sentence structure allows two readings."""

PROMPT = """{guide}

Clause:
<<<
{clause}
>>>

Return JSON exactly like:
{{"flags": ["<flag>", ...], "spans": {{"<flag>": "<words copied exactly from the clause>"}}, "not_a_clause": false}}"""


def build_prompt(clause: str) -> str:
    return PROMPT.format(guide=GUIDE, clause=clause)


@dataclass
class Labels:
    ok: bool
    flags: list[str] = field(default_factory=list)
    spans: dict[str, str] = field(default_factory=dict)
    not_a_clause: bool = False
    span_misses: list[str] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def parse_labels(text: str, clause: str) -> Labels:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return Labels(ok=False)
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        return Labels(ok=False)
    raw_flags = obj.get("flags") or []
    if not isinstance(raw_flags, list):
        return Labels(ok=False)
    flags = [f for f in FLAGS if f in raw_flags]
    unknown = [f for f in raw_flags if f not in FLAGS]
    spans, misses = {}, []
    hay = _norm(clause)
    for f, s in (obj.get("spans") or {}).items():
        if f in flags and isinstance(s, str) and s.strip():
            if _norm(s) in hay:
                spans[f] = s
            else:
                misses.append(f)
    return Labels(ok=True, flags=flags, spans=spans,
                  not_a_clause=bool(obj.get("not_a_clause")), span_misses=misses,
                  unknown=unknown)
