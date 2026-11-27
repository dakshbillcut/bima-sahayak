# A5: the appeal writer, finished

Plan: `AGENT_A_PROMPT_NOV.md` A5; owner's instructions of 16 Nov, section 3.1.
Design of the evaluation: `reports/A5_design.md` (fixed before any paid call,
two dated amendments). Code: `src/bima/appeal/` (`export.py` new; `factsheet.py`,
`letters.py`, `factlock.py` changed), `src/bima/api/appeal.py`,
`web/src/features/appeal/`. Tests: `tests/test_appeal_*.py`,
`tests/test_api_claim_appeal.py`.

Everything evaluated here is **synthetic**: the bills, the people and the
insurers' settlement letters. The policies are real wordings as parsed.

## 1. What a user can now do

1. **My claim → Appeal, typed once.** On "My claim", when the audit finds a
   deduction the policy does not support, **Write the appeal letter** hands the
   confirmed request to the Appeal screen (in memory; nothing stored).
   `POST /api/claim/appeal` builds the fact sheet from that audit: the amount
   payable is the engine's on the user's own policy, the amount paid is the
   settlement letter's, and the disputed deductions are exactly A4's
   `not_supported` items.
2. **Step 1, the insurer; step 2, the Ombudsman,** in the order rule 14(3)(a)
   requires. Step 2 asks for the date the user wrote, the reply, and its date.
   The eligibility result is shown in plain words ("You can take this to the
   Insurance Ombudsman now", "First write to your insurer's grievance cell")
   with every rule, met or not, and its source and retrieval date.
3. **Letter, facts and eligibility side by side.** The letter is editable;
   the fact sheet shows billed, payable, paid, shortfall, the disputed
   deductions (with A4's reason for each) and the conceded ones.
4. **Word and PDF.** `POST /api/appeal/export`. Both written with the standard
   library (the demo installs one package and runs offline; `python-docx` and
   `fpdf2` were the candidates, rejected for that reason, recorded in
   `export.py`). The PDF uses built-in Courier: no ₹ (printed "Rs") and no
   Devanagari; the response says when to use the Word file. An edited letter
   is exported as written and re-checked by the fact lock; its findings come
   back with the file.
5. **Precedents, offered and never inserted.** See section 3.

Checked in a browser against the live offline server: the worked example goes
bill → confirm → letter → confirm → audit → **Write the appeal letter** →
Appeal; step 2 with a rejection dated 25 Sep 2026 reports "eligible, file by
2027-09-25".

## 2. Defects found and fixed on the way

| Defect | Effect | Fix |
|---|---|---|
| The fact sheet stored the **engine's own** deductions as "disputed" | Both letters disputed exactly what the policy allows, in a letter whose payable already took them off | Engine deductions are `deductions_supported` (conceded); `deductions_disputed` holds the insurer's unsupported ones (`8d79aa6`) |
| The V2 demo request sent `room_rate_charged`; the API reads `room_charged_per_day` | The demo letter showed no deduction, payable = gross | Field corrected; the demo letter now shows Rs 48,000 room excess and Rs 53,333.28 proportionate (`3866478`) |
| The regeneration prompt did not include the fact sheet | Each call is single-turn: the model was asked to correct figures against a sheet it could not see | Sheet, eligibility and the closing line are sent again (`3b34e10`) |
| Fact lock: "the clause **that** ..." read as clause "that" | Model prose failed the lock; V2 characterised it on templates only, which never write that | A clause id needs a digit or an underscore (`9b5ecaa`) |
| The sheet's own note printed a figure not on the allow-list | A model repeating the sheet failed | The figure is allowed, labelled (`9b5ecaa`) |
| On the claim path **the template failed its own lock** ("no clause allowing ...") | Invisible: templates are never re-checked when served | Fixed by the clause rule; a test checks template text; all 100 claim-path templates checked: 0 fail (`9b5ecaa`) |
| The claim path's letter said "claim bill" | The internal id leaked | "[claim number]" blank (`cc5aed2`) |

V2's characterisation of the lock was re-run after the lock changed and is
unchanged: **0 false positives on 214 template letters**; recall per injected
fault unchanged (transposed amount 104/107, shifted date 104/107, every other
type 100%).

## 3. Precedents: how they are retrieved (plan step 3)

**Retrieved** by the offline BM25 index over the 1,356 health awards
(`models/bm25`, Track B's B1 artefact), queried with the disputed deductions'
labels and reasons and the diagnosis; top 25 hits; **kept only if decided for
the policyholder (`outcome == "allowed"`) and carrying a case number**; at
most three offered. **Not** B1's dense retriever: it is not among the offline
models, and the demo must run without a GPU.

**Offered, not cited.** B1 measured BM25's relevance on this corpus as weak
(nDCG@10 about 0.35), and on the worked example the top suggestions are
exclusion and waiting-period awards for a proportionate-deduction dispute. A
letter citing an unread award as "comparable" could mislead the person sending
it. So the Appeal screen lists them with their grounds, centre, year and
source page, and the letter cites only those the user ticks
(`precedent_suggestions` in the response; `precedents` in the request). An
award without a real case number is never cited (the fact sheet drops it and
says so).

Award text is not shown on this screen. Where award text is shown (the A3
"Terms to watch" view), it is redacted, names removed (owner's decision).

## 4. The 450-letter evaluation

Design fixed before any paid call (`reports/A5_design.md`, three dated
amendments). 50 scenarios (25 to the insurer, 25 to the Ombudsman, drawn from
122 qualifying A4 claims with seed 20261116, all seven wrongful-deduction
kinds represented) × 3 models × 3 samples, each model at its defaults
(adaptive thinking, default sampling), `max_tokens` 16,000. Charged to
`A4A5_claims`: **$14.92 of $25** (pilot $0.33 included in the ledger).

Reproduce: `python scripts/run_a5_letters.py --run` (resumes from the cache,
pays nothing twice), then `--analyse`. Rows: `results/a5_letters_rows.jsonl`;
first drafts: `results/a5_letters_first_drafts.json`; numbers:
`results/a5_letters_eval.json`.

### 4.1 First drafts rejected by the lock

| Model | As run | Re-scored, fixed lock | $ / letter | Output tokens / call |
|---|---|---|---:|---:|
| Haiku 5.5 | 5 / 150 = 3.3% [1.4%, 7.6%] | **2 / 150 = 1.3% [0.4%, 4.7%]** | 0.0016 | 2,537 |
| Sonnet 5.5 | 5 / 150 = 3.3% [1.4%, 7.6%] | **0 / 150 [0, 2.5%]** | 0.0319 | 2,511 |
| Opus 5.5 | 5 / 150 = 3.3% [1.4%, 7.6%] | **0 / 150 [0, 2.5%]** | 0.0659 | 2,606 |

Wilson 95% intervals. No call stopped on `max_tokens`; no call errored.

**Why two columns.** Reading all 15 as-run rejections in context, 13 were the
lock's own errors on model prose, in four patterns, and 2 were the model's
(design amendment 3). The lock was fixed and the same 450 first drafts were
re-scored with no new call. The 15, verbatim context, are in Part 2 of
`tools/letter_review.html` for the owner to confirm (C7); this classification
is the session's own reading until then.

**Owner's reading (C7, 27 Nov 2026; supersedes the session's): 1 real error,
14 the lock's mistakes.** The owner differs on row 2 (R03): "clause 13(1)(b)
of the Insurance Ombudsman Rules" is the correct provision, so it is a lock
error; the lock now reads that phrase as rule 13(1)(b) (`6763206`). Real
first-draft errors: Haiku 1/150 (the wrong discharge date), Sonnet 0/150,
Opus 0/150. Details: `reports/A5_letter_review.md`.

| # | Model | Flagged | Context (abridged) | Verdict |
|---|---|---|---|---|
| 1 | Haiku | date `2024-09-24` | "discharged on 2024-09-24. [Correction: the fact sheet gives discharge as 2024-08-24 ...]" | **model error** (wrong date) |
| 2 | Haiku | clause `clause 13` | "falls under clause 13(1)(b) of the Insurance Ombudsman Rules" | **model error** (a rule called a clause) |
| 3-6 | Sonnet 1, Opus 3 | clause `clause\n2` | "... including the co-payment clause / 2. Hospital bill ..." | lock: list item joined to next line's number |
| 7-9 | Haiku 1, Sonnet 1, Opus 1 | amount `rs.\n3`, `rs.\n\n4.2` | "... where it appear**s.** / 3. Send me ..." | lock: end of a word read as "Rs." |
| 10-14 | Haiku 2, Sonnet 2, Opus 1 | date `2026-10-22` | "The source record carries a retrieval date of 2026-10-22, which is later than [the filing deadline]" | lock: the Rules' retrieval date is in the model's input but was not allowed |
| 15 | Sonnet | rule `4(1)(h)` | "taken in an individual capacity (rule 3; rule 4(1)(h))" | lock: the rule is in the eligibility finding's own text |

By fault type (re-scored): amount 0, date 1, clause 1, rule 0, case number 0,
all models together. **Wrong-rule rate: 0/450** re-scored (1/450 as run, a
lock error). No model invented a case number or an amount.

### 4.2 After the lock

| | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---:|---:|---:|
| Delivered as the model's first draft | 145 | 145 | 145 |
| Delivered after one regeneration | 4 | 5 | 5 |
| Template sent instead (both drafts failed) | 1 | 0 | 0 |
| Violations in delivered letters, re-checked independently | **0** | **0** | **0** |
| Figures in delivered letters / traced to the fact sheet | 3,571 / 3,571 | 4,371 / 4,371 | 4,221 / 4,221 |
| All three samples pass first time | 45/50 | 45/50 | 47/50 |
| Ombudsman letters missing a rule 14(2) item | 0/75 | 0/75 | 0/75 |

The one template fallback (Haiku) was a lock error (pattern 7-9), so the
fixed lock would have delivered the model's letter.

**Every one of the 450 delivered letters re-checks clean, and every one of
the 12,163 figures in them is on the fact sheet's allow-list.** The lock's
own false-positive rate on the claim path's 100 templates is 0, and V2's
characterisation after the fixes is unchanged (0/214 on templates; recall
per injected fault 97-100%).

### 4.3 Which model the feature ships with

**The product ships the template**, offline and by default: correct by
construction, free, and what the laptop demo serves. Asked for a model, the
cheapest that passed is **Haiku 5.5**: 2/150 real errors in first drafts,
both caught by the lock and fixed on regeneration, at $0.0016 a letter, 20
to 40 times cheaper than Sonnet or Opus. Its drafts carry fewer figures (3,571
against 4,221 to 4,371): shorter letters, not missing facts (0/75 Ombudsman
letters miss a required item).

**Wired (L8(a), 27 Nov 2026):** `bima.appeal.live.LetterClient`, used when the
request sets `use_model`, the server runs online and an Anthropic key is set;
ledgered (`A4A5_claims`, track A), cached, template on any failure. Offline
and by default the template is served. The model was chosen by a
pre-registered check (`reports/A5_live_prereg.md`) after the C7 fixes:
**Haiku 5.5 passes** on 46 letters (46/46 delivered as its own, 0 fabricated
first drafts, 0 C7 faults, $0.0016 a letter); `reports/A5_live_letters.md`.
(Superseded: "Not wired, and an open choice for the owner"; the owner's
decision L8(a) settled it.)
The drafter's `max_tokens` was raised to the evaluated 16,000 (`b0ec564`); at
the old 2,000 a model letter would have been cut off.

### 4.4 What the lock cannot see

Right numbers with the wrong argument. 30 delivered letters (5 per model ×
kind, spread over the wrongful-deduction kinds) are in
`tools/letter_review.html` Part 1 for the owner to read (about 90 minutes),
with model identities in `tools/letter_review_key.json`, not on the page.

**Read by the owner (C7, 27 Nov 2026): 16 of 30 fine, 8 wrong argument, 6
wrong fact** (Haiku 3/2/5, Sonnet 7/2/1, Opus 6/4/0 fine/argument/fact). Two
faults recur: the 10% co-pay share of a disputed amount called "unexplained"
(8), and the product's engine figure called the insurer's (6). Both are fixed
(fact sheet, prompt, and a deterministic check, `bima.appeal.argument`); 27
of the 30 regenerated (3 scenarios are now repudiated on Excl02) show neither
fault in first drafts or delivered letters, by the deterministic check only.
`reports/A5_letter_review.md`, `reports/A5_live_letters.md`.

## 5. Not done, and why

* ~~The owner's reading of the 30 letters and the 15 rejections (C7).~~ Done 27 Nov.
* ~~A live model client in the product (section 4.3).~~ Done 27 Nov (L8(a)).
* A person's reading of the 27 regenerated letters (checked deterministically only).
* Two wrong facts the fixes do not target (L16 "total deducted"; L20 an
  arithmetic slip) are not covered by a deterministic check beyond the
  relabelled "total deducted".
* Real disputes: every scenario is synthetic.
* The insurer's claim number is not read from the settlement letter; the
  letter leaves "[claim number]" for the user.
