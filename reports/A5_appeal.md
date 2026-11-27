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
   `export.py`). ~~The PDF uses built-in Courier: no ₹ (printed "Rs") and no
   Devanagari; the response says when to use the Word file.~~ Superseded
   27 Nov (section 6.1): the PDF embeds Noto Sans and Noto Sans Devanagari
   and prints both; Courier is the fallback without `uharfbuzz`. An edited
   letter is exported as written and re-checked by the fact lock; its
   findings come back with the file.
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
* ~~The insurer's claim number is not read from the settlement letter; the
  letter leaves "[claim number]" for the user.~~ Done 27 Nov (section 6.2);
  the blank remains only when the letter has no labelled claim number and
  the user types none.

## 6. Along the way (lead prompt 2.6, 27-28 Nov)

Branch `lead/appeal-ui`. Everything below is synthetic where it touches a
claim; the policies are real wordings as parsed.

### 6.1 The PDF prints ₹ and Devanagari

`bima.appeal.pdftext` writes the letter with two embedded fonts, **Noto Sans**
(Latin, punctuation, ₹; subset to 27,808 bytes) and **Noto Sans Devanagari**
(subset to 160,992 bytes, every OpenType layout feature kept). Both SIL OFL
1.1, pinned to `notofonts/notofonts.github.io` commit `92d2ea74`, rebuilt by
`scripts/build_pdf_fonts.py` from hash-checked originals; hashes in
`src/bima/appeal/fonts/fonts.json`, licence and fetch log in
`docs/INVENTORY.md`. Hindi is shaped by HarfBuzz (`uharfbuzz` 0.57.0, one
wheel, added to `requirements-demo.txt`): the vowel sign of शि is drawn first,
क्ष is one conjunct glyph, marks sit on their base. Each (glyph, text) pair
gets its own character code, so copying text out of the PDF gives back what
was written, with no reliance on `/ActualText` (which MuPDF repeats a mark of;
found while testing, `फ़े` came out `फ़ेे`). Courier stays as the fallback when
`uharfbuzz` is missing, and `/api/appeal/export` says which font it used
(`pdf_font`).

Checked (`tests/test_appeal_pdf_unicode.py`, 16 tests): a 13-line Hindi
letter with ₹ extracts **exactly** with PyMuPDF and with all whitespace
ignored with pypdf (pypdf adds spaces at some cluster edges); no glyph is
`.notdef`; the Hindi line puts ink on the page; ₹ reads back with both
readers; the PDF is byte-for-byte reproducible; a character in neither font
(CJK) is listed and printed as U+FFFD, never dropped. The worked example's
letter is **21,908 bytes** (Latin font only); with a Hindi line added by the
user, **89,483 bytes** (both fonts).

### 6.2 The claim number from the settlement letter

`bima.claims.settlement.read_claim_number`, deterministic: a value counts
only when it follows a claim label (Claim No / Number / ID / Ref / Control
No / Intimation No, CCN) and contains a digit; policy, IPD, UHID and AL
numbers have their own labels and never match. Two different values are
`ambiguous` (the user chooses); none is `not found`, shown as "not found"
with a box to type it on the claim screen and the Appeal screen. The
confirmed or typed value replaces the letter's `[claim number]` blank; it
moves no rupee figure (test).

Scored by `scripts/eval_claim_number.py` (`results/a5_claim_number_eval.json`):
347 synthetic letters (the 172 non-repudiated A4 evaluation letters with
their number, the same 172 with the line removed, the demo letter and the
test suite's two). **TP 174, FP 0, FN 0: precision 1.000, recall 1.000,
F1 1.000** (micro; one class), bootstrap 95% [1.000, 1.000] over letters
(1,000 resamples; a perfect score has no spread), Wilson 95% for P and R
[0.978, 1.000]; false reads on letters without a number 0/173 [0, 0.022].
One generator's format: the label variants are covered by unit tests only.

### 6.3 Model estimates beside the letter: win chance and entailment

`model_estimates` in the letter response (`bima.appeal.estimates`), on the
screen as a card titled **"Model estimates: not a decision"**. Computed after
the letter, from the fact sheet, and never passed back: the tests run the
same request with the models off, at p = 0.99 and at p = 0.01, and the fact
sheet and letter are identical (`tests/test_appeal_estimates.py`). Three parts:

1. **Past awards on the same ground (observed, not a model):** the share of
   decided health complaints mentioning the ground that went to the
   policyholder, with Wilson intervals (B6 evidence, HEADLINE N-B6-3). Worked
   example (room-rent proportionate): **4 of 6, 67% [30%, 90%]**, flagged as
   few; all decided health complaints 48.9% of 2,344.
2. **Win chance (B2 outcome model):** calibrated `p_allowed` from the
   disputed deductions' labels (only the labels: the sheet's explanations made
   the ground rules read "non-payable items" into "exempt: consumables"), the
   insurer in the model's own spelling when it is one of its 16, the year as
   unknown (it learnt from 2004-2014 awards), and the sum insured. Shown with
   its measured performance (grouped 5-fold CV accuracy 0.80 calibrated,
   ECE 0.092, Brier 0.152, n 2,170 from 19 books, effective n about 111;
   HEADLINE B2-dup, B2-2, B2-5), its caveats (time split no better than the
   majority, N-B8-1; the 0.8-0.9 band right half the time uncalibrated, B2-7;
   rule-made outcomes) and a **sensitivity** list: the same model with one
   non-merits input changed. Worked example: **0.318**; 0.263 told the year
   is 2026; 0.318 without the sum insured; 0.476 with the same text written
   out eight times. That fragility is the main finding about this feature,
   and the screen shows it rather than a bare percentage.
3. **What the entailment model reads in each offered precedent (A3 model):**
   for each of the up to three awards offered, and each ground of the
   dispute the model knows, ENTAILED ("the Ombudsman upheld the insurer on
   this ground"), CONTRADICTED ("relied on and rejected") or NOT_MENTIONED,
   with its confidence. The laptop has no award text (the BM25 index keeps
   citation fields only), so `scripts/build_precedent_entailment.py` ran the
   shipped model once over every offerable award (460: decided for the
   policyholder, with a case number) and the 13 health ground hypotheses,
   cutting each premise as A3 does; only labels and probabilities are
   committed (`data/precedents/entailment.json`). Agreement with the
   `/api/entailment` code path on the first 24 pairs: **24/24** (same label, confidence within 0.001).
   458 of the 460 read (2 skipped: text missing, fused or too short after
   the cut), 5,954 pairs, 2,031 s on CPU. Shown with
   measured performance (clean-test macro-F1 0.68, full test 0.82 with 212 of
   353 premises shared with training; per class 0.72 / 0.81 / 0.93; HEADLINE
   A3-d) and caveats (rule-made labels, C5 dropped). **338 of the 458 awards
   read were in the model's training split** (59 dev, 23 test, 38 in no A3
   split); the screen marks each such award: its reading is what the model
   learnt, not a test of it.

   **What it shows about BM25's picks.** On the room-rent proportionate
   ground, the model reads 457 of the 458 offerable awards as NOT_MENTIONED
   and one as CONTRADICTED (a training-split award); on non-payable items,
   456 and 2. On the worked example, all three awards BM25 offers
   (OIC/1/131, 11-008-0182, 11-002-0295-10, all in the training split) are
   read as not dealing with proportionate deduction (confidence 0.87 to
   0.99). That agrees with section 3 (BM25 offers exclusion and waiting-period
   awards for a proportionate-deduction dispute) and is the honest message
   to the user: the offered awards are not comparable on their ground. The
   readings are shown, not used to re-rank; using them to choose what is
   offered would be a product decision for the owner, and the corpus has
   almost no allowed award on these grounds to offer.

### 6.4 Precedents: BM25 is the decision

The dense retriever (BGE-M3, `src/bima/models/retrieval.py` `run_dense`) is
measured: on B1's 200 queries nDCG@10 **0.459** [0.426, 0.492] against BM25
**0.350** [0.320, 0.379] (random 0.287; RRF 0.435; `results/phase2_tables.json`
B1, HEADLINE B1-1 to B1-4; the dense - BM25 difference itself was not tested
as a pair, but the intervals do not overlap). It is **not wired**, and BM25
stays, because:

* there is no offline dense artefact: no embedding index of the 1,356 awards
  and no shipped encoder. Wiring it means shipping BGE-M3 (568M parameters;
  4.3 GB in this machine's cache) to an 8 GB laptop with no GPU, against
  421.7 MB for all three current models (PAPER_FACTS 17);
* its advantage is measured against a relevance proxy no person checked
  (regex ground-set Jaccard, C8 dropped; PAPER_FACTS Q4), on 200 queries from
  4 documents (intervals too narrow, PAPER_FACTS 18.6), with award premises
  as queries, not the product's query (the disputed deductions' labels and
  reasons). Neither retriever has been measured on the product's query;
* precedents are offered, never cited unless ticked, and each now carries
  the entailment model's reading of whether it deals with the user's ground,
  which is a second filter on BM25's weak ranking.

What would change it: a person-judged relevance set on product-style queries
(C8), or a small encoder whose index and weights fit the laptop budget.

### 6.5 F1 for the fact lock (owner, 27 Nov)

`scripts/eval_factlock.py` now reports detection P/R/F1 from counts (unit
a letter; TP/FN on the 107 letters per fault type, FP = clean template
letters with any violation, 0 of 214, shared by every type; 1,000-resample
bootstrap): **micro F1 0.997 [0.994, 0.999]** (TP 895, FP 0, FN 6; P 1.000,
R 0.993), **macro 0.997 [0.994, 0.999]** over 9 fault types, all with at
least 5 positives. Per type: transposed amount 0.986 [0.971, 1.000] and
shifted date 0.986 [0.966, 1.000] (3 misses each, all collisions with
another permitted value); the other seven 1.000. Recall and false positives
are identical to the stored run (re-run, no API).

### 6.6 Reproduce

    python scripts/build_pdf_fonts.py --src <originals>   # fonts (fontTools, build time only)
    python scripts/eval_claim_number.py                    # 6.2
    python scripts/build_precedent_entailment.py           # 6.3 readings (CPU, about 40 min)
    python scripts/eval_factlock.py --letters 120          # 6.5
    python -m pytest tests/test_appeal_pdf_unicode.py tests/test_claim_number.py \
        tests/test_eval_claim_number.py tests/test_appeal_estimates.py tests/test_factlock_f1.py
