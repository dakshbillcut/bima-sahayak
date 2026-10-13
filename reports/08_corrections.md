# 08 — Corrections found while verifying the status report

24 September 2026. No API spend (the account was exhausted partway through;
see §2). Scripts: `run_contamination.py`, `run_exchangeability.py`,
`build_life_entailment.py`, `run_dispute_signals.py`, `verify_silent_bugs.py`.

**This round exists because the figures for the status report were checked
against the artefacts on disk rather than transcribed from the reports. Five
silent bugs came out of that check. Two of them had already changed published
numbers.**

The lesson is narrow and worth stating plainly: the act of verifying a claim
against its source is not ceremony. Every bug below was sitting in a report
that read as finished.

---

## 1. Bug 16 — a results file deleted by the run that did not write it

`run_contamination.py` builds `out: dict = {}` fresh on every invocation and
writes the whole file. Run with `--recency` it therefore wrote a file
containing only the recency block, and the guided-completion probe that an
earlier run had written was gone.

Nothing errored. The file that came back was valid JSON with a fresh provenance
stamp — simply missing an $0.85 probe. The guided-completion table in report 04
had no result file behind it at all.

**This is bug 15 in a second script.** Fixing one runner's filename collision
did not fix the pattern.

**Fix.** `merge_json()` in `runprov.py`: top-level keys present in the payload
are replaced, keys absent from it are kept, and the superseded provenance stamp
is appended to `_provenance_history`. The restored file now names its own
culprit — the history block records the offending run's argv as
`--recency 80 --providers google --budget 1.0`.

A second pass went further: repeat runs of the *same* probe now append to
`guided_completion_runs` rather than replace each other, because a repeat run
is a replication and the useful record is all of them.

---

## 2. Bug 17 — a dead run that still reports a confidence interval

Re-running the lost probe produced Gemini at **n = 82 of 120** with a clean
interval. The missing 38 were not a sampling decision: the OpenRouter account
had run out of credit, and every call after the 82nd returned
`HTTP 402 Insufficient credits`. The run continued for half an hour doing this,
at three retries and up to sixty seconds of backoff per call.

Two things made it invisible:

1. The probe recorded `n_failed` but not *why* anything failed.
2. `remaining_credit()` reported **$3.196 remaining** throughout, because that
   field tracks the API key's monthly spend cap, not the account balance. Every
   budget guard in every runner trusts it, so a run can be comfortably "within
   budget" and fail on every call.

A shrunken *n* with an interval around it is close to the most plausible-looking
output a dead run can produce.

**Fix.** Probes record `failure_reasons` per provider. A leg that fails
`MAX_CONSECUTIVE_FAILURES = 8` calls in a row is abandoned rather than grinding
through the rest of the sample.

### Whether the surviving 82 can be read

This decides whether the Gemini figure is reportable, so it was checked
positionally rather than assumed benign:

```
gemini : 111111...111100000000000000000000000000000000
         ^ successes at 0-81      ^ failures at 82-119
         0 failures before the last success
```

A clean tail truncation. The 120 awards were drawn in random order, so stopping
at the 82nd leaves a random subsample — not one selected on length, year or
centre. The estimate is unbiased, merely less powerful than planned.
Anthropic's 5 dropouts are scattered (3 before its last success) and too few to
matter.

### What the re-run changed

| Model | Run 1 (file lost) | Run 2 (on disk) |
|---|---|---|
| claude-haiku-4.5 | −0.0037 [−0.0079, +0.0005] | −0.0030 [−0.0074, +0.0013], n=115 |
| gemini-2.5-flash-lite | +0.0067 [−0.0011, +0.0148] | **+0.0114 [+0.0006, +0.0234]**, n=82 |

Anthropic is null in both. Gemini is positive in both and excludes zero in one,
by a lower bound of +0.0006 — about as close to zero as an interval can sit
while technically clearing it. **Two runs of one configuration giving +0.0067
and +0.0114 is the finding**: the effect sits at the edge of what this probe
resolves at this *n*, and a single run could have reported either answer.

---

## 3. Bugs 18 and 19 — the life entailment set was half the size it claimed

Two independent defects, found together, both producing duplicate examples.

### Bug 18: one example set per award *row*

`build()` iterated award rows. **2,622 of the 5,930 life rows are exact
duplicates** of another row — same id, same text, because the bundle printed
the award twice. Every hypothesis was therefore generated twice.

Health has no duplicate rows (3,525 rows, 3,525 distinct), which is why this
never showed on the line the code was developed against.

### Bug 19: a modular stride that repeats

The negative sampler walked the unpleaded grounds with a stride of 7:

```python
unpleaded[(seed + i * 7) % len(unpleaded)]
```

When exactly seven remain, stride 7 is stride 0 — both "negatives" are the same
ground with the same example id. Restricting the life sampler to eight grounds
made this fire on **every award pleading exactly one**. Health's sampleable set
is larger, so it rarely collided.

### The effect on the dataset

| | Reported in report 07 | **Actual** |
|---|---|---|
| Train | 3,450 | **1,870** |
| Dev | 38 | **29** |
| Test | 738 | **415** |
| Distinct test examples | (not checked) | 415 |

The test set reported as 738 examples held **294 distinct** (premise,
hypothesis, label) triples. Point estimates survive roughly intact, but the
intervals were computed against an *n* that did not exist, and duplicated
examples carried double weight in macro-F1.

**Fix.** `build()` deduplicates by award id; the negative sampler orders
candidates by a seeded digest and takes a prefix, which cannot repeat; and
`examples_for_award` now asserts that no award emits a duplicate example id at
any sampleable-set size.

### The check that would have caught it

The builder verified that no *pair of splits* shared a document or an example
id. It passed, and it could not have failed: the duplication was **inside** each
split, not across them.

```
train repeats itself: 1870 rows, 1349 distinct example ids
test  repeats itself:  415 rows,  294 distinct example ids
```

That within-split check now runs and is part of the builder's output. The
residual 7 train rows identical in premise, hypothesis and label are two
genuinely distinct awards with identical text — real-world duplication, not a
code defect, and confined to train.

---

## 4. Bug 20 — a definitions parser that could not read "2.1"

The Phase 6 table reported a median of 31 undefined terms against a median of
**zero** defined terms: half the wordings appeared to define nothing while using
dozens of capitalised terms of art. One document is possible. Forty-six is not.

`DEFINED_TERM` accepted `1.`, `1)`, `(a)` and bullets, but not `2.1` — which is
how most of these documents number their definitions. Seventeen wordings
extracted zero definitions, and with nothing defined, `is_defined()` returned
False for everything, so **every repeated Title-Case phrase in the body counted
as undefined**.

| | Before | After |
|---|---|---|
| Defined terms, median | 0 | **12** |
| Defined terms, mean | 10.62 | **16.77** |
| Wordings with any defined term | 46 / 93 | **54 / 93** |
| Undefined terms, median | 31 | 30 |
| Undefined terms, mean | 34.56 | 32.76 |

Twelve wordings changed. The worst was scored at 0 defined and 153 undefined;
it defines 54.

**D2, D3 and D4 are unaffected** — their patterns never depended on the
numbering — so every headline Phase 6 finding stands: 81% of wordings contain
discretionary language, "in the opinion of the Company" outnumbers "at the sole
discretion" 72 to 2, and 50.5% restate a standard exclusion without citing its
code.

**A limitation kept rather than hidden:** nine wordings still show a Definitions
section with no extractable definition. Those are scanned documents whose
definition lists did not survive text extraction, and their D1 counts are upper
bounds.

---

## 5. The exchangeability question, settled

Report 04 left the contamination excess at **t = +2.05, p = 0.053** and said
plainly that this was not a result but a sample size. That run has now been
done at 2.4× the sequences and twice the shuffles.

| | First run | Larger run |
|---|---|---|
| Sequences | 25 | **60** |
| Shuffles per sequence | 50 | **100** |
| Canonical order, mean z | +1.796 | +1.580 |
| Insurer-sorted control, mean z | +1.218 | +1.349 |
| Excess over control | +0.578 | **+0.231** |
| t-test on the excess | t = +2.05, p = 0.053 | **t = +1.26, p = 0.21** |

**With more power the excess moved away from significance, not towards it.**
That is the decisive shape: a real effect sharpens as *n* grows; this one
halved. The p = 0.053 was noise.

What did *not* weaken is the uncontrolled signal — 30 of 60 sequences at
p < 0.05 against 3 expected, Fisher combined p = 2.2×10⁻²¹. Reported alone that
is overwhelming evidence of contamination. **The control is the entire
finding**: an ordering that was never published scores nearly as well, so local
topical coherence explains the effect.

This moves from "not established" to a well-powered null.

---

## 6. A claim in the 17 September status report that was wrong

The report's "still ready to run" list said:

> **Fold the 8,612 new awards into B2 and A3.** Merging them nearly doubles the
> adjudication corpus and adds 195 source documents, which is what B2's design
> effect of 21–30 most needs.

**The new corpus is 8,249 life awards and 113 health.** B2 is health-only, so
folding it in adds **1 source document and 34 examples** — not 195 documents.
The claim was made from the total row count without checking its composition.

The genuinely useful consequence is the opposite one: the new corpus more than
doubles the *life* material available, from 3,308 distinct awards to 11,557.
That is the largest untapped resource in the project, and it is a Phase 7
opportunity rather than a B2 one.

### Corpus counts, corrected

"18,444 awards" counts rows. Distinct award ids:

| | Rows | Distinct |
|---|---|---|
| `awards.jsonl` | 9,832 | **7,203** |
| — health | 3,525 | 3,525 |
| — life | 5,930 | **3,308** |
| `awards_recent.jsonl` | 8,612 | 8,612 |
| **Combined** | **18,444** | **15,814** |

Health is clean. All of the duplication is in the life line, and none of it
spans a source document, so no train/test split was ever compromised by it.

---

## 6b. Two results that reversed when re-run larger

Both had already been written up as findings. Neither survived doubling the
sample. They are recorded here together because the pattern matters more than
either result.

| | First run | Larger run | Verdict |
|---|---|---|---|
| Exchangeability excess | t = +2.05, **p = 0.053**, 25 seq | t = +1.26, **p = 0.21**, 60 seq | noise |
| Gemini recency gradient | **+0.0108**, n = 80 a side | **−0.0030**, n = 160 a side | noise, sign reversed |

The recency gradient is the more instructive of the two. At n = 80 the old
cohort scored +0.0158 [+0.0055, +0.0258] and the recent +0.0050 [−0.0061,
+0.0167] — one interval excluding zero, the other not, in exactly the pattern
memorisation of older documents would produce. It was written up as "a small
positive on old awards, for one model". At n = 160 both cohorts settled at
+0.009 to +0.012 and the difference reversed sign.

**A difference between a significant result and a non-significant one is not
itself a result.** Both runs had a positive point estimate for the old cohort;
what changed was only whether the *recent* cohort's interval happened to clear
zero. Reading a contrast off two independently-tested cohorts, rather than
testing the contrast directly, is what made an n = 80 fluctuation look like a
gradient.

What survives is better than what was withdrawn: Gemini has a small positive
identifier effect that is **flat in document age**, which argues against
memorisation, since a document crawled for fifteen years should be recalled
better than one from 2022. And Claude-Haiku's effect is significantly
*negative* in both cohorts — naming the case makes it complete worse.

---

## 6c. Phase 7 reversed entirely

The life ladder was re-run on the rebuilt dataset. **All four of its headline
claims are withdrawn**, and the phase now concludes close to the opposite of
what it first reported. Full detail in report 07; the summary:

| Claim | First version | Corrected |
|---|---|---|
| Best rung | InLegalBERT +CNLI (109M), 0.719 | **ModernBERT-large +CNLI (396M), 0.676** |
| "Every rung adds in the predicted order" | held | **withdrawn** — InLegalBERT −0.004 vs legal-bert |
| Size | "109M beats 396M by 0.050" | **396M ahead by 0.042** |
| "The ladder separates" | sd 0.061 < spread 0.116 | **no macro-F1 interval clears zero** |

The directly comparable arm, InLegalBERT +CNLI, falls from **0.719 to 0.634**
once the duplicate rows are gone — a measure of how much the duplication
inflated the scores.

**What replaces them is narrower and better evidenced.** ContractNLI
pretraining raises macro-F1 on 4 of 4 encoders and accuracy significantly on
3 of 4 after Benjamini-Hochberg (adjusted p = 0.0062), and lowers seed variance
on 3 of 4 — ModernBERT-large from sd 0.021 to 0.006. The Indian-legal rung is a
clean null on life (McNemar p = 0.63 and 0.42), which is the direct contradiction
of what the phase was built to confirm.

### A statistic that was answering the wrong question

Writing the paired tests surfaced this:

> `bert-base +CNLI` and `bert-base` have **identical accuracy** — 0.757 and
> 0.757, McNemar p = 0.92 — and differ by **+0.043 macro-F1**.

ContractNLI did not reduce the number of errors; it moved them off the rare
classes. McNemar is a test on per-item correctness, so it answers a question
about accuracy and cannot see that gain. On a test set that is 65%
NOT_MENTIONED, macro-F1 is the quantity of interest and McNemar is not
sensitive to it. `scripts/analyse_a3_life.py` now reports both: paired McNemar
for accuracy, and a 10,000-resample paired bootstrap for macro-F1.

On the macro-F1 test that actually matches the reported metric, **none of the
eight comparisons clears zero.** At n = 415 with three seeds this ladder cannot
resolve differences of the size it exhibits, and saying so is the result.

---

## 7. What changed in the paper's claims

**Withdrawn:**

1. "Folding the recent corpus into B2 adds 195 source documents." It adds one.
2. The Phase 7 dataset sizes (3,450 / 38 / 738) and every interval computed
   against them.
3. "Median defined terms is 0" — an artefact of a parser that could not read
   multi-level numbering.

**Strengthened:**

4. The exchangeability result is a **well-powered null** (t = +1.26, p = 0.21 at
   n = 60), not an underpowered non-result at p = 0.053.
5. Every Phase 6 headline survives the D1 correction untouched, which is worth
   more than the corrected numbers: D2 and D4 were re-derived and did not move.

**New:**

6. The guided-completion probe was run twice under one configuration and gave
   +0.0067 and +0.0114 for Gemini. The spread across identical runs is the
   honest measure of what the probe resolves at n ≈ 100.
7. 44% of the life award rows are exact duplicates; health has none.
8. `remaining_credit()` cannot detect an exhausted account, so a budget guard
   is not a liveness check.

**Unchanged and now better evidenced:** Claude-Haiku shows no guided-completion
gap in either run.

---

## 8. State

| | Before this round | After |
|---|---|---|
| Tests passing | 473 | **531** |
| Silent bugs revert-verified | 15 / 15 | **20 / 20** |
| Modules with no test file | `dispute_signals`, `contamination` | none |
| ruff | clean | clean |

New test files: `test_entailment_dedup.py` (9), `test_dispute_signals.py` (27),
`test_contamination_probe.py` (22).

`dispute_signals.py` and `contamination.py` had no tests at all, while all of
Phase 6 and all of Phase 4 rested on them. Bug 20 was found by writing the
first test for one of them.
