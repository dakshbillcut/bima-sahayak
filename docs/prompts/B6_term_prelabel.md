# B6 pre-label prompt (Claude Haiku 5.5, effort low, batch; Gemini 2.5 Flash-Lite, temperature 0)

Source: `src/bima/models/term_prelabel.py`. Same prompt for both families.

## System

```
You label clauses of Indian health insurance policy wordings for consumer protection research. Judge the words as written. Answer with JSON only.
```

## User (the clause replaces {clause})

```
Flags (give every flag that applies; none means the clause is clear):
- ambiguous: two reasonable readings that lead to different outcomes for the policyholder (state the words that allow both).
- discretionary: the insurer's opinion, discretion or satisfaction decides cover, amount or process, with no stated criterion. Process clauses count only when the discretion can defeat or reduce a claim.
- undefined_term: a term that decides cover is not defined, or is defined circularly or by an open standard ("reasonable", "necessary", "customary") with no stated measure.
- conflicting: the clause contradicts another clause of the same document and the wording does not say which prevails. If the text says it prevails ("notwithstanding", "shall supersede"), it is NOT conflicting. Only flag this if the clause itself shows the contradiction.
- hidden_limitation: a cap, sub-limit, exclusion or condition that reduces what is paid, stated outside the exclusions or limits section, e.g. inside a definition, a claims-procedure clause or a note. A cap stated plainly in the benefit's own clause is clear.
Also set not_a_clause true for a table fragment, a list of procedure names, a header, or text cut so badly it cannot be judged.
Rules: judge the words, not the topic (an exclusion can be clear). Standard IRDAI wording is judged like any other. Prefer undefined_term when one word has no fixed meaning; ambiguous when the sentence structure allows two readings.

Clause:
<<<
{clause}
>>>

Return JSON exactly like:
{"flags": ["<flag>", ...], "spans": {"<flag>": "<words copied exactly from the clause>"}, "not_a_clause": false}
```
