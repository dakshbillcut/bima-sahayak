# Term labels: bad and dicey wording in health policies (B6)

Written 11 November 2026, **before any clause is labelled** by a model or a
person. This is the guideline for the LLM pre-labels (B6 step 3), the two
human annotators (step 4, `tools/term_review.html`) and the classifier
(step 5). A change after labelling starts is recorded at the end with the
date and the reason.

## The unit

One clause from `data/processed/clauses/health_clauses.jsonl`
(`bima.parsing.clauses`). Judge the clause **as written**, with the document
it comes from in mind, not against what the insurer may do in practice. Do
not use outside knowledge of how a term is usually read.

## The labels (multi-label)

A clause gets **every flag that applies**. A clause with no flag is **clear**.
For each flag the annotator also marks the **span** (the words that earn it),
so disagreements can be checked against the text.

| Flag | Definition | Test |
|---|---|---|
| `ambiguous` | **Two reasonable readings** that lead to different outcomes for the policyholder | Can you state two readings, each one a careful reader could hold, with different money or cover? |
| `discretionary` | The **insurer's opinion, discretion or satisfaction** decides cover, amount or process, with no stated criterion | Would the outcome change because the insurer decides so, with nothing in the text to check that decision against? |
| `undefined_term` | A term that decides cover is **not defined**, or is defined **circularly or by an open standard** ("reasonable", "necessary", "customary") with no stated measure | Would two people compute different amounts because the term has no fixed meaning? |
| `conflicting` | The clause and **another clause of the same document** give different answers for the same situation, and **the wording does not say which prevails** | Name the other clause. If the text says which prevails ("notwithstanding", "shall supersede"), it is not conflicting |
| `hidden_limitation` | A **cap, sub-limit, exclusion or condition** that reduces what is paid, stated **outside** the exclusions or limits section, or inside a definition or a benefit description | Would a reader of the benefits and exclusions sections miss this reduction? |
| `not_a_clause` | Segmentation residue: a table fragment, a list of procedure names, a header, or text cut mid-sentence so it cannot be judged | Technical flag; such clauses are excluded from the classifier's training and test sets |

**Rules.**
1. **Judge the words, not the topic.** An exclusion can be perfectly clear;
   a benefit can be ambiguous.
2. **A cap stated plainly where caps are expected is clear.** For example a
   benefit "up to Rs.15,000 in a Policy Year" inside that benefit's own clause.
   It is a `hidden_limitation` only if it reduces another benefit, or sits
   where a reader would not look (a definition, a claims-procedure clause, a
   note under a table).
3. **Regulator-standard wording counts too.** If a standard IRDAI exclusion
   uses an open term ("directly or indirectly"), flag it. That it is standard
   is recorded separately (the clause carries an `Excl` heading), not used to
   excuse it.
4. **Process clauses** (documents, intimation) are `discretionary` only when
   the discretion can defeat or reduce a claim ("any other document the
   Company may require" can; "the Company may waive a document" cannot).
5. If unsure between `ambiguous` and `undefined_term`: `undefined_term` when
   the problem is one word or phrase with no fixed meaning; `ambiguous` when
   the sentence's structure allows two readings.

## Examples (verbatim from the clause file, with ids)

**clear**
* `1faddea2d287:c114` (Niva Bupa, p 32): "11.29 Grace Period means the specified period of time immediately following the premium due date during which a payment can be made to Renew or continue a policy in force without loss of continuity benefits such as Waiting Periods and coverage of Pre-existing Diseases."
* `9b577e1226bb:c15` (Star Health CIS, p 5): "25. Repatriation of Mortal Remains: Following an admissible claim for hospitalization under the policy, the Company shall reimburse up to Rs.15,000/- in a Policy Year towards the cost of repatriation of mortal remains of the Insured Person (including the cost of embalming and coffin charges) ...". The cap sits in the benefit's own clause (rule 2).

**ambiguous**
* `103779348453:c4` (Star Health CIS, p 9): "Note: Expenses relating to Associated Expenses will be considered in proportion to the eligible room rent/room category." *In proportion to the rent* (a rupee ratio) and *in proportion to the category* (a category step) give different deductions. Also `hidden_limitation`: the same clause caps room rent at "maximum of Rs.5,000/- per day" inside a 2%-of-sum-insured rule.
* `7377ec73b8a1:c16.p5` (Care Health CIS, p 11): "Any Claim in respect of any Insured Person for, arising out of or directly or indirectly due to any of the following shall not be admissible unless expressly stated to the contrary elsewhere in the Policy Terms and conditions." How far "indirectly due to" reaches, and which later clauses count as "expressly stated to the contrary", both allow two readings.

**discretionary**
* `4c5439cf92ec:c40.p18` (Care Health, p 4): "We may, at Our discretion, adjust the scope of cover and / or the premium paid or payable, accordingly."
* `bd00c98a432d:c45.p6` (Niva Bupa, p 25): "The availability, scope, terms and conditions of such benefits and services may be modified, withdrawn, replaced or reviewed by the Company at its discretion."

**undefined_term**
* `2ed123866ffe:c32` (Care Health, p 6): "2.1.40. Reasonable and Customary Charges ... means the charges for services or supplies, which are the standard charges for the specific provider and consistent with the prevailing charges in the geographical area for identical or similar services ...". It is defined, but by an open standard ("prevailing charges in the geographical area") with no stated source or measure.
* `2ed123866ffe:c61.p7` (Care Health, p 8): "(iii) The Medical Expenses are Reasonable and Customary Charges which are necessarily incurred." "Necessarily incurred" is not defined.

**conflicting**
* Boundary, **not** conflicting: `9adc5eb689f0:c107` (Care Health, p 36): "3.2.9 Grace Period cover Notwithstanding anything to the contrary in the Policy, if this Optional Benefit is opted, the Company shall provide coverage ...". The clause says it prevails, so the conflict is resolved in the text.
* Boundary, **not** conflicting: `25b83dc373e9:c1.p33` (Care Health, p 1): "This Benefit shall supersede exclusion of Parkinson's disease specified under ...". Also resolved.
* Positive examples: **none found by search before labelling, and none invented.** The first two found in labelling will be added here, with their ids and the date.

**hidden_limitation**
* `103779348453:c4` (Star Health CIS, p 9): "a. 2% of Basic Sum Insured maximum of Rs.5,000/- per day". A rupee ceiling inside a percentage rule, so the percentage a reader sees is not the limit that applies.
* `02aa51777a87:c2.p17` (Care Health Senior Health Advantage, p 5): "... the maximum eligible Room Rent of the Insured Person payable by the Company is limited to 1% of the Sum Insured per day of Hospitalization Any amount accrued under 'No Claim Bonus (NCB)' or ...". The room-rent limit appears inside a definition and turns on what counts as the sum insured.

**not_a_clause**
* `15126ef2694a:c167.p16` (Niva Bupa, p 64): "Header Procedure Name Operations On The Foreskin Local Excision And Destruction Of Diseased Tissue Of The Penis ..." (a day-care procedure table).
* `4bce1a10ebf3:c32.p4` (Niva Bupa, p 11): "... either by way of Up to 30 days 31 to 90 days 91 to 180 days 181 to 365 days ...". A premium table flattened into text.

## What the labels feed

* **B6 classifier:** one binary head per flag (`not_a_clause` excluded). The display threshold is set so shown flags reach at least 0.80 precision on the human dev set.
* **Dispute evidence** maps flags to the denial grounds in the award corpus.
* **Track A's A3 screen** shows a flag with its span and the clause id, never a bare score.

## Changes

* **27 Nov 2026, "directly or indirectly" (lead prompt 2.4 item 3; check in `reports/B6_dicey_terms.md`
  §2.3 and R3).** The worked example under `ambiguous` (`7377ec73b8a1:c16.p5`) and rule 3 pointed
  different ways for this phrase. Both human annotators (Daksh and Amey, labelling independently) marked
  **all 11** of the 300 gold clauses containing it `ambiguous` (and only 2 of them `undefined_term`),
  following the worked example; both pre-label families marked it `ambiguous` far less often (Claude 6
  of 11, Gemini 4 of 11). **The rule from now on:** "directly or indirectly" (and "arising out of or
  directly or indirectly due to") in an exclusion or a condition earns **`ambiguous`**: how far
  "indirectly" reaches gives two readings with different cover. It earns `undefined_term` only when a
  separate word or phrase in the clause is itself undefined. Rule 3 still applies (standard IRDAI
  wording is not excused); it now reads "flag it as `ambiguous`" for this phrase. The pre-labels' silver
  labels were relabelled to match (`ambiguous` = 1 on every silver clause with the phrase;
  `data/benchmarks/b6/silver_{train,dev}_v2.json`) and the classifier retrained once.
