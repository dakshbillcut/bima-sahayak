# Experiment status: A3, B1, B2

What has been trained, what it scores, and — more usefully — which of those
scores turned out not to mean what they first appeared to.

Every number here comes from running the code in this repository. A3, B1 and
B2 are entirely local and need no API key; A2's LLM arm cost **$0.046**.

---

## The recurring problem: every first result was wrong

Every experiment's first run looked plausible and was not. The pattern is
stated up front because it kept recurring:

| Experiment | First result | What it actually was |
|---|---|---|
| B2 outcome | 0.917 accuracy | A 4-document test split that was 81% one class, plus an inverted majority baseline |
| B2 calibration | ECE 0.0000 after isotonic | Isotonic fitted on the predictions it was scored against |
| B1 retrieval | nDCG@10 0.72 | A relevance proxy marking 52.7% of the corpus relevant |
| A3 ladder | bert-base 0.838 vs LegalBERT 0.789 | Seed-to-seed variance is ±0.09; the gap is noise |
| A2 model choice | qwen3.7-flash, cheapest per token | A reasoning model returning **empty content** while billing for it |
| Life wordings | 1 wording in 3,873 PDFs | Health-tuned patterns; life insurers say "policy **document**" → 88 |
| Life manifest | 44,162 rows, then 28,308 | Scanner-probe URLs with embedded quotes broke the CSV round-trip |

None produced an error. They produced plausible numbers. The only defence was
asking whether each number *could* be true — the calibration bug gave itself
away because the majority baseline also reached ECE 0.0000, which is
impossible for a constant predictor.

---

## A3: clause-denial entailment

### The task

Isomorphic to ContractNLI, deliberately, because that is what makes the
transfer chain meaningful:

```
premise      the fact pattern: what happened, what the insurer pleaded
hypothesis   "The insurer validly denied this claim on the ground that
              the condition treated was a pre-existing disease."
label        ENTAILED       the ombudsman upheld the repudiation
             CONTRADICTED   the ombudsman set it aside
             NOT_MENTIONED  that ground was never raised in this case
```

The NotMentioned class is the point. Insurers deny on grounds they never
pleaded and grounds the policy does not contain, so "not in issue" has to be a
first-class answer. No 2-way NLI set offers it.

### Dataset

**3,419 examples from 1,022 health awards**, split by source document with
zero train/test award overlap.

| Split | Examples |
|---|---|
| train | 2,812 |
| dev | 254 |
| test | 353 |

| Label | Share |
|---|---|
| NOT_MENTIONED | 58.7% |
| CONTRADICTED | 21.0% |
| ENTAILED | 20.3% |

### Leakage control

An award states its own answer, so a model trained on raw award text learns to
find the verdict sentence and nothing else. Section segmentation fires on only
44% of awards and cannot be the defence. Instead every premise is truncated
before the ombudsman starts reasoning, by the strictest cut available:

| Method | Share | Cut at |
|---|---|---|
| holding | 86.5% | the sentence the outcome was read from |
| observations | 13.3% | the observations/conclusion marker |
| ratio | 0.2% | 60% of the text (weakest, flagged) |

Denial grounds are re-extracted **from the truncated premise only**. A ground
the ombudsman names while rejecting it was never the insurer's plea, and
counting it would leak the answer through the hypothesis.

### Transfer corpora, all CC-BY or MIT

| Corpus | Size | Role |
|---|---|---|
| ContractNLI | **10,319** examples, 607 NDAs × 17 hypotheses | the isomorphic intermediate task |
| CUAD | 510 contracts, 408 train / 102 test | clause location |
| LEDGAR | 60,000 train, 100 classes | clause-type signal |
| InLegalBERT | encoder, MIT | Indian legal register |

ContractNLI loaded to **exactly 10,319 examples**, matching the paper — a
useful check that the loader is correct. The Hub route had resolved only
LegalBench's 8-train/82-test probe slice; the real set came from Stanford.

### The seed problem, and what it did to the ladder

Two runs of **bert-base on identical data** scored **0.746** and **0.838**
macro-F1. That 0.09 swing comes from classifier-head initialisation and batch
order alone — larger than the entire spread between ladder rungs.

Re-running every rung across 3 seeds gives the final ladder:

| Model | Params | macro-F1 | Accuracy | ms/example |
|---|---|---|---|---|
| **ModernBERT-large** | 396M | **0.839 ±0.011** | 0.874 | 17.8 |
| **InLegalBERT + ContractNLI** | **109M** | **0.828 ±0.014** | 0.870 | **4.5** |
| InLegalBERT | 109M | 0.794 ±0.013 | 0.849 | 4.4 |
| bert-base-uncased | 109M | 0.774 ±0.022 | 0.835 | 4.5 |
| legal-bert-base-uncased | 109M | 0.774 ±0.012 | 0.839 | 4.4 |

**The transfer chain is the headline.** InLegalBERT → ContractNLI → ombudsman
gains **+0.034 over InLegalBERT alone (~2.5 sd)** and lands within 0.011 of a
model 3.6× its size, at a quarter of the latency. McNemar finds no significant
difference between them (p = 1.0000). The gain concentrates on **ENTAILED**
(0.680 → 0.749), the hardest class — which is where ContractNLI's "does this
document support this claim" training should help, so the effect arrives
exactly where theory predicts.

Largest within-model sd: **0.022**. Spread between model means: **0.066**.
With ModernBERT included the ladder does separate; among the three
base-sized encoders alone it does not (their spread is 0.021, inside the
noise).

**Two readings, and the cost column decides which matters.**

*Scale wins.* ModernBERT-large is +0.045 macro-F1 over the best base-sized
model — four times the seed noise, so real. It costs 3.6× the parameters and
**4× the inference latency** for it.

*Indian legal register helps, weakly.* InLegalBERT is +0.020 over both
bert-base and LegalBERT, about 1.5 sd. The direction matches the plan's
hypothesis and is consistent across seeds, but it is not a strong effect.
Notably LegalBERT — legal register, non-Indian — gives **no** advantage over
plain bert-base at all. Whatever InLegalBERT contributes is specific to Indian
legal text, not to legal text generally.

At 4.4 ms and 109M parameters, InLegalBERT is the value pick; ModernBERT-large
is what to use if 18 ms per example is affordable.

### A methodological trap worth naming, seen in both directions

Single-seed McNemar and multi-seed variance disagreed twice, opposite ways:

| Comparison | Single-seed McNemar | Across 3 seeds |
|---|---|---|
| InLegalBERT vs bert-base | **significant**, p = 0.0062 | +0.020, ~1.5 sd — weak |
| ModernBERT-large vs InLegalBERT | **not** significant, p = 1.0000 | +0.045, ~4 sd — clear |

Both tests are computed correctly. McNemar asks whether two *specific trained
models* differ on these items; it says nothing about whether training that
architecture again would reproduce the gap. On one seed it over-claimed, on
another it under-claimed.

Report the significance test **alongside** the variance, never instead of it.
Either number alone would have been true and misleading at once.

### Where the task is actually hard

| Model | ENTAILED | CONTRADICTED | NOT_MENTIONED |
|---|---|---|---|
| ModernBERT-large | 0.772 | 0.817 | 0.928 |
| InLegalBERT | 0.680 | 0.773 | 0.930 |
| bert-base-uncased | 0.645 | 0.761 | 0.917 |
| legal-bert-base-uncased | 0.631 | 0.759 | 0.931 |

Note where the models differ. **NOT_MENTIONED is flat at ~0.93 across the
entire ladder** — every model, from bert-base to a 396M encoder, is equally
good at it. The whole spread between rungs comes from ENTAILED and
CONTRADICTED. Scale and legal pretraining buy nothing on the easy class and
everything on the hard ones, which is the sharpest argument that the task is
measuring adjudication rather than keyword detection.

NOT_MENTIONED is easy — deciding a ground was never pleaded is close to a
keyword check. **ENTAILED is consistently the weakest**, and that is the
substantive finding: it is the class that requires concluding the insurer was
*right*, which needs the clause reasoning the premise deliberately stops short
of. The models can tell what was argued; they are much worse at telling who
should win.

### A note on the excluded runs

Four earlier runs predate seeding and are excluded from the aggregate. They
are not reproducible, and all four happened to land high — bert-base at 0.838
against a seeded mean of 0.774. Averaging them in would have inflated each
model by a different amount.

---

## B2: outcome prediction with calibration

### Setup

2,209 leak-free examples from 20 source bundles, base rate 46.7% allowed.

**Grouped 5-fold CV over documents**, not a single split. With only 20 groups
a single split is not representative: the one first chosen gave test documents
at 64%, 80%, 95% and 100% allowed against 42% in train. Calibration is held
out too — each fold carves a further slice of *documents* from its own
training data to fit isotonic.

### Results

| Arm | Accuracy | macro-F1 | ECE | Brier | ECE (calibrated) |
|---|---|---|---|---|---|
| majority | 0.533 ±0.114 | 0.348 ±0.053 | 0.4672 | 0.4672 | 0.4672 |
| logreg (metadata) | 0.799 ±0.084 | 0.799 ±0.123 | 0.0348 | 0.1409 | 0.0407 |
| lightgbm (metadata) | 0.833 ±0.066 | 0.832 ±0.074 | 0.1008 | 0.1293 | 0.0506 |
| **lightgbm (metadata + tfidf)** | **0.852 ±0.076** | **0.852 ±0.082** | 0.1173 | 0.1254 | **0.0736** |

Lift over majority: **+0.319 accuracy, +0.504 macro-F1**. Per-fold accuracy
0.925 / 0.758 / 0.814 / 0.957 / 0.805 — the spread is real and comes from
genuine differences between bundles.

The majority baseline's ECE correctly does **not** move under isotonic. A
constant predictor cannot be recalibrated, and the fact that it previously
"improved" to 0.0000 is what exposed the calibration bug.

### The finding worth reporting: systematic overconfidence

| Confidence bin | n | Stated | Actual | Gap |
|---|---|---|---|---|
| 0.5–0.6 | 42 | 0.547 | 0.429 | +0.119 |
| 0.6–0.7 | 44 | 0.647 | 0.477 | +0.170 |
| 0.7–0.8 | 49 | 0.754 | 0.469 | +0.284 |
| **0.8–0.9** | **84** | **0.855** | **0.500** | **+0.355** |
| 0.9–1.0 | 1,990 | 0.995 | 0.893 | +0.102 |

At a stated confidence of 0.855 the model is right half the time. It is also
enormously over-concentrated: 90% of its predictions sit in the top bin.
Isotonic helps (ECE 0.1173 → 0.0736) but does not fix it.

For a system that tells someone whether to appeal a denial, this gap *is* the
result. Accuracy alone would have hidden it entirely.

---

## B1: precedent retrieval

Given a claim's fact pattern, retrieve prior awards that turned on the same
grounds.

### The relevance proxy nearly invalidated the experiment

Nobody has annotated which award is a useful precedent for which other, so
ground-set overlap stands in. The first definition — any single shared ground
— marked **52.7% of the corpus relevant to the average query**. At that
density nDCG@10 of 0.72 means almost nothing.

Tightening to exact ground-set identity swung too far the other way: a `{PED}`
award became irrelevant to a `{PED, non-disclosure}` one, which no lawyer would
accept, and BM25 then beat random by only +0.014 nDCG.

The settled definition is graded, which is ordinary IR practice and which nDCG
consumes natively:

```
2  identical ground sets            squarely on point
1  Jaccard overlap >= 0.5           substantially on point
0  otherwise
```

**A random baseline is reported alongside every arm.** On a proxy of this
density the floor is not zero, and no retrieval number is interpretable
without it.

### Results (graded relevance, density 41.2%)

| Arm | nDCG@10 | Recall@50 | MRR@10 | ms/query |
|---|---|---|---|---|
| random | 0.2875 | 0.4103 | 0.5784 | 0.0 |
| BM25 | 0.3497 | 0.5150 | 0.6496 | 12.1 |
| **lift** | **+0.0622** | **+0.1047** | **+0.0711** | |

*Superseded (B10, 28 Nov): "the dense (BGE-M3) and hybrid arms follow once the GPU is free".* Both were run
(HEADLINE B1-1 to B1-4): nDCG@10 BGE-M3 **0.4585**, RRF hybrid **0.4353**; BGE-M3 − random +0.171
[+0.136, +0.206]; BGE-M3 − RRF +0.023 [−0.003, +0.050], not established. The product keeps BM25 for
precedents (`reports/A5_appeal.md` 6.4).

### The honest limitation

Density stays at 41% however the threshold is set, because **70% of awards
plead exactly one ground** — so ground-set identity is simply common. No
choice of threshold fixes that; it is a property of the data.

Consequently the absolute nDCG is not the result. **The lift over random is**,
and it is modest: BM25 beats chance by 0.06 nDCG. What this benchmark actually
needs is an annotated precedent-relevance set. Ground overlap is a stand-in,
and the paper must say so rather than report 0.35 as though it were a
retrieval score in the usual sense.

---

## A2: the extraction ladder now has two rungs

Same 77 health CIS, same product-rule fields, so the comparison is
like-for-like.

| Arm | Mean rule fill | Schema valid | Cost |
|---|---|---|---|
| regex / layout baseline | 18.0% | n/a | free |
| **LLM (gemini-2.5-flash-lite)** | **53.6%** | **100%** | **$0.046 total** |

**+35.6 points**, at **$0.0006 per document**. JSON mode gives schema validity
by construction — 77 of 77, no retries.

| Field | Baseline | LLM |
|---|---|---|
| day_care_covered | 19% | 73% |
| pre/post_hospitalisation_days | 4% / 10% | 68% / 68% |
| room_rent_basis | 21% | 60% |
| ayush_covered | 10% | 56% |
| icu_basis | 17% | 44% |
| proportionate_deduction_applies | 14% | 39% |
| co_pay_percent | 48% | 22% |

Note the one **regression**: co-pay drops from 48% to 22%. The regex reads any
percentage in the co-pay row; the LLM is instructed to return null unless the
document actually states a co-pay. Some of that 48% was the baseline picking
up percentages that were not co-pays — the same failure mode found earlier
when a "125% of sum insured" restoration clause parsed as a 125% co-pay. A
lower fill rate here is probably a *better* extraction, which is exactly why
fill rate alone cannot be the final metric and gold PolicySpecs are needed.

The LLM also fills the waiting periods the baseline cannot express as scalars:
PED 75%, initial 64%, specific-disease 58%.

### The model that looked cheapest was unusable

`qwen/qwen3.7-flash` is the cheapest model on OpenRouter's price list at
$0.03/$0.13 per million tokens. It is a **reasoning model**: it spent its
entire output budget on hidden reasoning tokens and returned **empty content**
with `finish_reason: length`, while still billing for them.

Measured on one real CIS, identical prompt:

```
qwen3.7-flash            3,000 out tokens, EMPTY content    $0.00042
gpt-5-nano               2,713 out tokens, correct JSON     $0.00128
gemini-2.5-flash-lite      186 out tokens, correct JSON     $0.00050
```

The headline per-token price is not the cost. Check whether a model reasons
before budgeting from a price list.

---

## Life insurance: the corpus gap, closed

The award corpus is **60% life** (5,930 of 9,832) while the policy corpus was
100% general — so the largest half of the adjudication data had no policy
documents to pair against.

**Wayback sweep of 23 life insurers: 43,891 archived PDFs**, after dropping
271 scanner artefacts (see below).

| Type | Count |
|---|---|
| other | 20,995 |
| filing (IRDAI disclosures) | 13,339 |
| form | 3,637 |
| brochure | 3,397 |
| **wording** | **2,118** |
| **CIS** | **405** |

**2,523 life policy documents**, against 402 general-line wordings before.
Top contributors: ICICI Prudential 10,987 archived PDFs, Canara HSBC 6,593,
Tata AIA 4,077, SBI Life 3,873, PNB MetLife 2,477.

The throttled/empty distinction earned its keep immediately: LIC came back
**throttled** and was left for a retry, while HDFC Life and CreditAccess Life
were genuinely empty. Recording LIC as "0 documents" would have been a false
finding about India's largest insurer.

### The corpus is verified usable, not just present

2,430 downloaded files is not the same as a usable corpus, so all of them were
opened and checked (`scripts/verify_life_corpus.py`):

| Check | Result |
|---|---|
| Carry a text layer | **97%** (74 files, 3%, would need OCR) |
| Look like real policy contracts | **90%** |
| Cite Section 45 / non-disclosure | **72%** |

"Looks like a contract" means the document carries at least five of the ten
clauses a life policy must contain — death benefit, maturity, surrender value,
free-look, grace period, revival, suicide clause, nomination, exclusions,
premium term. A marketing brochure carries one or two, so this separates
contracts from the brochures that filename classification would wave through.

Coverage is even across the machinery: revival 89%, premium term 88%,
free-look 87%, nomination 87%, death benefit 85%.

**The 72% figure is the one that matters.** Non-disclosure is the denial
ground in **2,381 of the life awards** — by far the largest. A wording citing
Section 45 of the Insurance Act is directly pairable with those awards, which
is the entire reason for collecting this corpus. It is not just a pile of
documents; it is the half of the evidence that was missing.

Two insurers stand out as weak and are flagged rather than averaged away:
**Acko Life** is 100% text but only 9% contracts (its archive is marketing),
and **Shriram Life** is only 66% text-based, so a third of it is scanned.

### The third filename-bias finding

**SBI Life alone: 3,873 archived PDFs.** And the classifier found exactly
**one** wording in all of them.

That was wrong, and wrong the same way twice before. Life insurers do not say
"policy wording" — they say **"policy document"**. Adding the life vocabulary:

| Type | Before | After |
|---|---|---|
| wording | **1** | **88** |
| filing | 0 | 2,191 |
| form | 0 | 448 |
| brochure | 244 | 244 |
| other | 3,628 | 902 |

The 87 recovered documents are unambiguously real:
`SBI_Life_Annuity_Plus_Policy_Document`, `eShield_Policy_Document`,
`Grameen_Bima_Policy_Document`, `PMJJBY_Policy_Document`.

### A separate finding about what life insurers publish

**~2,200 of those 3,873 PDFs are IRDAI-mandated financial disclosures** — the
"L-form" public reporting series (L3 balance sheet, L4 premium, L5 commission,
L-28 ULIP NAV), plus newsletters and tenders. A further 448 are customer forms.

A life insurer's web archive is therefore dominated by regulatory filings, not
product documents, and a naive sweep drowns the wordings in them. They are now
labelled `filing` and `form` rather than pooled into `other`, which is what
made the 88 wordings visible.

---

## NCDRC: the plan's open question 4, answered — and a way in found

The plan lists NCDRC as completely unverified: reachable at all? judgments
text or scanned? Both are now answered, and the answer is not what the
question assumed.

**ncdrc.nic.in publishes no judgments whatsoever.** The site is up, but every
PDF on it is administrative — circulars, notices, tenders, vacancy adverts,
office orders. Every historical judgment URL (`rop.html`, `judgements.html`,
`dailyorder.html`) returns 404, and the old CMS at `cms.nic.in` refuses
connections.

**The National Commission is reachable through e-Jagriti, at an undocumented
commission id.** `getStateCommissionAndCircuitBench` returns 54 rows and the
National Commission is not among them; every endpoint that sounds like it
would list it (`getNationalCommission`, `getAllCommission`, `getCommission`)
returns 500. Probing ids directly found it:

```
commissionId = 11000000     NATIONAL COMMISSION (NCDRC)
```

Verified: cases come back numbered `NC/CC/...` and the judgments are headed
"IN THE NATIONAL CONSUMER DISPUTES REDRESSAL COMMISSION, NEW DELHI".

This is the best adjudication source found so far:

| Source | Median judgment | Forum |
|---|---|---|
| **NCDRC via e-Jagriti** | **24 pages** | apex consumer forum |
| State Commission, orderType=2 | 11 pages | first appeal |
| State Commission, orderType=1 | 7 pages | interim/daily orders |
| Ombudsman digests | ~2 pages | 2004–2014 only |

Text-based, extracts cleanly, and covers the appellate end of the same dispute
chain. `EJagritiClient.commissions()` now prepends it so no caller has to know
the magic number.

---

## Reference rate tables: extracted

Both recovered through the Wayback CDX index, because the live sites are
unreachable from here — `pmjay.gov.in` and `cghs.gov.in` reset the connection
outright, and `nha.gov.in` serves a 3.8 KB JavaScript shell with no links in
the HTML. The archive held **628 PMJAY and 918 CGHS PDFs**.

| Table | Rows | Priced | Median rate |
|---|---|---|---|
| **PMJAY HBP 2.0 package master** | **1,594 codes** | 1,422 | ₹19,800 |
| PMJAY National Master | 960 codes | 955 | ₹15,000 |
| **CGHS rate list 2020** | **1,791** | 1,783 | ₹4,000 |
| CGHS Delhi NCR | 1,776 | 1,771 | ₹4,025 |
| CGHS Bhopal 2014 | 1,776 | 1,706 | ₹3,513 |

HBP 2.0 documents ~1,592 procedures and the extractor found **1,594** — a
near-exact match, which is the check that the anchor held.

### The two documents needed opposite extractors

Neither draws ruling lines, so `pdfplumber`'s table detection finds nothing in
either. But they emit text differently, and that decides the method:

- **CGHS is row-major** — serial, name, rate, serial, name, rate. Anchoring on
  the *serial sequence* survives column drift and repeated page headers.
- **PMJAY is column-major** — page 39 emits serials 921–971 as one block, then
  the columns beside them. In stream order that is 51 numbers followed by 51
  names with no way to pair them, and the row-major parser correctly returns
  **zero**. Grouping words by y-coordinate rebuilds the visual rows; the
  procedure code (`SB016A`) then anchors each one, with its rate on the same
  line.

Stream order is not row order. Which extractor is right is a property of the
document, not of the library.

One trap worth recording: PMJAY rows also carry an *old* package number
(`S1500008`) that looks like a code. Matching it would pair every row with the
wrong rate, so `PMJAY_CODE` is anchored to reject it, and a test asserts that.

---

## e-Jagriti: harvested, and the premise partly failed

The reason for harvesting it was specific and testable: proportionate
deduction, sub-limits and non-payable items appear in almost none of the
ombudsman health awards, because those digests end in 2014 before the
mechanisms spread. e-Jagriti runs from 2025.

**Measuring it rather than assuming it produced a mostly negative answer.**
First harvest, 590 cases across 20 commissions, 578 judgment PDFs:

| Mechanism | e-Jagriti cases | Ombudsman |
|---|---|---|
| proportionate deduction | **2** | 7 / 3,525 |
| sub-limit | **1** | 18 / 3,525 |
| non-payable items | **1** | 28 / 3,525 |
| pre-existing disease | 9 | 862 / 3,525 |

Two problems, both diagnosed:

**1. Only 7% of results are health-related.** Searching by respondent name
("UNITED INDIA") returns every line of business that insurer is sued over —
motor dominates. Health has to be filtered by content afterwards.

**2. `orderType=1` returns the wrong documents.** Median length was 1,655
characters and 91% of outcomes came back undetermined, which is the signature
of procedural orders rather than reasoned judgments. Probing the parameter on
one commission with an identical query:

```
orderType=1    6.8 pages / 12,396 chars    interim and daily orders
orderType=2   11.3 pages / 21,867 chars    final judgments
orderType=3    no rows
```

The default is now `orderType=2` and the harvest has been restarted. The first
run is archived under `data/processed/_superseded/` rather than deleted — its
metadata is still valid, and the two sets together quantify how much the
parameter matters.

**What this does not fix:** even with final judgments, if only 7% are health
cases then a 5,000-case harvest yields ~350 health judgments. That is worth
having but it is not the modern-mechanism corpus the plan hoped for. The
honest position is that the mechanisms this project models are
under-represented in *every* public adjudication corpus found so far, and that
is itself a finding about why the problem is unsolved.

---

## Policy terms: the wordings, and what they revealed

**402 of 419 policy wordings downloaded (533 MB).** Previously zero — the CIS
corpus gave product *rules*, but the wording is the contract, and the gap
mattered: the CIS states the room-rent basis but never says which charge heads
are exempt from the proportionate deduction a breach triggers.

Classifying by content, not filename — the same lesson a third time:

| Line of business | Wordings | Share |
|---|---|---|
| **Health** | **93** | 23% |
| Motor / other | 137 | 34% |
| Unclear | 172 | 43% |

Every one of the 402 was named "policy wording". Only the content says which
line of business it is.

### The finding

Of the 93 health wordings:

| | Count | Share |
|---|---|---|
| Impose proportionate deduction | 38 | 41% |
| ...and name which heads it spares | **9** | 10% |
| ...as a share of those imposing it | | **24%** |

**76% of policies that impose proportionate deduction never state what it
spares.** That is not a parsing shortfall — it is the contractual ambiguity
the ombudsman awards litigate, and it is why the claims engine warns rather
than silently assuming a default. Where wordings do specify, the heads are
inconsistent: ICU in 5, diagnostics in 4, pharmacy/consumables/implants in 1
each. There is no market convention to fall back on.

Also extracted, per health wording: the Excl01–Excl18 codes reproduced
(46–57 of 93), the specified-disease list behind Excl02 (cataract in 35,
then prostate, fistula, hysterectomy, hydrocele), and quantified sub-limit
language in 65%.

Written to `data/reference/proportionate_deduction_exemptions.csv`.

---

## Synthetic hospital bills

`src/bima/synth/bills.py`. **300-bill corpus runs end to end through the
claims engine.**

| Property | Value |
|---|---|
| Outcomes | 91% partially payable, 9% repudiated |
| Payable / gross | median 70.7%, p10 26.7%, p90 88.7% |
| Breach the 1%-of-SI room cap | 150 (50%) |
| Proportionate deduction fired | 142 |
| Non-payable items matched from the real IRDAI list | 273 |

Realism is aimed at the arithmetic and structure the engine consumes: room
billed per *day* (the engine deducts per day), non-payable lines drawn from
the real 145-item list so the matcher meets strings it will actually see, and
totals that reconcile by construction so any non-zero reconciliation error is
a genuine bug.

**What these cannot do.** They cannot train or evaluate B3 bill extraction.
A generated bill has no scanner noise, no hospital-specific abbreviations, no
inconsistent column alignment, no handwriting. A VLM scored on synthetic bills
would report a number that says nothing about real ones. Stated plainly
because synthetic data that looks convincing is the easiest way to believe a
pipeline works when it does not.

---

## What still needs an API key

Nothing above. A1's LLM arms, the A2 extraction ladder beyond its regex
baseline, and B4's LLM-as-judge need `ANTHROPIC_API_KEY`; the deterministic A1
arm already runs and is tested.
