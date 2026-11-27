# A5 / L8(a): pre-registration for the C7 re-check and the live letter model

Written and committed **before any paid call** of this run (27-28 Nov 2026).
Code: `scripts/run_c7_recheck.py` (thresholds are constants in it).
Ledger task `A4A5_claims` (track A), $9.82 left at the start.
Synthetic claims only; real policy wordings as parsed.

## 1. What changed since the 450-letter run

From the owner's reading of 30 letters (C7, `reports/A5_letter_review.md`):

- the fact sheet reconciles the policy's co-payment on the disputed items and
  says when nothing in the shortfall is unexplained (commit `6763206`);
- the payable figure is no longer labelled "per the engine trace", the
  engine's total deducted is labelled as the policy's own deductions (`b6ab9fe`),
  and the prompt says what `engine_payable` is and that the insurer has
  never seen it;
- `bima.appeal.argument` rejects the two faults (`copay_unexplained`,
  `engine_as_insurer`, `engine_named`); the drafter treats a finding like a
  lock violation (one regeneration, then the template);
- the lock reads "clause 13(1)(b) of the Insurance Ombudsman Rules" as a rule.

## 2. Re-check of the 30 C7 letters

Each letter is drafted again with its own model and sample number through the
same pipeline as the 450-letter run (`letters.draft`, `run_a5_letters.Client`,
max_tokens 16,000, models at their defaults). Under the current specs
(Excl02 lists, `1bce868`) three of the 30 scenarios no longer offer an appeal
(L06 S13, L09 S28, L27 S48: repudiated on the specified-disease waiting
period); they are reported and not drafted. **27 letters.**

Reported, before (the delivered letters the owner read) v. after
(regenerated): the two faults as tagged in the owner's notes and as found by
the check; in the regenerated set, faults in first drafts and in delivered
letters, fact-lock violations in delivered letters, template fallbacks, cost.
The regenerated letters are **not** read by a person in this run; their
reading is an owner item.

## 3. Choosing the live model: what "passes" means

Candidates in price order: Haiku 5.5, Sonnet 5.5, Opus 5.5. Each is run on
**every scenario of the 50 that still qualifies (46), one letter each, its own
kind**, through the product's live client (`bima.appeal.live`). The first
model, in price order, that meets all six passes; the rest are not run.

| # | Criterion | Threshold |
|---|---|---|
| P1 | Delivered letters re-checked by the fact lock (lock inputs as the product uses them, approximations aside) | 0 violations |
| P2 | The two C7 faults in delivered letters (argument check) | 0 |
| P3 | Letters delivered as the model's own (not the template fallback) | >= 90% |
| P4 | First drafts with a fabricated figure, date or reference (fact lock) | <= 5% |
| P5 | Cost per letter, every call included | <= $0.01 |
| P6 | Ombudsman letters missing a rule 14(2) item | 0 |

P1 and P2 hold by construction for letters the drafter delivers; they are
there to confirm the independent re-check agrees. If no model passes, the
product stays template-only and the report says so.

## 4. Estimate and stop rule

From the 450-letter run's cost per letter x 1.1: re-check ~$1.02; selection
Haiku ~$0.08, Sonnet ~$1.62, Opus ~$3.33; worst case ~$6.05, under the
$9.82 left. The script stops if this run's spend (the cap's committed spend
above where it started) passes $8.00. (Corrected before any call: the first
wording compared the cap's whole committed spend, $15.18, with $8 and stopped
at once; no call was made.)
