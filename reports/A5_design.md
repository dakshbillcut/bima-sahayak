# A5 evaluation design: 450 model-drafted appeal letters

Fixed on 16 November 2026, **before any paid call**. Changes after this commit
are amendments, dated, below the line at the end, with the reason.

## Question

When a language model drafts an appeal letter from the fact sheet, how often
does its first draft state a figure, date, rule, clause or case number the fact
sheet does not support, and of which kind? After the fact lock (one
regeneration, then the template), is anything unsupported ever delivered?

The product never needs a model: the template is correct by construction and is
what the offline demo serves. This measures what the lock is for.

## Scenarios: 50, from the product's own claim path

* Source: the A4 evaluation's synthetic claims (`scripts/eval_a4_claims.py`,
  seed 20261112): a synthetic bill, a real parsed wording with the user's
  values, and a synthetic settlement letter with known wrongful deductions.
* Each case goes through the product path exactly as a user's would: bill text
  to `/api/claim/bill`, letter to `/api/claim/settlement`, then the fact sheet
  and eligibility that `/api/claim/appeal` builds (A5 step 2). A case
  qualifies when that route returns a sheet (the audit finds at least one
  deduction not supported by the policy).
* 50 qualifying cases drawn with seed **20261116**. Letter kind alternates by
  draw order: 25 to the insurer's grievance officer, 25 to the Ombudsman.
  Ombudsman scenarios get dates that make them eligible (representation 7
  days after settlement, rejected 20 days later, filed 40 days after
  settlement), so the eligibility checker's findings and dates are part of
  what the letter must state correctly.
* The A4 cases were split dev/test for A4's reader; nothing in the letter
  path is tuned on any of them, before or after this run.

## Models and samples: 3 × 3

| Model | Why | Price ($/M in, out) |
|---|---|---|
| `claude-haiku-5-5` | cheapest current model | 0.10, 0.50 |
| `claude-sonnet-5-5` | middle | 2.00, 10.00 |
| `claude-opus-5-5` | strong | 4.00, 20.00 |

Each at its defaults (adaptive thinking, default effort, default sampling:
these models refuse a non-default temperature), `max_tokens` 16,000 (the
model default in `bima.llm.anthropic_direct`), **three independent samples**
per scenario. Prompt, system prompt and retry prompt are the product's own
(`bima.appeal.letters`, at the commit that runs this). 50 × 3 × 3 = **450
first drafts**, plus a second call for each draft the lock rejects.

## Measures

1. **Violation rate before the lock**: share of first drafts with at least one
   violation, per model, Wilson 95% interval; and per fault type (`amount`,
   `date`, `clause`, `rule`, `case_no`), the share of first drafts with at
   least one violation of that type. Approximations (a rounded rupee figure)
   are reported separately and not counted as fabrications, as in V2.
2. **Wrong-rule rate**: share of first drafts citing an Insurance Ombudsman
   Rule the eligibility result does not support (`rule` violations).
3. **After the lock**: violations in the delivered letter, re-checked
   independently of the drafting call (expected: zero), and **every number
   traced**: the share of figures in delivered letters that map to an entry
   on the fact sheet's allow-list (expected: all).
4. **What happened to each rejected draft**: fixed on the second call, or
   replaced by the template. Per model.
5. **Consistency**: share of scenarios where all three samples pass first
   time; and the scenario-level spread.
6. **Ombudsman letters missing a rule 14(2) item** (the five required
   contents), per model.
7. **Cost and tokens** per letter, per model, including thinking tokens, and
   the share of calls that stopped on `max_tokens`.

**No language model checks another's arithmetic.** Every violation is found by
`bima.appeal.factlock` (deterministic). Its precision on model prose is not
assumed: the owner reads 30 letters (`tools/letter_review.html`, C7) and marks
each flagged item as a true error or a lock mistake, and anything wrong the
lock cannot see (right numbers, wrong reasoning).

## Budget and stopping

Charged to `A4A5_claims` ($25), track A, through the shared ledger. A pilot
of 2 scenarios × 3 models × 1 sample runs first; its measured cost per letter
is projected to 450 plus regenerations and written below before the main run.
If the projection exceeds **$20**, the main run drops to 2 samples and that is
recorded here first. Responses are cached on disk by (model, prompt hash,
sample), so a resumed run pays nothing twice. Rows are written as each letter
completes.

## Outputs

* `results/a5_letters_rows.jsonl`: one row per first draft (scenario, model,
  sample, kind, violations before and after, source, attempts, tokens, cost,
  finish reasons, delivered text).
* `results/a5_letters_eval.json`: the measures above.
* `reports/A5_appeal.md`: the report.
* `tools/letter_review.html`: 30 delivered letters sampled with seed 20261116,
  stratified by model and kind and spread over the wrongful-deduction kinds.

Reproduce: `python scripts/run_a5_letters.py --pilot`, then `--run`, then
`--analyse`.

---

Amendments (dated, with reasons) go below this line.

**Amendment 1, 16 November 2026, after the pilot and before the main run.**
The pilot (2 scenarios × 3 models × 1 sample, $0.33) showed that every first
draft "failed", and on inspection most failures were the lock's own errors on
model prose, which V2's characterisation (on templates) could not see:

1. `CLAUSE_REF` read any word after "clause" as a clause id ("the clause
   that ...", "clause for", "clause relied on"). A clause id must now contain
   a digit or an underscore (4.3, Excl18, room_rent). Cost: an unnumbered
   reference ("clause IV") is not checked.
2. The sheet's own note prints the shortfall not explained by an itemised
   deduction; that figure was not on the allow-list, so a model repeating the
   sheet failed. It is now allowed, labelled.
3. On the claim path the **template itself** failed the lock (A4's reasons
   say "no clause allowing ..."). Templates are never re-checked when served,
   so this was invisible; the analysis now checks all 100 claim-path
   templates (50 scenarios × 2 kinds): 0 fail after the fixes.

V2's characterisation was re-run after the fixes and is unchanged: 0 false
positives on 214 templates; recall per injected fault identical (e.g.
transposed amounts 104/107, invented case numbers 107/107). The pilot rows
are re-scored under the fixed lock by re-running the pilot (first drafts
from cache); the main run starts only after that. Pilot rows are not part of
the 450.

**Amendment 2, 16 November 2026: pilot projection.** Re-run under the fixed
lock, all 6 pilot first drafts pass. Measured cost per letter (no
regeneration): Haiku 5.5 about $0.0018, Sonnet 5.5 about $0.030, Opus 5.5
about $0.065; output tokens per call 1,758 to 4,020 (thinking included), no
call stopped on `max_tokens`. Projected for 450 letters: about $14.70 plus
regenerations, under the $20 line, so the main run keeps **3 samples**.

**Amendment 3, 16 November 2026, after the main run (recorded before the
report).** The run made 450 first drafts; the lock rejected 15 (5 per model).
Reading all 15 in context: **2 are model errors** (both Haiku 5.5: a wrong
discharge date; "clause 13(1)(b)" for rule 13(1)(b)) and **13 are the lock's
own errors** on model prose: a list item ending in "clause" read together
with the next line's number (4); the end of "appears." or "covers." read as
"Rs." (3); the Rules' retrieval date, which the model is shown, not on the
date allow-list (5); a rule reference inside an eligibility finding's own
text, not on the rule allow-list (1). The lock was fixed for those four
patterns (tests first; V2's characterisation re-run: 0/214 false positives,
recall unchanged; 100/100 claim-path templates pass), and the same 450 first
drafts were **re-scored without any new call**: they were recovered from the
response cache with the as-run code's prompts (the as-run lock on them
reproduces all 450 rows' recorded violations exactly). Both numbers are
reported: as run (15/450) and re-scored (2/450). The classification of the 15
is the session's own reading, quoted in full in the report for the owner to
confirm (C7).
