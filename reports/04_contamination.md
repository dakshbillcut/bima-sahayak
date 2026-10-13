# 04 — Contamination

Phase 4. 24 September 2026, **revised 25 September** after larger re-runs of
every probe.
Code: `src/bima/eval/contamination.py`. Runners: `scripts/run_contamination.py`,
`scripts/run_exchangeability.py`. Results: `results/contamination.json`,
`results/exchangeability.json`.

**Summary. The date split cannot be run at all, and that is a finding rather
than a failure. Guided completion is null on Claude-Haiku and shows a small
positive gap on Gemini — about one ROUGE-L point on a 0.20 baseline, consistent
across three runs. Neither model recalls older awards better than recent ones,
which argues against memorisation as the explanation and for the identifier
simply being informative. The exchangeability test looked overwhelmingly
positive until a control was added, at which point it did not. No probe finds an
effect within an order of magnitude of what would be needed to explain any
comparative result in this paper.**

> **Two findings in this phase were reversed by re-running them larger**, and
> both had already been written up as results. The exchangeability excess went
> from p = 0.053 to p = 0.21 at 2.4× the sequences; the Gemini recency gradient
> went from +0.0108 to −0.0030 at 2× the awards. Both are recorded in place
> rather than quietly replaced, because the pattern is the lesson: at these
> effect sizes, n = 80 is not a sample.

---

## 1. The date split — impossible, and that is the result

**Every award in the corpus predates every evaluated model's training cutoff.**
There is no post-cutoff cohort to compare against at any candidate date.

| | |
|---|---|
| A3 test split award years | 2007 (92), 2010 (123), 2011 (62), undated (76) |
| A3 test year range | **2007 – 2011** |
| Original corpus year range | 2003 – **2017** |
| Original corpus dated 2018 or later | **0** of 9,832 |
| Candidate cutoffs swept | 2019, 2020, 2021, 2022, 2023, 2024 |
| Cutoffs producing a usable split | **0 of 6** |

At every candidate, 277 dated test examples fall before and 0 after.

This was not resolvable by finding more data, and I checked: §4 below records
the parse of a further 8,612 awards reaching 2023. Even then the corpus ends
two years before the earliest plausible cutoff of either evaluated model. **The
Insurance Ombudsman simply has not published awards recent enough for a cutoff
split against a 2024-or-later model.**

The honest consequence: contamination cannot be ruled out by date for any
result in this paper, and the other two probes carry the whole weight.

---

## 2. Guided completion — null on Anthropic, small positive on Google

Each award is presented twice: once with its case identifier (case number,
centre, insurer, year) and once without. A model that has memorised the document
is helped by the identifier; one that is merely fluent in ombudsman prose is
not. **The statistic is the gap, never the absolute overlap.**

1,200-character prefix, ROUGE-L F-measure against the true continuation.

The probe has now been run three times. The first run's results file was
destroyed by the recency probe, which rewrote the whole file instead of merging
into it (**silent bug 16**). The second was truncated at 82 of 120 awards when
the account ran out of credit (**silent bug 17**). The third is complete.

| Model | Run | n | Guided | Control | **Gap** | 95% CI | Excludes zero |
|---|---|---|---|---|---|---|---|
| claude-haiku-4.5 | 1 (file lost) | ? | 0.2242 | 0.2279 | **−0.0037** | [−0.0079, +0.0005] | No |
| claude-haiku-4.5 | 2 | 115 | 0.2235 | 0.2265 | **−0.0030** | [−0.0074, +0.0013] | No |
| gemini-2.5-flash-lite | 1 (file lost) | ? | 0.2058 | 0.1991 | **+0.0067** | [−0.0011, +0.0148] | No |
| gemini-2.5-flash-lite | 2 | 82 | 0.2054 | 0.1940 | **+0.0114** | [+0.0006, +0.0234] | Yes |
| **gemini-2.5-flash-lite** | **3** | **200** | **0.2042** | **0.1969** | **+0.0073** | **[+0.0002, +0.0143]** | **Yes** |

Run 3 is the one to read: the full 200 awards, zero dropouts, tightest interval.
Runs 1 and 2 are kept because repeat runs of one configuration are the honest
measure of what this probe resolves, and because dropping a run you did not like
is how a marginal result becomes a finding.

**Claude-Haiku is null in both its runs**, gap faintly negative — the identifier
made the continuation marginally *worse*.

**Gemini is positive in all three**, best estimate **+0.0073** on a control
baseline of 0.197: about 3.7% relative.

Why the absolute figures are irrelevant: both models score 0.17–0.23 ROUGE-L on
the *control* prompt, with no identifier at all. Indian ombudsman awards are
formulaic — "the complainant submitted", "the respondent contended", "in the
result the complaint is dismissed" — and a competent model reproduces that
register without ever having seen the document. A probe reading the absolute
number would have reported 0.20 as strong memorisation. **The statistic is the
gap, and the gap is about one ROUGE-L point.**

ROUGE-L is the F-measure, not recall, deliberately: recall is maximised by
generating for as long as possible, and a memorisation probe that rewards
verbosity measures verbosity. Checked, and now pinned by a test — padding a
correct answer with 50 filler words takes the score from 1.00 to 0.16.

### Why run 2's Gemini n is 82 and not 120

The account ran out of credit partway through the Gemini leg. Every subsequent
call returned HTTP 402 and every subsequent award was dropped. Whether the gap
can be read at all depends on how those 38 were lost, so the dropout was checked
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

## 3. The recency contrast — no age gradient on either model

If a model has memorised these awards, documents on the web for a decade should
be recalled better than ones published two years ago. That is the signature
worth testing, and it became testable once the 2018–2023 awards were parsed.

| Model | Cohort | n | Gap | 95% CI | Excludes zero |
|---|---|---|---|---|---|
| gemini-2.5-flash-lite | old (≤2012) | 160 | +0.0087 | [+0.0013, +0.0163] | Yes |
| gemini-2.5-flash-lite | recent (2019–23) | 160 | +0.0117 | [+0.0039, +0.0197] | Yes |
| | | | **difference −0.0030** | | |
| claude-haiku-4.5 | old (≤2012) | 80 | −0.0086 | [−0.0130, −0.0041] | Yes |
| claude-haiku-4.5 | recent (2019–23) | 80 | −0.0089 | [−0.0162, −0.0022] | Yes |
| | | | **difference +0.0003** | | |

**Neither model recalls older awards better.** Gemini's cohorts differ by
−0.0030 — the *recent* cohort is nominally higher — and Claude-Haiku's by
+0.0003.

> **This corrects an earlier version of this report.** The Gemini contrast was
> first run at n = 80 and gave old +0.0158 [+0.0055, +0.0258] against recent
> +0.0050 [−0.0061, +0.0167] — a difference of +0.0108, which reads exactly like
> memorisation of older documents and was reported as "a small positive on old
> awards, for one model". Doubling to n = 160 reversed the sign of that
> difference and settled both cohorts at +0.009 to +0.012. **The gradient was
> noise.**

That is the second marginal finding in this phase to evaporate on a larger run;
the exchangeability excess went from p = 0.053 to p = 0.21 the same way. At these
effect sizes n = 80 is not a sample, and the discipline that pays is re-running
rather than reporting.

### What the two models actually show

**Gemini: a small positive gap that does not depend on document age.** Around
+0.009 whether the award is from 2008 or 2022, and +0.0073 on the separate
guided probe at n = 200.

The absence of an age gradient argues *against* memorisation as the explanation.
A document crawled repeatedly over fifteen years should be recalled better than
one published in 2022, and it is not. The likelier reading is that the identifier
is **informative**: a case number of the form `GI/197/UII/09` names the era, the
centre and the insurer, which lets the model pick a better register for a
continuation it is otherwise inventing. That is help, not recall.

**Claude-Haiku: a small negative gap, equally flat.** Both cohorts sit
significantly below zero. Naming the case makes it complete *worse*, consistently
— plausibly because the identifier pulls it toward a generic template instead of
continuing the specific prose in front of it.

**Either way the magnitude settles it.** One ROUGE-L point on a 0.18–0.20
baseline is an order of magnitude too small to explain any comparative result in
this paper, and the two models move in opposite directions, so it cannot bias the
comparison between them in a consistent direction either.

## 4. A corpus expansion that made §3 possible

While checking §1 I found that **238 month-wise award PDFs — 5 GB, spanning
2018 to 2023 — had parsed to exactly one award.** The splitter only knew the
bound-book layout, in which the party block *follows* the case number. Every
release from 2018 onward uses the Insurance Ombudsman Rules 2017 layout, which
opens with a `PROCEEDINGS BEFORE` banner and puts the party block *first*. The
splitter required a "Vs" line within 700 characters *after* a case number, and
in this layout that line has already gone past.

Three further mismatches in the same layout:

| What the splitter expected | What the documents contain |
|---|---|
| `V/S` alone on a line | inline: "In the Matter of Mr. DEVARAJ S V/S CANARA HSBC…" — only 34 of 172 awards in one file had the standalone form |
| a single complaint-number shape | `BHP-L-008-1920-0087`, `BNG--L--020--1920--0053`, `Ref No: CHN-…` |
| "Award dated 22-10-2008" | "Dated at Bengaluru on 01st **day of** July 2019" |

After the fix, one file went from **48 awards to 172** — its full banner count.

**Result of the full re-parse: 8,612 awards, of which 3,527 are dated 2018 or
later.** Written to `data/processed/awards_recent.jsonl`, deliberately separate
from `awards.jsonl` so that Phase 2's B2 statistics remain attributable to the
corpus they were computed on.

| Year | Awards |
|---|---|
| 2023 | 43 |
| 2022 | 497 |
| 2021 | 780 |
| 2020 | 494 |
| 2019 | 1,661 |
| 2018 | 51 |
| undated | 5,083 |

7 of 238 bundles failed to open at all (corrupt page trees, invalid page
counts) and are recorded as failures rather than silently dropped.

This is **silent bug 14**: no error, a plausible corpus of 9,832 awards, and the
most recent 5 GB absent. Now pinned by 10 tests and revert-verified.

---

## 5. Exchangeability — positive until controlled, then not

Oren et al. (ICLR 2024): a model trained on a dataset in a particular order
assigns that ordering a higher log-likelihood than a random permutation.

Run on **Qwen2.5-0.5B** (494M parameters), 25 sequences of 12 consecutive
awards as they appear inside a published book, 50 shuffles each.

### The uncontrolled result looked decisive

| | |
|---|---|
| Sequences with p < 0.05 | **12 / 25** |
| Expected under the null | 1.2 |
| Mean z, canonical vs shuffled | **+1.796** |
| Fisher combined p | **3.0 × 10⁻⁹** |

Reported as it stands, that is a strong contamination finding.

### It is an artefact of topical coherence

Consecutive awards in a book share a centre, an insurer and an era. A shuffle
destroys that local coherence, and **any** language model prefers coherent text
— contaminated or not. The test's null hypothesis assumes the examples are
exchangeable absent contamination, and here they are not.

The control: the **same awards sorted by insurer** — an ordering with the same
local coherence that was never published.

It was run twice. The first run left the excess at p = 0.053, which is not a
result — it is a sample size. The second run is 2.4x the sequences and twice the
shuffles, and it settles the question.

| | First run | **Larger run** |
|---|---|---|
| Sequences | 25 | **60** |
| Shuffles per sequence | 50 | **100** |
| Canonical (published) order, mean z | +1.796 | **+1.580** |
| Insurer-sorted control (never published), mean z | +1.218 | **+1.349** |
| Excess of canonical over control | +0.578 | **+0.231** |
| Control orderings identical to canonical | 3 | 4 |
| Excess excluding those | +0.657 | +0.248 |
| **t-test on the excess** | t = +2.05, p = 0.053 | **t = +1.26, p = 0.2125** |

**With more power the excess moved away from significance, not towards it.**
That is the decisive shape. An effect that is real gets clearer as n grows; this
one halved, from +0.578 to +0.231, and its p-value went from
0.053 to 0.21. The p = 0.053 was noise.

Note what did *not* weaken: the canonical ordering is still strongly favoured
over shuffles (30/60 sequences at p < 0.05
against 3.0 expected, Fisher combined
p = 2.23e-21). Reported alone, that is an overwhelming contamination
signal. **The control is the whole finding**: an ordering that was never
published scores nearly as well, so local topical coherence explains the effect.

This is now a well-powered null rather than an underpowered non-result.

### The limitation that matters most

This ran on an **open-weights model**, because the OpenRouter endpoints do not
return token log-probabilities. It says something about whether this corpus is
the kind of public document that enters a pretraining crawl. **It says nothing
directly about Claude or Gemini**, which are the models actually evaluated.
That is not a caveat to bury at the end; it is the main thing to say about the
result.

---

## 6. A methodological finding worth reporting on its own

**The exchangeability test produces false positives on any corpus with topical
autocorrelation, and needs a coherence control.** Without one it reported
p = 3 × 10⁻⁹ here. Ombudsman award books, court reporters, patent filings,
mailing-list archives and news corpora all group related documents together;
every one of them would trip it the same way.

The control is cheap — one extra ordering per sequence, built by sorting on an
attribute that produces coherence without being the published order — and it
changed the conclusion completely. I have not seen this control discussed
alongside the method, and on this evidence it should be mandatory.

---

## 7. What changed in the paper's claims

**Established, with figures:**

1. The date split is impossible: 0 of 6 candidate cutoffs produce a usable
   split, and the corpus ends in 2023 against later model cutoffs.
2. Guided completion is **null on Claude-Haiku** — −0.0030 [−0.0074, +0.0013]
   at n = 115, negative in both runs.
3. Guided completion shows a **small positive gap on Gemini** — +0.0073
   [+0.0002, +0.0143] at n = 200, positive in all three runs, ~3.7% relative to
   a control baseline of 0.197.
4. **Neither model recalls older awards better.** Gemini old − recent = −0.0030
   at n = 160 a side; Claude-Haiku +0.0003 at n = 80 a side.
5. Claude-Haiku's identifier effect is significantly **negative** in both
   cohorts: naming the case makes its completion worse.
6. The corpus grew by 8,612 awards, 3,527 of them dated 2018 or later.

**Withdrawn:**

7. ~~"A recency gradient exists for Gemini: +0.0158 on pre-2012 awards against
   +0.0050 on 2019–2023."~~ An n = 80 artefact. At n = 160 the difference
   reverses to −0.0030 and both cohorts sit at +0.009 to +0.012.
8. ~~"Guided completion is null on both evaluated models."~~ True for
   Claude-Haiku; Gemini is a small positive.
9. The uncontrolled exchangeability result, withdrawn before it was ever
   claimed. It would have been the strongest contamination finding here and it
   does not survive its own control.

**Not established:**

10. **Contamination of either evaluated model.** Gemini's gap is real and small
    but shows no dependence on how long a document has been public, which is
    what memorisation predicts. The parsimonious reading is an informative
    identifier, not recall.

**Resolved since first writing:** the exchangeability excess was left at
p = 0.053 and flagged as needing a larger run. That run has been done — 60
sequences, 100 shuffles — and the excess fell to t = +1.26, p = 0.21. It is a
well-powered null, not an underpowered non-result.

**Still open:** a larger open-weights model would test whether the
exchangeability null holds at scale. The guided probe on Anthropic has not been
run at n = 200 as Gemini has; its null rests on n = 115.

**Spend:** $2.04 across the four re-runs of this phase — guided Gemini n = 200
($0.10), Anthropic recency n = 80 a side ($0.87), Gemini recency n = 160 a side
($0.21), plus the truncated run. The Anthropic prompt-paraphrase study remains
unaffordable at ~$12.93 against the key's remaining headroom, and is reported as
not run rather than run underpowered.
