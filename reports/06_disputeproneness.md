# 06 — Dispute-proneness detectors

Phase 6. No API spend. 24 September 2026.
Code: `src/bima/parsing/dispute_signals.py`. Runner:
`scripts/run_dispute_signals.py`. Results: `results/dispute_signals.json`.

**All four detectors are built and run over all 93 health wordings. The
predictive half cannot be run: only two insurers have both a wording in this
corpus and twenty or more decided health awards.** That is reported as the null
it is, not dressed up as a weak finding.

---

## 1. What was built

| ID | Signal | What it measures |
|---|---|---|
| **D1** | undefined terms | Title-Case terms used in operative clauses that the Definitions section never defines |
| **D2** | discretionary language | six formulations that leave a decision with the insurer in a way a claimant cannot check |
| **D3** | cross-reference depth | the clause reference graph, and chains three or more links long |
| **D4** | exclusion conformance | custom exclusions duplicating or contradicting Excl01–Excl18 |

Scope and attachment ambiguity were excluded, as instructed. They need a
syntactic analysis this corpus does not support, and a poor approximation would
add noise that swamps the four signals above.

A note on what these are *not*. They do not measure whether a policy is bad for
a claimant — a policy can be tightly drafted and mean. They measure how much
room a clause leaves for two honest readers to disagree, which is the only
thing a parser can see.

---

## 2. Results over 93 health wordings

| Detector | Median | Mean | Max | Wordings with any |
|---|---|---|---|---|
| D1 defined terms | 12 | 16.8 | 60 | 54 / 93 |
| D1 undefined terms | 30 | 32.8 | 140 | 63 / 93 |
| D1 undefined rate | 0.17 | 0.19 | 0.41 | 63 / 93 |
| **D2 discretionary phrases** | **1** | **1.31** | **3** | **75 / 93** |
| D2 per 10k characters | 0.14 | 0.13 | 0.30 | 75 / 93 |
| D3 clauses | 276 | 256.8 | 925 | 93 / 93 |
| D3 max reference depth | 2 | 2.48 | 8 | 93 / 93 |
| D3 chains of depth 3+ | 0 | 1.10 | 18 | 34 / 93 |
| D3 dangling references | 1 | 0.89 | 6 | 48 / 93 |
| D4 standard codes cited | 16 | 9.54 | 18 | 61 / 93 |
| D4 custom exclusion blocks | 1 | 1.00 | 23 | 48 / 93 |

Mean discretionary phrases per wording: **1.31, 95% CI [1.15, 1.47]**.

> **These D1 figures are a correction.** The first run of this table reported a
> median of 31 undefined terms against a median of **zero** defined terms — that
> is, half the wordings appeared to define nothing at all while using dozens of
> capitalised terms of art. A document that defines nothing is possible; forty-six
> of them is not.
>
> The cause was the pattern that recognises a definition. It accepted `1.`, `1)`,
> `(a)` and bullets, but not `2.1` — which is how most of these documents number
> their definitions. Seventeen wordings extracted **zero** definitions, and with
> nothing defined every repeated Title-Case phrase in the body counted as
> undefined. One wording was scored at 0 defined and 153 undefined; it defines 54
> (**silent bug 20**).
>
> After the fix, median defined terms is 12 and twelve wordings changed. **D2,
> D3 and D4 are unaffected** — their patterns never depended on the numbering —
> so every headline finding below stands unchanged.
>
> Nine wordings still show a Definitions section with no extractable definition.
> Those are scanned documents whose definition lists did not survive text
> extraction, and their D1 counts should be read as upper bounds.

### The five findings worth stating

**Four in five wordings contain discretionary language** — 75 of 93. By kind:

| Formulation | Occurrences |
|---|---|
| "in the opinion of the Company" | 72 |
| "to the satisfaction of the Company" | 39 |
| "as determined by the Company" | 5 |
| "the Company may, at its discretion" | 4 |
| "at the sole discretion of the Company" | 2 |

The two that dominate are the two that read as least aggressive. "At the sole
discretion of the Company" appears twice in ninety-three documents; "in the
opinion of the Company" appears seventy-two times. The clause that actually
transfers the decision is the mild-sounding one.

**A third of wordings have no Definitions section the parser can find** —
67.7% have one, 95% CI [57.7%, 76.4%]. Some of that is parser reach: a
Definitions section laid out as a table, or titled something unusual, will be
missed. But the median wording that *does* have one still uses **31** repeated
Title-Case terms it never defines.

**Half of wordings restate a standard exclusion without citing its code** —
50.5%, 95% CI [40.6%, 60.5%]. The point of the IRDAI standardisation is that
these eighteen exclusions appear once, in prescribed words, so a claimant can
recognise them. A wording that paraphrases Excl01 inside a custom block defeats
that, and it is the most directly actionable finding here because conformance
is checkable by a regulator.

**Cross-references are shallower than expected.** Median maximum depth is 2 and
only 34 of 93 wordings have any chain of depth 3 or more. The drafting problem
in this corpus is not deep nesting. It is the **48 wordings with dangling
references** — a clause pointing at a clause number that does not exist in the
document, which is a strictly worse failure than a deep chain because it cannot
be resolved at all.

**Clause counts are large.** Median 276 numbered clauses, maximum 925. Any
claim decision under such a document is a retrieval problem before it is a
reasoning problem, which is the case for B1 existing.

---

## 3. The predictive test — not possible

The plan was to test whether detector counts predict dispute rate in the award
corpus, controlling for claim amount and clause type. That requires joining
wordings to awards, and the only available key is the insurer.

| Step | Count |
|---|---|
| Health wordings analysed | 93 |
| Wordings with an insurer resolved | **93 / 93** |
| Distinct insurers in the wordings | 5 |
| Insurers also present in the health award corpus | **4** |
| Insurers with ≥ 20 decided health awards | **2** |

The two that qualify:

| Insurer | Wordings | D1 | D2 | D3 | D4 missing | Awards decided | Insurer loses |
|---|---|---|---|---|---|---|---|
| National Insurance | 14 | 62.6 | 1.9 | 0.7 | 3.0 | 316 | **78.2%** |
| United India Insurance | 28 | 38.5 | 1.8 | 0.1 | 2.2 | 346 | **67.3%** |

**Two points cannot support a correlation.** The directional reading — the
insurer with more undefined terms, deeper reference chains and more missing
standard codes also loses more of its appeals — is consistent with the
hypothesis and is worth exactly nothing as evidence. Reporting it as a finding
would be reading two data points.

No correlation, no regression, no controls for claim amount or clause type were
computed, because with n = 2 they would be arithmetic rather than inference.

### Why the join fails, and what would fix it

Three separate problems, in increasing difficulty:

1. **The wordings corpus is narrow.** 93 health wordings span five insurers,
   because the crawl reached whichever insurers published wordings at
   predictable URLs. The award corpus spans twelve.
2. **The join is at the wrong level.** An insurer sells dozens of health
   products. A claim decided against United India was not necessarily decided
   under the wording analysed here. The right key is the UIN, which awards
   almost never state.
3. **"Dispute rate" has no denominator.** Loss rate — the share of decided
   appeals the insurer loses — is computable. The rate that matters, disputes
   per policy sold, needs exposure data that is not public.

The tractable fix is the first: crawling the remaining insurers' health
wordings would take the matched set from two to perhaps eight, which is still
small but no longer trivially so. The second needs UIN-level linkage that this
corpus does not support.

---

## 4. Two measurement problems found and fixed

**The insurer join silently matched nothing.** The first version derived the
insurer from the wording's file path with a regex. Stored paths are flattened
URLs — `download-documents__health-insurance__health-prime-rider__Health-Prime-
Retail-Rider-Wording-Final.pdf` — and name a *product*, never an insurer. The
regex matched zero of 93 and the script reported "insurers with both wordings
and awards: 0", which reads like an absent relationship rather than an absent
join. Fixed by joining through the crawl manifest, which records the insurer
against each filename: **0 unresolved of 93**.

This is the same failure shape as the rest of this project's silent bugs: a
plausible zero that meant something entirely different from what it looked like.

**D1 needed a repetition threshold.** A single Title-Case phrase is as likely to
be a heading or a proper noun as a term of art, so only terms used twice or
more count as undefined. Without it the detector reported every capitalised
fragment in the document.

---

## 5. What changed in the paper's claims

**New, with figures:**

1. 75 of 93 health wordings (81%) contain discretionary language; "in the
   opinion of the Company" accounts for 72 of the 122 occurrences.
2. 50.5% [40.6%, 60.5%] restate an IRDAI standard exclusion without citing its
   code.
3. The median health wording has 276 numbered clauses and 31 repeated
   Title-Case terms that its Definitions section never defines.
4. 48 of 93 contain at least one dangling cross-reference.

**Not established, and reported as such:**

5. That any detector predicts how claims are actually decided. Two matched
   insurers is not a sample. The directional pattern is recorded in
   `results/dispute_signals.json` and should not appear in the paper as a
   result.

**Claim to avoid:** nothing here licenses saying a wording is "unfair". The
detectors measure interpretive room, not outcome fairness, and the data that
would connect the two does not exist in this corpus.
