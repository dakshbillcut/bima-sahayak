# Bima Sahayak — status report

Everything done, everything outstanding, every blocker. 17 September 2026.

Every number below was re-derived from the artefacts on disk while writing
this, not quoted from an earlier run. Where a figure could not be verified it
is marked as such.

**This revision closes six of the seven open work items** — the cross-provider
A1, B4 (built from nothing), A3's LLM arm, B1's dense and hybrid arms, outcome
coverage, and regression coverage for all eleven silent bugs. Four of the six
experiments now produce a result that contradicts the obvious reading of their
own leaderboard, which is the only kind worth reporting.

Companion documents: [REPORT.md](REPORT.md) narrative, [MODELS.md](MODELS.md)
experiment detail, [API_KEYS.md](API_KEYS.md) credentials and cost, and
[data_catalogue.html](data_catalogue.html) — a searchable register of all 67
datasets, rebuilt from disk by `scripts/build_data_catalogue.py`.

---

## 1. Where the project stands

| | |
|---|---|
| Tests | **382 passing**, 0 failures, ruff clean |
| Corpus | **11 GB**, **6,409 PDFs** |
| Experiments with results | A1, A2, **A3 (+LLM arm)**, **B1 (all four arms)**, B2, **B4** |
| Experiments not yet run | B3 — blocked on real bills, and only that |
| Silent bugs | 11 found, 11 fixed, **11 revert-verified** |
| Spend | **$4.76** of $10 OpenRouter credit |
| Git | 145 paths changed, **nothing committed yet**; `.env` gitignored, no key material anywhere else in the tree |

---

## 2. Data acquired

### Adjudication corpus

| Source | Volume |
|---|---|
| Ombudsman awards parsed | **9,832** |
| — health | 3,525 |
| — life | 5,930 |
| — misc / fire | 377 |
| e-Jagriti consumer judgments | **1,242**, all 54 commissions |
| NCDRC apex forum | reachable via undocumented `commissionId=11000000` |

| Coverage | |
|---|---|
| Outcome determined | **67.8% overall**, up from 64.9% this session |
| Centre attributed | **91%** |
| At least one denial ground | **46%** |
| A1 ground truth (billed + awarded both stated) | **225** |

**Outcome coverage, +290 awards this session.** 3,455 awards parsed to
`unknown`; the tails cluster into a few dozen phrasings the ruleset did not
carry. The largest single gap was "directed to pay Rs. 3,827 **to the
complainant**" — no party between "directed" and "to pay", which the rule
required, so 155 awards that plainly say the insurer must pay read as
undetermined.

Twelve candidate patterns were measured against the 6,377 *already-labelled*
awards before any went in, because the useful question is not how many new
labels a pattern produces but how many existing ones it silently overturns.
**Three were rejected on that test**: "the case was dismissed" appears inside
six *allowed* awards, and "devoid of merit" inside seven partially allowed.

Adding the surviving eight then exposed a second-order bug in the merge: nine
awards reading "complaint **partially succeeds** and directed to pay Rs.7,250"
were relabelled as *fully* allowed, because the classifier ranks matches by
position and the new generic phrase sits later in the same sentence. Partial is
a refinement of allowed, so it now dominates within the operative passage —
bounded to the passage, and to the unambiguous phrasings only, since letting
"ex gratia" dominate relabelled 28 awards that were allowed in full with a
goodwill sum on top.

| | before | after |
|---|---|---|
| allowed | 2,221 | 2,430 |
| partially allowed | 771 | 766 |
| dismissed | 3,223 | 3,311 |
| unknown | 3,455 | **3,165** |
| **coverage** | 64.9% | **67.8%** |

**Zero awards lost a label.** Eleven changed label, each read individually:
nine were corrections of labels that had been wrong, one is ambiguous, one is
probably a small regression. `scripts/reclassify_outcomes.py` re-applies the
rules to the stored text without re-parsing the PDFs, and is dry-run by
default.

### Policy corpus

| Source | Volume |
|---|---|
| Wayback manifest rows | **44,474** |
| Life policy documents downloaded | **2,515** (2,429 verified real contracts) |
| General-line wordings | **400** |
| Health CIS | **243** |
| Health policy documents (this session) | **211** |
| Specimen policy schedules (this session) | **351** |

**Browser crawl — all four standalone health insurers now in**, up from one:

| Insurer | PDFs | CIS | Wordings | Brochures |
|---|---|---|---|---|
| Star Health | 329 | 56 | 9 | 83 |
| Care Health | 160 | 33 | 23 | 59 |
| Oriental | 66 | 3 | 24 | 23 |
| Niva Bupa | 28 | — | 8 | 8 |
| ICICI Lombard | 27 | — | 1 | 1 |
| Manipal Cigna | 25 | — | — | — |
| **total** | **635** | **92** | **65** | **174** |

### Derived and reference

| Table | Rows |
|---|---|
| A3 entailment train / dev / test | 2,812 / 254 / 353 |
| CGHS rate list 2020 | 1,791 procedures |
| PMJAY HBP 2.0 | 1,594 codes |
| IRDAI standard exclusions | 18 / 18 |
| IRDAI non-payable items | 145 / 145 |
| ContractNLI | 10,319 (exact match to paper) |
| CUAD / LEDGAR | 510 contracts / 60,000 provisions |

---

## 3. Results

### A1 — deduction computation

Deterministic engine: **100% exact, 0.15 ms/claim, free**. Correct by
construction, and the control the rest of the table is read against.

Cross-provider ladder, 12 claims x 4 methods x 3 repeats, 144 calls, $0.058:

| method | exact | MAE | median | catastrophic | unparsed | $/claim |
|---|---|---|---|---|---|---|
| **deterministic** | **100%** | **0** | 0 | **0%** | 0% | free |
| pal @ anthropic | 92% | 5,850 | 0 | 8% | 0% | 0.00635 |
| llm_cot @ google | 81% | 6,050 | 0 | 6% | 0% | 0.00055 |
| llm_cot @ anthropic | 75% | 10,470 | 0 | 8% | 0% | 0.00454 |
| pal @ google | 39% | 29,089 | 486 | 31% | 11% | 0.00076 |
| llm_direct @ google | 8% | 33,836 | 26,289 | 86% | 0% | 0.00013 |
| llm_structured @ google | 6% | 38,807 | 30,674 | 78% | 0% | 0.00017 |
| llm_structured @ anthropic | 0% | 31,971 | 33,662 | 67% | 0% | 0.00533 |
| llm_direct @ anthropic | 0% | 41,769 | 6,838 | 33% | 0% | 0.00100 |

Three findings.

**Program-aided generation wins, and chain-of-thought at Google's price is the
efficient frontier.** PAL at Anthropic is the most accurate LLM arm; llm_cot at
Google is within 11 points at a twelfth of the cost.

**Constrained structured output actively hurts.** Forcing JSON scored 0% and 6%
exact against 75% and 81% for the same models reasoning in prose — worse than
asking for the bare number at Anthropic. Making a model fill a schema stops it
computing.

**Temperature 0 is not determinism.** Across three repeats of the same claim,
five of eight LLM arms returned different answers; llm_cot at Anthropic spread
₹114,222 across three tries, pal at Google ₹538,504. That table is the most
persuasive thing in the experiment and it is not an accuracy number.

The OpenAI arm (gpt-5-nano) is excluded from the table and reported separately:
it returned empty content on 89–100% of calls with `finish_reason: "length"`,
having spent the whole output budget on hidden reasoning tokens. That is a
measurement of my token ceiling, not of the model, and it is the eleventh
silent bug in §8 — the first version of `summarise` reported those arms at
**MAE ₹0**, the best value in the column, beside a 100% catastrophic rate.

### A2 — CIS extraction, 77 documents

| Arm | Rule fill | Schema valid | Cost |
|---|---|---|---|
| regex / layout | 18.0% | — | free |
| **LLM** | **53.6%** | **100%** | **$0.046** |

**+35.6 points at $0.0006 a document.** Fill by field: PED waiting 75%, day
care 73%, pre/post hospitalisation 68%, room-rent basis 60%, co-pay percent
22%, ICU amount 12%.

### A3 — clause-denial entailment

| Model | Params | macro-F1 | ms/ex |
|---|---|---|---|
| ModernBERT-large | 396M | 0.839 ±0.011 | 17.8 |
| **InLegalBERT + ContractNLI** | **109M** | **0.828 ±0.014** | **4.5** |
| InLegalBERT | 109M | 0.794 ±0.013 | 4.4 |
| bert-base-uncased | 109M | 0.774 ±0.022 | 4.5 |
| legal-bert-base | 109M | 0.774 ±0.012 | 4.4 |

Three seeds each; largest within-model sd 0.022, spread between model means
0.066 — so seed variance is a third of the effect being measured, which is
why the ladder is reported with error bars and not as a ranking.

**The headline is the significance test, not the ordering.** McNemar at seed 0:
ModernBERT-large beats bert-base (p = 0.0104) but is **not** significantly
better than InLegalBERT+ContractNLI (p = 1.0000, 20 vs 21 discordant). A model
3.6× the size and 4× the latency buys no measurable accuracy over the transfer
chain.

ENTAILED is the weakest class for every model (0.631–0.772 vs 0.917–0.933 for
NOT_MENTIONED) — it is the class that requires deciding the insurer was right.

**The LLM arm, on the same 353-example test split.** Built this session so the
cost column has both sides: the real alternative to fine-tuning a small encoder
is not fine-tuning a large one, it is calling an API and training nothing.

| arm | macro-F1 | ms/example | $/1,000 examples | trained on |
|---|---|---|---|---|
| **ModernBERT-large** | **0.839 ±0.011** | 17.8 | **free** | 2,812 ex |
| InLegalBERT + ContractNLI | 0.828 ±0.014 | **4.5** | **free** | 2,812 ex |
| InLegalBERT | 0.794 ±0.013 | 4.4 | free | 2,812 ex |
| bert-base-uncased | 0.774 ±0.022 | 4.5 | free | 2,812 ex |
| legal-bert-base | 0.774 ±0.012 | 4.4 | free | 2,812 ex |
| 3-shot @ anthropic | 0.683 | 1,111 | 2.70 | 3 ex |
| zero-shot @ anthropic | 0.670 | 1,055 | 0.72 | 0 ex |
| zero-shot @ google | 0.608 | 817 | 0.07 | 0 ex |
| 3-shot @ google | 0.557 | 833 | 0.16 | 3 ex |

**Fine-tuning wins by 0.156 macro-F1, and it is not close.** The *weakest*
fine-tuned encoder beats the *best* prompted arm by 0.091. A 109M-parameter
InLegalBERT is 0.145 ahead of prompted Claude-Haiku at **4.5 ms against 1,111
ms** — 250 times faster — and costs one training run rather than $2.70 per
thousand examples forever. Nothing was unparseable at Anthropic and 2% at
Google, so this is not a formatting artefact.

**Few-shot made Google worse**, 0.608 → 0.557. Three balanced examples cost it
0.05 macro-F1, almost all of it on CONTRADICTED (0.403 → 0.283).

**Where the prompted arms actually fail is the distinction the task is about.**
They score 0.87–0.90 on NOT_MENTIONED — they can tell when a ground was never
raised — and 0.28–0.58 on CONTRADICTED. Deciding that the ombudsman *considered*
a ground and *rejected* it is the whole point of the task, and it is the one
thing prompting does not do.

### B1 — precedent retrieval, 200 queries

| Arm | nDCG@10 | Recall@50 | MRR@10 | index s | ms/query |
|---|---|---|---|---|---|
| random | 0.2875 | 0.4103 | 0.5784 | — | — |
| BM25 | 0.3497 | 0.5150 | 0.6496 | 0.1 | 11.7 |
| **BGE-M3 (zero-shot)** | **0.4585** | **0.5388** | **0.7263** | 34.4 | 13.2 |
| BM25 + BGE-M3 (RRF) | 0.4353 | 0.5375 | 0.6991 | — | — |

**Dense beats lexical by +0.109 nDCG@10, zero-shot, with no training at all**
— +0.171 over random against BM25's +0.062, so nearly three times the lift.

**The hybrid is worse than dense alone.** Reciprocal rank fusion with BM25
costs 0.023 nDCG@10 against BGE-M3 on its own. Fusion assumes both arms carry
signal; here the lexical arm mostly carries noise and drags the ranking down.
That is worth stating because RRF is usually reported as a free improvement.

The random baseline scores 0.29 because the relevance proxy is dense (41.2% of
the corpus is relevant to the average query), so the **lift is the result and
the absolute number is not**. 70% of awards plead exactly one ground, which
caps how sparse any ground-overlap proxy can be made. A hand-annotated
precedent set is what this benchmark actually needs.

---

### B2 — outcome prediction, n = 2,209, 5 document-grouped folds

| Arm | Accuracy | macro-F1 | ECE | ECE after isotonic |
|---|---|---|---|---|
| majority | 0.533 ±0.114 | 0.348 | 0.467 | 0.467 |
| logreg (metadata) | 0.799 ±0.084 | 0.799 | 0.035 | 0.041 |
| lightgbm (metadata) | 0.833 ±0.066 | 0.832 | 0.101 | 0.051 |
| **lightgbm (+ tfidf)** | **0.852 ±0.076** | 0.852 | 0.117 | **0.074** |

**The finding is the calibration, not the accuracy.** In the best arm's
reliability diagram the 0.8–0.9 confidence bin holds 84 predictions at mean
confidence 0.855 — and is **50.0% accurate**. A coin flip, announced with 86%
confidence. Isotonic regression fixes the direction but overshoots: the 0.6–0.7
bin lands at 0.861 actual. For a system that would tell a claimant how likely
they are to win, that gap is the result.

### B4 — the verification ladder, 26 claims, 2 generators, $0.82

Built this session; it was the only experiment in the plan with no code at all.
Five rungs, and the draft answer is generated **once per generator and reused
by every rung**, so the comparison is between checkers rather than between
re-rolls of a generator that A1 already showed is not deterministic.

| rung | exact before | after | delta | errors caught | cost |
|---|---|---|---|---|---|
| none | 58% | 58% | — | 0% | free |
| **deterministic gate** | 58% | **69%** | **+12** | 27% | **free** |
| self-consistency (k=3) | 58% | 52% | **−6** | 50% | $0.42 |
| chain-of-verification | 58% | 62% | +4 | **91%** | $0.18 |
| LLM judge @ anthropic | 58% | 58% | — | 0% | $0.08 |
| LLM judge @ google | 58% | **33%** | **−25** | 23% | $0.01 |

**Detection and improvement are different things, and here they are nearly
opposed.** Chain-of-verification catches 91% of the generator's errors and buys
4 points. Self-consistency catches 50% and *loses* 6. The Google judge catches
23% and loses 25. Only the deterministic gate — which catches the least of any
rung that catches anything — actually improves the answer, because it is the
only checker whose repairs are never worse than what it replaced.

**The mechanism: an LLM judge anchors on the answer it is shown.**

| generator | checker | same family | wrong drafts | missed | false alarms | same wrong answer |
|---|---|---|---|---|---|---|
| anthropic | claude-haiku-4.5 | yes | 13 | **100%** | 0% | **100%** |
| google | claude-haiku-4.5 | no | 9 | **100%** | 0% | **100%** |
| anthropic | gemini-2.5-flash-lite | no | 13 | 77% | 54% | 77% |
| google | gemini-2.5-flash-lite | yes | 9 | 78% | 35% | 78% |

Claude-Haiku as judge endorsed **every single wrong answer**, raised **no**
false alarm, and independently produced the *identical wrong figure* on 100% of
them — for both generators, its own family and the other. It is not checking;
it is reproducing the number it was handed. Gemini as judge is the opposite
failure: it disagrees constantly, including with 35–54% of the *correct*
drafts, which is why acting on it costs 25 points.

**The plan predicted a same-family penalty. The data does not show one.**
Pooled, same-family judges missed 91% of errors (20/22) and cross-family judges
86% (19/22). With 22 wrong drafts on each side one claim is worth 5%, and the
difference *is* 5% — the comparison cannot resolve anything finer than itself.
Reporting "same-family checkers fail together" from that would be reading
noise, and the first version of this runner did exactly that before the
threshold went in. What the family split hides is the larger effect: the
judge's behaviour is a property of **the judge**, not of whose family it shares.

**The gate is sound, and that was checked rather than argued.** Every condition
is *necessary* for a correct settlement — non-negative, never above the bill,
never above the bill less the mandatory non-payable items, never above the
balance sum insured, exactly zero when a waiting period repudiates. It raised
**0 false alarms across 52 checks**, and a property test runs it against the
engine's own answer on 70 generated claims and asserts zero flags, so an
over-tight condition fails the suite rather than silently overwriting correct
answers. MAE fell 15,310 → 3,114 and 4,497 → **103**.

**The gate is also one-sided, and that limitation is the interesting part.**
Every condition is an upper bound, so it catches over-payment and is blind to
under-payment: measured across 28 payable claims, a figure 1% too high is
caught on 14 and one 100% too high on 27, while a figure too low is caught on
**none, at any magnitude**. There is no cheap necessary lower bound — anything
that would catch under-payment has to know the right answer, which is the
engine. So the direction arithmetic cannot see is the claimant-adverse one.
That is pinned by a test, because the obvious "improvement" is to add a lower
bound and any lower bound short of a full settlement would be unsound.

**On "zero correlation by construction".** The gate never produces a wrong
answer of its own, so the correlation between its errors and the generator's is
not zero — it is *undefined*. `phi_coefficient` returns None for a constant
vector for exactly this reason. Printing 0.00 there would be the same category
error as an MAE of zero on an arm that never answered, which is bug 11.

## 4. The policy-schedule gap — closed

The blocker was: a CIS states a product's *rules* and defers every
per-customer value to the policy schedule, which insurers do not publish. Only
**13% of extracted specs were executable** (10 of 76), because
`is_executable` is one test — is there a sum insured.

**Insurers do publish specimen schedules.** 358 found across 8 life insurers,
**351 downloaded** (167 MB), and the format measured on the 116 that carry a
text layer:

| Schedule field | Present |
|---|---|
| premium | 97% |
| schedule header | 95% |
| **sum insured** | **91%** |
| nominee | 85% |
| policy period | 80% |
| member table | 60% |
| policy number | 51% |
| insured name | 21% |
| deductible / co-pay | 5% |
| room rent | 1% |

With the layout known, `scripts/bind_policy_schedules.py` binds the missing
per-customer fields and **executability goes 13% → 100%**, verified by pushing
all 76 through the claims engine, not by re-reading the property.

The assumed value is never disguised as an extracted one: it carries
`extractor='assumed:policy-schedule-not-available'` and `confidence 0.0`, and
its Evidence span says in words that no document stated it.

**What is still missing**: every one of the 358 specimens is life-line. Room
rent appears in 1% and deductible in 5% because life schedules carry no such
sub-limits. For health those values come from the CIS instead — which is why
this works at all — but a health specimen schedule would still be better
evidence than a band assumption.

---

## 5. A bug this work exposed in the claims engine

Binding the schedules made the engine's behaviour without one measurable, and
it was wrong in the dangerous direction.

`_eligible_room_rate` substituted `Decimal(0)` for an absent sum insured. A
"1% of sum insured per day" room cap therefore resolved to an entitlement of
**₹0** — so the engine deducted the entire room charge, and because the room
ratio was `0 / charged = 0`, scaled **every associated charge head to
nothing**. No exception, no warning, just a smaller number.

- It hit **66 of 76** real CIS-derived specs, the ones with no sum insured.
- On the probe claim it understated the payable by **₹12,320** — ₹227,239
  against the correct ₹239,559.
- `PolicySpec.is_executable`'s own docstring asserted the engine would "warn
  and under-deduct". It over-deducted. The docstring is now corrected and
  points at the test.

Fixed in `Limit.resolve` (percent-of-SI with an unknown base returns None —
unresolvable, not zero) and at all three call sites, with a warning saying the
figure is an upper bound rather than a settlement. Three regression tests
added, and I confirmed they fail when the old line is put back.

---

## 6. To do

**Closed this session**

1. ~~Finish the cross-provider A1~~ — done, and the variance study turned out
   to be the finding: five of eight arms are non-deterministic at temperature 0.
2. ~~Build **B4**~~ — built, run, and reported in §3. Ladder plus the
   generator/checker analysis.
3. ~~**A3 LLM arm**~~ — built; zero-shot and few-shot against both providers on
   the same 353-example test split the encoders were scored on.
4. ~~**B1 dense arm**~~ — BGE-M3 at 0.4585 nDCG@10 and the RRF hybrid, which is
   worse than dense alone.
5. ~~Lift outcome coverage above 65%~~ — 64.9% → 67.8%, +290 awards, nothing
   lost.
6. ~~Fix and verify the silent bugs~~ — all eleven revert-verified, §8.

**Still ready to run, nothing blocking**

7. **Life A3 dataset**: 5,930 life awards and 2,515 life policy documents
   exist, no entailment set built from them. Non-disclosure under Section 45 is
   the obvious first task — 72% of life wordings cite it.
8. **Parse the 211 health policy wordings into PolicySpecs.** The 251 CIS are
   all classified and the 77 health ones extracted; the wordings are untouched.
   The 56 `uncertain` CIS are worth a second look — even half being health would
   add ~28 specs to a corpus of 77.
9. **Scale A1's variance study.** Five of eight arms disagree with themselves at
   temperature 0 on 12 claims; the plan's 500-claim version would make that a
   headline rather than a footnote.

**Needs a decision, not code**

10. **Gold PolicySpecs**, 20–30 hand-verified. The only way to turn A2's fill
    rate into an accuracy. ~20–30 hours of human work.
11. **Licence clearing** before any corpus release. Nothing on CIO, insurer
    sites or GI Council is affirmatively licensed.
12. **DocILE access form** — days of latency, not yet submitted.

---

## 7. Blockers

**Hard — no code fixes this**

| Blocker | Consequence |
|---|---|
| **Real hospital bills: zero** | B3 cannot run. Synthetic bills exercise the engine correctly but have no real layout, scanner noise or hospital abbreviations, so a VLM scored on them tells you nothing about real ones. This is the one place where the workaround does not substitute. |

**Soft — workaround in place**

| Blocker | Status |
|---|---|
| Policy schedules unpublished | **Closed.** 351 specimens, format measured, binding built, 13% → 100% executable. |
| No health specimen schedules | Open, low impact — health sub-limits come from the CIS. |
| **LIC** absent | Wayback throttles every attempt. Recorded as *throttled*, never as empty. Needs a retry when the archive quiets. |
| $10 credit | The full A1 variance study at plan scale would exceed it. Runs are budget-capped in code. |

**Resolved this session**

| Was | Now |
|---|---|
| Only Star Health past the WAF | **All six**: Care Health 160, Oriental 66, Niva Bupa 28, ICICI Lombard 27, Manipal Cigna 25 — 635 PDFs total |
| No health policy documents downloaded | 211 |
| Policy schedules impossible | 351 specimens, format derived, binding shipped |
| Engine silently over-deducting without a sum insured | Fixed, 3 regression tests |
| A1 results file not reproducible | **Closed.** 144 calls, cross-provider, saved |
| B4 not built | **Closed.** Built, run, reported |
| B1 had only a lexical arm | **Closed.** Dense and hybrid both run |
| Eleven silent bugs fixed but unpinned | **Closed.** All eleven revert-verified |

---

## 8. The pattern — eleven silent bugs, all now revert-verified

**Eleven bugs this project. Every one silent.** None raised an exception; each
produced a plausible number or a plausible file.

All eleven were already fixed when they were found. What was missing until now
is the thing that stops them coming back: **a test that provably fails when the
bug is put back**. A fix nobody can re-break on purpose is not a fixed bug, it
is a lucky one. Four of them had no test at all, and two more had tests against
the *regex* rather than the code that uses it — so a revert of the actual fix
would have sailed through.

Each row below was verified by reintroducing the original defect in the
production source, running the named tests, confirming they fail, and restoring
the file. That is `scripts/verify_silent_bugs.py`, it is re-runnable, and it
exits non-zero if any bug goes uncaught or if the suite is not green before and
after. Adding a row is the price of claiming a bug is fixed.

| # | bug | the impossible number | now pinned by |
|---|---|---|---|
| 1 | B2 accuracy 0.917 — a single held-out split of 4 documents | base rates of 64 / 80 / 95 / 43% across the documents one split picked | `grouped_document_folds` + 3 tests |
| 2 | B2 majority baseline 0.812 — inverted, predicting the minority | a constant predictor beating the base rate | `majority_probability` + 3 tests |
| 3 | B2 calibration ECE 0.0000 — isotonic fitted on its own eval set | a constant predictor cannot be perfectly calibrated | `calibration_slice` + 3 tests |
| 4 | B1 nDCG 0.72 — proxy marking 52.7% of the corpus relevant | at that density shuffling scores well | `relevance` + 5 tests |
| 5 | A3 ladder ordering reported from inside its own seed variance | within-model sd ≥ between-model gap | `ladder_separation` + 4 tests |
| 6 | UIN empty across 3,499 documents — `\b` defeated by `%20` | a whole column blank | `doclink_for` + 4 tests |
| 7 | CIS haul 97 instead of 269 — `\b` defeated by `_` | every `_CIS.pdf` filed as "other" | `classify` + existing tests |
| 8 | a 190-char filename aborting a 2,528-file download at 2,387 | a download that stops 94% through | `safe_name` + 8 tests |
| 9 | scanner-probe URLs corrupting 44,162 manifest rows to 28,308 | a manifest that shrinks | `is_plausible_document` + 19 tests |
| 10 | zero-for-unknown sum insured — over-deducting on 87% of real specs | an *unbound* spec paying less than a capped one | `Limit.resolve` + 3 tests |
| 11 | 76 specs written into 71 files — truncated stems colliding | 76 writes cannot leave 71 files | `spec_filename` + 5 tests |

Two more that are not in the table because they were caught before they reached
a result: three PAL "failures" that were all my sandbox rather than the method
and would have understated it by 75 points; and A1's empty-output arms
reporting **MAE ₹0** — the best value in the column — next to a 100%
catastrophic rate, because `summarise` returned 0.0 for "no data".

**The defence was never the test suite.** The suite was green through most of
these. It was asking whether each number *could* be true. The suite is what
stops them recurring, which is a different job, and it is now doing it.

Three lessons, each learned the hard way:

**The tool you verify with must be at least as correct as the tool you wrote.**
I nearly "repaired" a healthy manifest because I checked a CSV with `awk -F,`,
which does not understand quoted fields. And the probe written to validate this
session's outcome patterns was itself 300× slower than it needed to be, calling
`strip_trailing_noise` 118,000 times, because I wrote it carelessly.

**Measure a change against what it overturns, not against what it adds.** The
eight outcome patterns added in §2 were each tested against the 6,377
already-labelled awards before any went in; three otherwise-tempting candidates
were dropped because they relabelled awards that were already right.

**A threshold beats a comparison when the sample is small.** B4's first runner
printed "same-family checkers do fail together" off an 89%-versus-88% split on
22 wrong drafts, where one claim is worth 5%. It now states what one claim is
worth and refuses the verdict when the difference is smaller.
