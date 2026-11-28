# Paper facts

Everything the paper rewrite needs that the reader cannot see in the
repository, one section per item of BUILD_PLAN §9, then the five questions.
Every fact names its source file. **"Not recorded"** means no file on disk
holds it; nothing here is reconstructed from memory. Compiled 14 October 2026
from the repository at `main` (`ae36eb1` and later), by reading files and
re-running analyses that need no API calls.

**Refreshed 28 November 2026** (lead, B10 records refresh, on `7afcaec`): the
November facts are in sections 20 to 22 (Track B and the lead's streams) and
20c (Track A's product evaluations); October statements that November work
replaced are marked superseded in place, with the reason. The numbers
themselves live in `reports/HEADLINE_NUMBERS.md` (row ids cited). Voice adaptation
was merged on 28 Nov (HEADLINE N-V-1 to N-V-6, `reports/A1_voice_adapt.md`); the A1
step-5 evaluations were merged on 28 Nov (HEADLINE N-A1-1 to N-A1-15, `reports/A1_advisor.md`
§3); the v2 test is N-A1-16 to N-A1-20 (§6.5) and the v3 test N-A1-21 to N-A1-27 (§6.7).

Three findings from this compilation change what the paper can claim. They
are listed first, with full detail in the items below.

1. **The A3 health test set overlaps its training set** (item 3). 212 of the
   353 test examples (60 of 99 awards) have a premise that is also in train,
   because one Ombudsman book was in the corpus twice under different filename
   casing. On the 141 clean examples, fine-tuned encoders still beat Gemini
   prompting, but **none beats Claude Haiku prompting** with an interval
   clear of zero. `results/a3_leakage_audit.json`. *Superseded for the paper's
   A3 health claim (13 and 27 Nov):* the split was rebuilt twice (v2 by source
   book, then v3 with five test books and a near-duplicate check); on v3 the
   best prompted arm (3-shot Opus 5.5, 0.793) beats every fine-tuned encoder
   after BH (HEADLINE N-A3-8, N-A3-9).
2. **B4 is reported as detection** (owner's decision, 14 Oct; Q2). The
   deterministic gate flags **38 of 53** wrong Claude drafts (71.7%
   [58.4, 82.0]) and **42 of 48** wrong Gemini drafts (87.5% [75.3, 94.1]),
   and **0 of 99** right drafts (`results/b4_gate_detection.json`). The
   +38/+42 points are an **oracle-repair upper bound**: a flagged draft was
   replaced by the engine's answer, which is also the ground truth, so they
   are not a repair a real system could make without the engine.
3. **Every LLM experiment ran on one nested sequence of synthetic claims**
   (item 5): A1's 12 ⊂ B4's 26 ⊂ B4's 100 ⊂ A1's 150 ⊂ the gate study's 200,
   all from seed 11, with no held-out tuning set.

---

## Data

### 1. Sources: documents, dates, insurers, collection date

"Collected" is the file modification time on the lab PC (no download log
records a timestamp: every `_download_log.jsonl` has only url, path, sha256,
bytes, source, content_type, is_pdf, error). Wayback capture dates are when
the archive saw the document, not when this project fetched it.

| Source | Documents | Date range of content | Insurers | Collected | File |
|---|---|---|---|---|---|
| Ombudsman award books (`data/raw/cio_books/`) | 123 PDFs (122 distinct by sha256); URL list 142 → 123 after dedup | 2003–2017 | many (see award counts) | 3 Sep 2026 | `data/manifests/cio_books_dedup.csv` |
| Ombudsman month-wise releases (`data/raw/cio_awards/`) | 346 PDFs: 238 month-wise bundles (Apr 2018–May 2023, 62 months) **plus 108 book PDFs, 70 of them byte-identical to files in `cio_books/`** | 2018–2023 | many | 3 Sep 2026 | `data/raw/cio_awards/_download_log.jsonl` |
| Parsed awards, `awards.jsonl` | 9,832 rows, **7,203 distinct ids**, 121 source documents | 2003–2017 (8,408 rows dated) | 19 named + unnormalised (2,845 distinct) | rewritten 17 Sep 2026 (outcome reclassification) | `data/processed/awards.jsonl` |
| Parsed awards, `awards_recent.jsonl` | 8,612 rows, 8,612 distinct, 195 source documents | 2015-09 to 2023 (3,529 dated; 5,083 undated) | 21 named + unnormalised (6,104) | 24 Sep 2026 | `data/processed/awards_recent.jsonl` |
| e-Jagriti consumer judgments | 1,242 cases, 1,242 PDFs, **30 commissions** (54 searched) | filed 2004–2026, disposed Jan 2025–Sep 2026 | 23 searched; largest New India 193, United India 192 | 16 Sep 2026 | `data/processed/ejagriti_cases.jsonl` |
| CIS | 251 PDFs of 269 rows; 210 distinct; classified health 77, uncertain 56, not health 118 | — | National 96, Tata AIG 76, United India 55, Bajaj 17, New India 4, Aditya Birla 3 | 3 Sep 2026 | `data/manifests/cis_classified.csv` |
| General-line wordings | 402 PDFs of 419 rows; 322 distinct; 93 health by content | — | Tata AIG 188, National 147, United India 56, Reliance 15, Bajaj 9, others 4 | 16 Sep 2026 | `data/manifests/wordings_manifest.csv` |
| Health policy documents (V1 step 1 input) | manifest 223 rows (124 wordings, 99 CIS); on disk 214 PDFs, **205 distinct**; 3 of the "Aditya Birla Health" files are ABSLI **life** contracts | — | Star 65, Care 57, Niva Bupa 36, Oriental 27, Aditya Birla Health 25, Manipal Cigna 4 | 17 Sep 2026 | `data/manifests/health_policy_docs.csv` |
| Life policy documents | 2,525 PDFs; 2,195 distinct; 2,190 judged contracts (≥ 5 of 10 contract clauses) of 2,428 checked | Wayback captures 2008–2026 | 21 insurers | 17 Sep 2026 | `data/processed/life_corpus_verified.csv` |
| Specimen policy schedules | 352 PDFs of 358 rows; 286 distinct; all life insurers | captures 2012–2025 | Reliance Nippon 184, Future Generali 90, ICICI Pru 56, others | 17 Sep 2026 | `data/manifests/policy_schedules.csv` |
| Wayback document index | 44,474 rows, 25 insurers | captures 2003–2026 | — | — | `data/manifests/insurer_docs_wayback.csv` |
| CGHS rate lists | 4 CSVs, but **two are the same PDF** (Delhi NCR and Delhi NCR 2014 are byte-identical): 3 distinct tables | 2014, 2020 | — | 16 Sep 2026 | `data/reference/cghs__*.csv` |
| PMJAY HBP 2.0 / National Master | 1,594 / 960 codes | — | — | 16 Sep 2026 | `data/reference/pmjay__*.csv` |
| IRDAI non-payable items / standard exclusions | 145 / 18, hand-transcribed; **every row `verified=False`** | circular IRDAI/HLT/REG/CIR/193/07/2020 | — | 3 Sep 2026 | `data/reference/irdai_*.csv` |
| ContractNLI | 10,319 examples (7,191 / 1,037 / 2,091) | — | — | 3 Sep 2026 | `data/processed/contractnli/` |

**Awards, combined distinct (15,814):**

| | awards.jsonl distinct (7,203) | awards_recent (8,612) | combined |
|---|---|---|---|
| Health | 3,525 | 113 (all from one PDF, April 2021) | 3,638 |
| Life | 3,308 | 8,249 | **11,556** (not 11,557: one id is in both files) |
| Other (misc, fire, motor, unknown) | 370 | 250 | 620 |

By outcome (combined distinct): dismissed 5,146; unknown 6,532; allowed
3,167; partially allowed 728; settled 240; withdrawn 1. Health in
`awards.jsonl`: dismissed 1,301, allowed 1,161, unknown 855, partially
allowed 125, settled 82, withdrawn 1.

By year (distinct; `awards.jsonl` + recent): 2003 82 · 2004 114 · 2005 302 ·
2006 676 · 2007 875 · 2008 501 · 2009 628 · 2010 635 · 2011 313 · 2012 555 ·
2013 661 · 2014 337 · 2015 324 · 2016 106 · 2017 5 · 2018 51 · 2019 1,661 ·
2020 494 · 2021 780 · 2022 497 · 2023 43 · undated 6,172 · 2 parse errors.

By insurer (combined distinct, as normalised): unnormalised 8,949 · LIC
2,702 · Reliance 764 · New India 755 · National 564 · United India 543 ·
Bajaj 423 · Oriental 368 · Future Generali 287 · Star 74 · Royal Sundaram 65 ·
Aditya Birla Health 60 · Tata AIG 57 · ICICI Lombard 55 · Care 52 · HDFC ERGO
30 · ManipalCigna 18 · Cholamandalam 17 · IFFCO 13 · Universal Sompo 8 ·
Niva Bupa 8 · SBI General 2. Private life insurers (HDFC Life, ICICI Pru,
SBI Life…) are not normalised and fall under "unnormalised", which is 71% of
the recent corpus.

Source: `scripts/corpus_counts.py` → `results/corpus_counts.json` (rows,
distinct ids, distinct texts and source documents, by line, outcome, year and
insurer).

### 2. Every deduplication step

| # | Step | Code | Rows before → after | Source |
|---|---|---|---|---|
| D1 | Book URLs, case-insensitive | `scripts/dedupe_books.py` | 142 → 123 URLs | manifests |
| D2 | CDX: best capture per URL | `src/bima/acquisition/cdx.py` | 659 → 437 rows | `cdx_raw.jsonl`, `cio_manifest.csv` |
| D3 | e-Jagriti: skip a case number already seen | `scripts/harvest_ejagriti.py` | removed count **not recorded**; output 1,242 distinct | `ejagriti_cases.jsonl` |
| D4 | Wayback harvest: first capture per URL; drop corrupt rows | `scripts/harvest_insurer_docs_wayback.py` | removed count **not recorded** (a CSV round-trip bug once shrank 44,162 → 28,308, bug 9) | manifests |
| D5 | Award parser: merge case headers < 400 chars apart | `src/bima/parsing/award_parser.py` | **not recorded** | — |
| D6 | Life entailment: one example set per award id (bug 18 fix) | `src/bima/eval/entailment.py` | 5,930 life rows → 3,308 awards; dataset 3,450/38/738 → 1,870/29/415 | `reports/08` §3 |
| D7 | Negative sampler without repeats (bug 19 fix) | same | included in D6 (738 test rows held 294 distinct) | `reports/08` §3 |
| D8 | Within-split identical-row check (reports, does not remove) | `scripts/build_life_entailment.py` | 7 identical train rows remain | `a3_life_entailment/manifest.json` |
| D9 | Shipped BM25 index: exact-text duplicates dropped | `scripts/build_demo_models.py bm25` | 1,516 → 1,356 health awards | `models/build_records/bm25.json` |
| — | **`awards.jsonl` itself: no deduplication** | `scripts/build_award_db.py` | 2,629 duplicate rows remain (2,622 life + 7 fire) | — |

**The cause of the duplicate rows is not what `reports/08` says.** The report
says the source bundle "printed the award twice". In fact
`build_award_db.py` parses both `cio_books/` and `cio_awards/`, and 69 books
are in both folders under the same filename; the award id hashes the
filename, case number and position, so each copy gets the same id. All 2,629
duplicate rows come from the 53 documents that exist in both folders.

**A second duplicate escaped id-based deduplication.** D1 removed
`GIC/mediclaim/Mediclaim-Book14.pdf` as a casing variant of
`MediClaim-Book14.pdf`, but the same bytes came back through `cio_awards/`.
Different casing means different ids, so 167 health awards are duplicated
under two ids each. By whitespace-normalised text, `awards.jsonl` has 6,770
distinct awards (433 redundant ids) and `awards_recent.jsonl` 8,538 (74
redundant); combined 15,307 distinct texts against 15,814 distinct ids
(`results/corpus_counts.json`). A byte-exact comparison finds fewer (6,932 and
8,577), so some duplicates differ only in spacing. Consequences
for A3 and B2 are in item 3.

**Deduplicated on 14 Oct (owner's decision), D4.** `scripts/dedupe_awards.py`
keeps one record per whitespace- and case-normalised `full_text`:
**15,305 distinct awards** (6,767 + 8,538; health 3,254, life 11,441, other
610), down from 18,444 rows. 3,139 rows were dropped: 2,629 repeated rows and
510 copies under another id, every such group sharing one case number. The
originals are kept as `*.with_duplicates.jsonl`, and each dropped id is mapped
to the id kept (`data/processed/award_duplicates.jsonl`;
`results/award_dedup.json`). The 15,305 differs from the 15,307 above because
case is also normalised here. Everything built after 14 Oct reads the
deduplicated corpus; earlier results keep their old n and say so.

### 3. Splits per experiment, and whether any test split was used for tuning

| Experiment | Unit | Split | How | Test used for tuning? |
|---|---|---|---|---|
| A1 | synthetic claim | none: every claim is test; n = 12, then 150 | — | no dev set exists; prompts and token limits were adjusted after inspecting outputs on claims 1–12, which are inside the 150 (item 5) |
| A2 | CIS | none (77) | — | no labels exist |
| **A3 health** | entailment example | train 2,812 (841 awards, 15 docs) / dev 254 (73 awards, 2 docs) / test 353 (99 awards, 3 docs) | by source document (sha1 of name) | no tuning (fixed defaults, dev unused, 3-shot examples from train; `reports/01`). **But the test document `Mediclaim-Book14.pdf` is a copy of the train document `MediClaim-Book14.pdf`.** |
| A3 life | entailment example | 1,870 / 29 / 415 (597 / 9 / 134 awards; 36 / 4 / 6 docs) | same rule | no tuning; **no overlap** (checked: 0 test premises in train, no casing collisions) |
| B1 | query | 200 queries from 4 held-out docs (MediClaim Books 10–13); corpus 1,236 docs | first ⅕ of sorted doc names | relevance is a regex proxy; not affected by the duplicate (0 query premises in the corpus) |
| B2 | award | 2,308 examples, 20 "documents" (**19 distinct PDFs**), grouped 5-fold; calibration slice inside each training fold | `GroupKFold` on source_doc | calibrator never sees the test fold (`reports/01` §1.1). **But the two Book14 copies sit in folds 3 and 4** |
| B4 | synthetic claim | none; n = 26, then 100 | — | as A1 |
| Gate study | synthetic claim | 200 (176 payable) | — | the exempt-head change to D_hi and the rewritten MR2/MR8 were developed on these same 200 claims (`reports/03` §2.1, §4.1) |
| Contamination | award | guided completion 120 → 115/82, then 200; recency 80/side then 160/side | random, seed 20260924 | — |
| A1 voice adaptation | clip | train 2,867 synthetic clips (1,899 sentences, 34 voices) / dev 210 synthetic clips (210 held-out sentences, 8 held-out voices) / **test: the 30 real clips** | sentences 10% per group, seed 0; voices by name; 49 sentences too close to a test script excluded before synthesis (hash `data/manifests/voice_adapt_sentences.sha256`) | no: checkpoint chosen on synthetic dev; test decoded once. Training text written knowing the test topics (`docs/VOICE_ADAPT.md` §2) |
| A1 advisor step 5 (28 Nov) | synthetic profile, scripted dialogue, written question | none: all test. 100 profiles (seed 20261127, `17a81f6`); 50 dialogues (25 en, 25 hi/Hinglish) and 350 explainer questions (200 field, 50 Hindi, 50 scenario, 50 unanswerable; seed 20261128), both `1315fbc` | hand-written dialogues; questions stratified by field over the 110 candidates, gold = the parse's figure | no tuning; sets hashed and committed before the pre-registration (`3f300f9`) and before any run. After the first run: two checker bug fixes (`6d27f4b`) and labelled post hoc variants (`75eb42a`, `7fc2840`); the decision uses the pre-registered rules. Written by the agent that ran them (`reports/A1_eval_prereg.md` §6) |
| A1 advisor v2 (28 Nov, after the step-5 fixes) | scripted dialogue, written question | none: all test. 50 new dialogues (25 en, 25 hi/Hinglish; items sha256 `479211d1…0584`) and 350 new questions (seed 20261129; `9ac3ca7c…9649`), committed with `reports/A1_v2_prereg.md` (`6ec0891`) before any v2 call | hand-written dialogues; questions as step 5 with new wordings, unused (policy, field) pairs first (76 of 250 still shared) | the step-5 sets became development data (the prompt, lock and routing fixes were made after reading them); a 10-dialogue pilot on step-5 dialogues before the test; one gold error (v2en05) reported post hoc beside the decision |
| A1 advisor v3 (28 Nov, after the sex fill and the scenario route) | generated dialogue, written question | none: all test. 50 generated dialogues (seed 20261130; 25 en, 25 hi/Hinglish; 199 turns, 184 scored slots, 105 members; items sha256 `1a3c1d72…a798`) and 500 questions (200 field, 50 Hindi, 50 core scenario, 50 unanswerable, 150 extra scenario of which 75 complete with the engine's figures; `67a5f4af…0a8f`), committed with `reports/A1_v3_prereg.md` (`f70b33c`) before any v3 call; amendment A (`48f892a`, complete typed scenarios may be answered with the engine's figures) also before any call | dialogues drawn by a seeded generator (truth = its structured input); questions as v2 with new wordings; no exact or near duplicate (`difflib` ≥ 0.85) of step 5 or v2; 190 of 250 field/Hindi items reuse a (policy, field) pair | built by an agent that had not read the fix branches; v2 became development data for the fixes. Field + Hindi accuracy fell for the template as well as the model (HEADLINE N-A1-23), so a post hoc audit of the v3 field items is pending (`reports/A1_advisor.md` 6.8) |

**The A3 health leak, measured** (`scripts/audit_a3_leakage.py`,
`results/a3_leakage_audit.json`; every arm re-scored from its stored
predictions, no retraining; award-clustered bootstrap, 10,000 resamples):

| Arm | Reported (353) | On the 212 leaked | **On the 141 clean** [95% CI] |
|---|---|---|---|
| ModernBERT-large | 0.839 | 0.897 | **0.755** [0.672, 0.824] |
| InLegalBERT + ContractNLI | 0.828 | 0.897 | **0.727** [0.656, 0.788] |
| InLegalBERT | 0.794 | 0.878 | **0.668** [0.594, 0.737] |
| bert-base-uncased | 0.774 | 0.824 | **0.702** [0.620, 0.780] |
| legal-bert-base | 0.773 | 0.842 | **0.675** [0.587, 0.759] |
| zero-shot @ Claude Haiku | 0.670 | 0.640 | **0.705** [0.601, 0.801] |
| 3-shot @ Claude Haiku | 0.683 | 0.686 | **0.669** [0.557, 0.781] |
| zero-shot @ Gemini Flash-Lite | 0.608 | 0.637 | **0.565** [0.469, 0.659] |
| 3-shot @ Gemini Flash-Lite | 0.557 | 0.592 | **0.498** [0.420, 0.574] |

On the clean examples: every encoder minus every Claude arm has an interval
that includes zero (10 of 10); encoders minus Gemini arms exclude zero on 9 of
10; InLegalBERT + ContractNLI − InLegalBERT is **+0.059 [+0.009, +0.109]**
(the ContractNLI step helps here, where on the full set it was not
significant after correction); no other within-ladder difference excludes
zero. The clean set is 141 examples, 39 awards, 2 documents: small, and
different documents from the leaked ones, so part of the drop may be
document difficulty rather than leakage alone.

**B2:** both LightGBM arms are 99.6–100% accurate on the 276 duplicated
examples (each fold that tested one copy had trained on the other).
Excluding them, LightGBM + TF-IDF goes 0.848 → 0.827 and LightGBM 0.834 →
0.812 (point estimates, `runs/b2/predictions.json`). The ordering and the
calibration finding are unchanged. A deduplicated grouped 5-fold re-run of
LightGBM (metadata): accuracy 0.819 raw (`models/build_records/outcome.json`).

**A3 health files cannot be regenerated by current code:** `entailment.build()`
on today's `awards.jsonl` gives 2,985/259/392 examples; on `awards.jsonl.bak`
2,816/254/353; only about half the example ids match the files on disk.

### 4. Annotation

**No human annotation was done** (14 Oct; *superseded for the hand checks by
the 18, 26 and 27 Nov entries below: C1, C2, C3, C4 and C7 are done by hand by
the two authors; the corpus-level labels in this table are still made by
script*). `data/gold/` and `data/interim/` were empty; no label files existed;
no agreement figure existed. Every label is produced by a script:

| Labels | Count | Produced by |
|---|---|---|
| Award outcome | 9,832 + 8,612 | regex rules, `award_parser.classify_outcome` (re-applied by `scripts/reclassify_outcomes.py`) |
| Denial grounds | all awards | regex, `classify_grounds` |
| A3 labels | 3,419 health, 2,314 life | script: ENTAILED from "dismissed", CONTRADICTED from "allowed", NOT_MENTIONED sampled from grounds not pleaded (`src/bima/eval/entailment.py`) |
| B1 relevance | — | Jaccard over regex grounds |
| CIS health / not health | 251 | keyword script `fetch_and_classify_cis.py` |
| Life "is contract" | 2,428 | `verify_life_corpus.py`, ≥ 5 of 10 contract clauses |
| A1 / B4 / gate truth | — | the claims engine |

`docs/ANNOTATION_GUIDELINE.md` (v1.0) is for hospital bills, which the
project never obtained; the Label Studio config it pairs with
(`configs/label_studio/bill_annotation.xml`) references a
`scripts/rasterise_bills.py` that does not exist. The one human-in-the-loop
trace: 11 awards whose outcome label changed on reclassification were "each
read individually" (`docs/STATUS_REPORT.md` §2); who read them is not
recorded.

**18 Nov update.** The first human-reviewed annotation is R6 (section 21):
two LLM annotators on 25 policy wordings, the owner reviewing every
disagreement and 20 agreed cells (*pending on 18 Nov; done 27 Nov*, section
22, HEADLINE N-R6-6b to N-R6-10). Of the eight human checks planned
(C1 to C8), the owner kept C1, C2, C3, C4 and C7 and dropped C5 (A3 labels),
C6 (detector re-check) and C8 (B1 relevance); see section 18, items 12 to 14.

~~**25 Nov, owner's statement for the record:** every answer in the hand checks (C1, C2, C3, C4, C7) is entered by the owner (Daksh) himself, without a model, in one page (https://claude.ai/artifact/B6GQvc1JQTX7LXVxfu8hCJ, `tools/handchecks/`); the owner does all five alone, so C3 and C4 have a single annotator and no between-person agreement.~~ **Superseded 26 Nov 2026 by the owner's statement L2** (lead prompt): "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." The record is the page "Bima Sahayak Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`, L3), not the page above. **In the paper:** hand-check labels were made by hand by the two authors (C3 and C4 by both, C1, C2 and C7 by Daksh); R6 annotators A (Claude) and B (Gemini) are model annotators. Results: section 22.

### 5. Synthetic bills

Source: `src/bima/synth/bills.py` (270 lines). `generate_corpus(n, seed)` runs
one `random.Random(seed)` sequentially, so **a smaller corpus is an exact
prefix of a larger one with the same seed**.

- Sum insured from {3, 5, 5, 7.5, 10, 10, 15} lakh. Hospital: one of 10 named
  chains. Procedure: one of 15, each with a hard-coded rupee band. Stay: from
  {1, 2, 3, 3, 4, 4, 5, 5, 6, 7, 9, 12} days. Room: breaches the 1%-of-SI cap
  with probability 0.45; 5 categories at ₹2,000–18,000/day.
- Lines: room per day; nursing 25% of room × days; procedure cost uniform in
  its band split surgeon 45% / anaesthetist 15% / OT 25%; 2–6 investigations
  from 12 types; 3–8 pharmacy lines (₹150–3,500); 1–4 consumables
  (₹200–2,500); implant ₹40k–180k for stent/replacement; 2–6 non-payable
  items drawn from the real IRDAI 145-item list (₹50–2,000).
- Flags: admission 2024-01-01 + 0–600 days; inception 40–2,200 days earlier;
  age 19–82; pre-existing p = 0.18; accident p = 0.08.
- **Price distributions: hard-coded constants with no cited source.** The
  CGHS and PMJAY tables in `data/reference/` are not used by the generator.
- **Templates:** one printed layout. **Charge heads generated:** 9 of 12
  (ICU, procedure and ambulance never occur, so the engine's ICU path is never
  exercised by synthetic claims).
- **Policy:** every experiment pairs every bill with one synthetic policy
  (`scripts/demo_synthetic_bills.py::spec_for`): 10% co-pay, room cap 1% of SI
  (ICU 2%), proportionate deduction with pharmacy, consumables and implants
  exempt, 30-day initial and 36-month PED waits. Only the sum insured varies.
- **Realism checks:** none against real bills. Tests check internal
  consistency only (totals reconcile, one room line per day, non-payables from
  the IRDAI list, determinism).

| Use | n | Seed | Which claims |
|---|---|---|---|
| A1 | 12 | 11 | 1–12 |
| B4 | 26 | 11 | 1–26 |
| B4 scaled | 100 | 11 | 1–100 |
| A1 scaled + paraphrase study | 150 | 11 | 1–150 |
| Gate study + metamorphic suite | 200 | 11 | 1–200 |
| Gate unit tests | 40–80 | 11, 404, 77 | 1–80 of each |
| Gate soundness sweep (new) | 560; 4,000 | 11, 404, 77, 1–4; 1000–1019 | `results/gate_soundness.json` |
| R5 (Claude paraphrases, control, inspections) | 150; 10 | 11 | 1–150; 1–10 |
| R7 synthetic bill images (OCR) | 60 | **2026** (new seed) | 1–60, rendered in 3 layouts × 4 fonts × 3 quality levels |
| "300-bill corpus" | 300 | 7 | demo only |

Seed-11 statistics (200): 81 room breaches, 41 pre-existing, 23 accidents,
176 admissible (24 repudiated, all Excl01), gross median ₹1,44,215 (range
₹32,380–₹7,05,840).

### 6. Personal data

The award text is stored and parsed verbatim. Regex counts of distinct
awards with at least one hit (over-matching for the broad patterns):

| Pattern | awards.jsonl (7,203) | awards_recent (8,612) |
|---|---|---|
| complainant field filled | 5,337 | 7,815 |
| policy number field filled | 1,440 | 4,112 |
| honorific + name | 5,566 (77%) | 7,451 (87%) |
| mobile number labelled "Mobile/Ph/Tel/Contact" | 11 | **1,632** |
| "Name & Address of the Complainant" block | 5 | **7,367 (86%)** |
| PIN code | 32 | 3,803 (44%) |
| email address | 5 | 398 |
| Aadhaar-like 12-digit groups | 3 | 21 |
| medical terms (cancer, HIV, psychiatric, pregnancy…) | 1,351 | 796 |

e-Jagriti records carry the complainant name (1,242/1,242) and advocate names
(1,097). The shipped BM25 index excludes names, policy numbers and text
(`scripts/build_demo_models.py`).

**Redaction pass (14 Oct, owner's decision): `bima.privacy.redact`.** It uses
deterministic rules, no model. It replaces names, addresses, policy, claim,
account, AWB and vehicle numbers, phones, emails, PAN and Aadhaar with tags,
and keeps the presiding Ombudsman, insurers, dates and amounts. On 50 fresh
awards it was never tuned on (seed 7272, first 6,000 characters, labelled by
five Claude agents who never saw the redactor, **not by a human**), it scores:

* span recall **0.835** [0.798, 0.866] over 466 labelled occurrences: names
  0.858, IDs 0.814, addresses 0.754, phones 10/10;
* character precision 0.790.

v1, scored frozen on the first 50, had span recall 0.697. About one mention in
six still leaks, so any release of award text needs human review on top.
Every award text shown in the app must pass `redact_award`
(`reports/redaction_eval.md`).

**Release of the corpus (B9, 27–28 Nov 2026; decisions N3, L4, L5).** The parsed
corpus (15,305 rows, unredacted by decision N3, with the datasheet as its card)
is on the Hugging Face dataset
<https://huggingface.co/datasets/dakshchpra12/bima-sahayak-ombudsman-awards>,
**public since 28 Nov 2026** (revision `8f55e58`, history squashed to one commit
so the earlier private, unmasked revisions `ccfc864` and `a30e564` can't be
fetched; their LFS files were deleted). Every file's SHA-256 matches
`results/b9_package.json`, and a logged-out request reached the page, the API
entry and all 9 files (`results/b9_upload.json`). On 28 Nov 2026 the card, the
datasheet copy and the manifest were corrected in two Hub commits (`fb15e68`
README.md; `484d3b4` DATASHEET.md and MANIFEST.json; current revision
**`484d3b4`**, HEADLINE N-B9-3, `results/review_ahf_hf_card.json`); the data
files are unchanged. The corrected text, in the owner's words: the award books
were downloaded from cioins.co.in in September 2026, including books not linked
from the monthly archive, found by trying file addresses that follow the site's
naming pattern; the collector sent up to six requests in parallel with no delay
and did not check robots.txt at the time. cioins.co.in has no robots.txt (404 on
28 Nov 2026). Licence: "No licence granted;
research use only" (owner, 28 Nov). Phone numbers (2,386 records by pattern),
address blocks (5,838) and emails (392) are published as they are (owner's
decision). Aadhaar-shaped 4-4-4 digit groups are masked: 37 occurrences in 24
records (2 labelled Aadhaar numbers, 10 credit-card parts, 20 policy numbers,
5 other); the 158 that are tails of complaint or award numbers are kept.
PAN-shaped strings: 8 in 7 records, masked (lead's decision, 28 Nov). Award text
inside the app stays redacted. The professor's permission is recorded as the owner's
confirmation of 26 Nov 2026 (`docs/PERMISSIONS.md` §1).

## Models and compute

### 7. Every LLM used

All calls go through **OpenRouter** (`https://openrouter.ai/api/v1`,
`src/bima/models/llm.py`). Model IDs as sent: `anthropic/claude-haiku-4.5`,
`google/gemini-2.5-flash-lite`, `openai/gpt-5-nano` (A1 n = 12 only). Never
sent: `top_p`, `seed`, provider routing, reasoning settings. The model string
OpenRouter actually served is not persisted. Cost per call is OpenRouter's
`usage.cost`. Timeout 180 s, 3 retries.

| Experiment | Models | Temperature | max_tokens | JSON mode | Repeats | Calls | Cost (USD) | Run date |
|---|---|---|---|---|---|---|---|---|
| A2 CIS extraction | **not recorded in the run file**; code default and docs: gemini-2.5-flash-lite | 0.0 | 1,200 | yes | 1 | 77 | 0.0463 | file 16 Sep 2026 |
| A1 n = 12 | haiku-4.5, gpt-5-nano, flash-lite | 0.0 | current code: direct 1,000, CoT 4,000, structured 3,000, PAL 8,000; **values in force then not recorded** | structured only | 3 | 432 | 0.6969 | 17 Sep |
| B4 n = 26 | haiku-4.5, flash-lite | drafts, CoVe, judge 0.0; self-consistency 0.7 | 4,000 | judge only | k = 3 for SC | 312 checks + drafts | 0.8231 | 17 Sep |
| A3 prompted | haiku-4.5, flash-lite | 0.0 | 1,000 | no | 1 | 1,412 | 1.2881 | 17 Sep |
| A1 scaled main (n = 150) | haiku-4.5, flash-lite | 0.0 | as above | structured | 2 | 2,400 | 5.8346 (console log only) | 24 Sep |
| A1 paraphrase (n = 150 × 5) | flash-lite | 0.0 | as above | structured | 1 | 2,992 (8 failures) | 1.2488 | 24 Sep 14:00 UTC |
| B4 scaled (n = 100) | haiku-4.5, flash-lite | as B4 | 4,000; line-item 8,000 | judge, line-item | SC k = 3 | **1,600 made, 1,500 counted** | 3.3799 as counted | 24 Sep 13:12 UTC |
| Contamination probes | haiku-4.5, flash-lite | 0.0 | 700 | no | 2 per award | not stored | ledger deltas 0.60, 0.11, 0.88, 0.21 (and a lost run, "$0.85" per `reports/08`) | 24 Sep |
| Exchangeability | Qwen/Qwen2.5-0.5B, local fp16 | — | — | — | 60 × 100 shuffles | — | 0 | 24 Sep 18:10 UTC |
| **R5** paraphrase v1–v4 (direct, CoT, structured) | haiku-4.5 | 0.0 | as A1 | structured | 1 | ~1,800 (interrupted) | ~7.83 (rates in console log only) | 13 Oct |
| **R5** PAL v1–v4, PAL v4 re-run | haiku-4.5 | 0.0 | as A1 | no | 1 | 519 + 150 | 3.04 + 0.81 | 14 Oct |
| **R5** v0 direct control; two 10-claim inspections | haiku-4.5 | 0.0 | as A1 | structured inspection | 1 | 150 + 20 | 0.14 + 0.08 | 14 Oct |
| **R5** guided completion, n = 200 | haiku-4.5 | 0.0 | 700 | no | 2 per award | 400 | in the R5 ledger total (rows lost at write) | 14 Oct |
| **R3** exchangeability | Qwen/Qwen2.5-3B, local fp16 | — | — | — | 60 × 100 shuffles | — | 0 | 14 Oct |
| **A1 step 5** orchestrator (28 Nov, Anthropic Messages API direct, ledger cap `A1_advisor`) | `claude-haiku-5-5`, `claude-sonnet-5-5`, effort low | default (not sent) | 4,000 | tools (5) | dialogues 1; explainer 3 samples (separate caches) | 5,049 | 16.87 (ledger; runner 16.27) | 28 Nov |
| **A1 v2** orchestrator (28 Nov, same transport and cap) | `claude-haiku-5-5`, effort low | default (not sent) | 4,000 | tools (5), system prompt with rule 7 | dialogues 1; explainer 3 samples; pilot 10 step-5 dialogues | 2,482 | 0.970 (ledger; pilot 0.043) | 28 Nov |
| **A1 v3** orchestrator (28 Nov, same transport and cap) | `claude-haiku-5-5`, effort low | default (not sent) | 4,000 | tools (5), system prompt with rules 7 and 8 | dialogues 1; explainer 3 samples; no pilot | not in the result file | 1.303 (runner: dialogues 0.282, explainer 1.021) | 28 Nov |
| **B8.5** exchangeability replication (pre-registered) | HuggingFaceTB/SmolLM3-3B-Base, local bf16 | — | — | — | 60 × 100 shuffles (same sequences) | — | 0 | 12 Nov |

R5's ledger total (`results/spend.jsonl`, task R5) is **$12.96** settled over
3,097 calls (*3,105, written here before, is the reserved count*; HEADLINE
"Superseded or withdrawn (November)") plus $0.33 reserved for calls in flight at the 01:43 interruption;
the per-run figures above are the runners' own counters.

**November (not in this table):** Claude 5-generation models (Haiku 5.5,
Sonnet 5.5, Opus 5.5, Fable 5.2) and Haiku 4.5 in B2 v3, B3, B6, A5 and A1 were
called through the **Anthropic API directly** (mostly batches), Gemini 2.5
Flash-Lite still through OpenRouter, and speech through **Sarvam** (`saaras:v4`
speech-to-text, `bulbul` text-to-speech); every call through the shared ledger
with its cap. Models, settings and calls per run are in each report
(`reports/B2_A3_v3_results.md`, `B3_results.md`, `B6_dicey_terms.md`,
`B7_readers.md`, `A5_appeal.md` §4, `A1_advisor.md`, `A1_voice.md`); the
prompts in `docs/prompts/`; spend in section 20 ("Spend, reconciled").

**Examiner review (28 Nov).** Anthropic transport: `https://api.anthropic.com/v1`, `anthropic-version: 2023-06-01` (both clients). The model string the API returned is not stored for any run. Per-run model IDs, temperature, effort and max_tokens: `reports/review/model_ids_table.md`. Three stamped B3 commits (`3c730646c9a7`, `f5f01a4bbe39`, `a9f34a9ab98d`) are not in the object store; rows are checked by SHA-256. (RA)

Every model run on settlement, with what it ran on: `reports/review/RP.md` → Appendix Table A.1. GPT-5-nano (A1 n = 12, 17 Sep) returned no parseable answer on 89% (PAL), 97% (CoT) and 100% (direct, structured) of its 36 calls per method (`runs/a1/results.json` in the data checkout) and is excluded. (RP)

B4 scaled drafts (the drafts Section 7.5 checks): `anthropic/claude-haiku-4.5` and `google/gemini-2.5-flash-lite`, chain-of-thought prompt `COT_FOR_SAMPLING` with `COVE_SYSTEM`, temperature 0.0, max_tokens 4,000, 100 claims from `generate_corpus(seed=11, version=1)` (not the B3 sets); drafts 47 / 100 and 52 / 100 within Rs 1 (`runs/b4_scaled/results.json`, 2026-09-24 13:12 UTC; `scripts/run_b4_scaled.py` l. 189-217). (RC)

Accounting defects: B4 scaled never merged the Claude judge's 100 calls on
Google's drafts into its counter (same pattern as bug 12); their cost is not
recorded. Report 05 says the paraphrase run had 0 failures in 22 minutes; the
file records 8 failures in 42.8 minutes.

### 8. Every trained model

**Model cards (28 Nov):** `docs/model_cards/`, one per trained or fitted model (A3 v3, v2, Phase 2 and life encoders; demo entailment; outcome; BM25; B6; voice LoRA stub), each with split hashes, settings, numbers with their HEADLINE rows, failures and where the weights are. The paragraphs below are the October record.

**A3 encoders** (`src/bima/models/train_entailment.py`): bases
`google-bert/bert-base-uncased`, `nlpaueb/legal-bert-base-uncased`,
`law-ai/InLegalBERT` (109,484,547 parameters each) and
`answerdotai/ModernBERT-large` (395,834,371). Defaults, never tuned: 3 epochs
(ContractNLI stage 2), batch 8 with gradient accumulation 2 (effective 16),
lr 2e-5, AdamW weight decay 0.01, OneCycleLR with 10% warm-up, fp16 autocast,
gradient clip 1.0, inverse-frequency class-weighted cross-entropy, max length
512 (premise truncated, hypothesis never). Seeds 0, 1, 2 (torch, numpy,
cuda). **Model selection: none**; final-epoch weights scored on test; no
early stopping, no dev evaluation. GPU: NVIDIA RTX A4000, 16 GB (recorded for
the life ladder; the health runs do not record a device). Training time per
run: health base models ~128.5 s, ModernBERT ~480 s; life base ~86.6 s,
ModernBERT ~324 s; ContractNLI stage ~229 s (base) / ~848 s (ModernBERT).
Four unseeded health runs exist and are excluded.

**Weights:** only ContractNLI-stage checkpoints were saved
(`docs/INVENTORY.md` §3b); no evaluated A3 model survives (*October; from
November B2 v3 and B6 save every evaluated model with its sha256*, see the
model cards and `docs/LIMITATIONS.md` Track B 14). The demo model was
retrained on 14 Oct (seed 0): full-test macro-F1 0.8192 against the reported
0.8232, clean-test 0.6818 (`models/build_records/entailment.json`).

**B2** (`src/bima/models/outcome_prediction.py`, CPU): logistic regression
(max_iter 2,000, C 1.0, balanced, no feature scaling); LightGBM metadata (400
trees, lr 0.05, 31 leaves, balanced, seed 0); LightGBM + TF-IDF (600 trees, 63
leaves; TF-IDF 40k features, 1–2 grams, min_df 3, sublinear, → SVD 200).
Features: one-hot regex grounds, insurer, centre; year (2010 if missing);
number of grounds; log premise length; has / log sum insured. Isotonic
calibration on the first ¼ of the training fold's documents. No tuning.

**A1 voice adaptation** (`scripts/voice_adapt_train.py`, `docs/MODEL_CARD_voice_adapt.md`): base `openai/whisper-medium` (782,732,288 parameters with LoRA); LoRA r 32, alpha 64, dropout 0.05 on q/k/v/out of every encoder and decoder attention block (enc+dec, 18,874,368 trainable) or the decoder only (dec). AdamW lr 5e-4, 50 warm-up steps, linear decay, effective batch 16 (8 x 2), 3 epochs (537 optimiser steps), bf16, gradient checkpointing, seed 0. Data: synthetic speech only (Sarvam `bulbul:v4-flash`, 3,079 clips, 3.53 h, $4.77 on `A1_voice_adapt`), on-the-fly noise, reverb, gain and AAC augmentation. **Model selection:** best synthetic-dev WER of steps 150/300/450 (450 in both arms; dev WER 0.273 base, 0.018 enc+dec, 0.023 dec); no hyperparameter search. GPU: RTX A4000, 41 + 20 min. Weights: `models/voice_adapt/{encdec,dec}/` in the lead/voice worktree, not committed. Test (30 real clips, once): `reports/A1_voice_adapt.md`.

**B1** (`src/bima/models/retrieval.py`, no training): BM25Okapi with library
defaults, lowercase whitespace tokens, query = first 600 characters; BGE-M3
zero-shot via sentence-transformers on CUDA, docs truncated to 2,000
characters, normalised embeddings, dot product, top 100; RRF with k = 60.
Index time: BGE-M3 34.4 s, BM25 0.09 s; query time 13.2 / 11.7 ms.

### 9. Totals

- *Superseded by HEADLINE N-GPU (about 19.1 h measured to 13 Nov, plus the B6
  retrain's 151 GPU minutes, N-B6-14, and the voice LoRA's 41 + 20 training minutes and about 2 test-decode minutes,
  `reports/A1_voice_adapt.md`):
  4.78 omitted A3 v2 and R2 and predates November.* **GPU hours: 4.78** (17,206.9 s of recorded training loops on one RTX
  A4000: health 4,530.7 s + life 8,297.0 s + the discarded pre-bug-18 life runs
  4,379.2 s). Excluding discarded runs: 3.56 h. Not included: evaluation,
  model loading, BGE-M3 encoding (~37 s), exchangeability (runtime not
  recorded), and the 14 Oct demo model (126 s).
- **14 Oct GPU, research:** R3 on Qwen2.5-3B about 0.65 h (13:28–14:07 IST;
  a first run of 0.7 h was killed at 01:43 and discarded); R2's 24 runs are
  added when they finish. R7 used the CPU only (476 s).
- *Superseded for the total by section 20 "Spend, reconciled" (HEADLINE S5):
  **$315.27** all time after the last paid runs (ledger's last event 27 Nov
  20:28 UTC; $298.39 at the 18:30 UTC snapshot, S4), which includes this $18.00.* **API spend: $18.00** recorded through 25 September (the last OpenRouter
  ledger reading, $17.79, plus $0.21 for the one run after it). Of this,
  $7.34 is attributable to result files and $13.32 including the A1 console
  log and B4's draft cost; ~$4.68 is smoke tests, discarded runs and probe
  costs that appear only as ledger deltas. Reports 00 + 04 + 05 sum to $17.27.
  Since the top-up (new ledger, `results/spend.jsonl`): **$12.96** settled,
  all R5, plus $0.33 reserved and unsettled. V2/V3, demo and reserve: $0.00
  at the time of writing. OpenRouter's own counter read $30.06 used of $45
  before the final PAL v4 re-run.

- Engine latency: 0.082 ms per claim, 0.247 ms with parsing and the gate (N-B3-18; RC's first run gave 0.099 and 0.628 ms). LLM latency: not recorded for B3 (batch API). (RC, review 28 Nov)

## Methods

### 10. Exact prompts

**Generated set (28 Nov):** `docs/prompts/*.prompt.txt`, written by `scripts/extract_prompts.py` verbatim from the code (14 prompt sites; the A1 advisor's orchestrator prompt was added after `lead/a1-advisor` merged, `a1_advisor_orchestrator.prompt.txt`), each with the source commit, line ranges, body SHA-256 and a check of whether the code at each result file's recorded run commit was the same; `tests/test_prompts_extracted.py` fails if a prompt drifts from the code. Index: `docs/prompts/README.md`. The hand-written October files listed below are kept for their run notes.

Every LLM condition's template, verbatim, with source file, line numbers and
call parameters in a header: **`docs/prompts/`** (15 files). A1:
`a1_direct.txt`, `a1_cot.txt`, `a1_structured_json.txt`, `a1_pal.txt` (each
with its 5 paraphrases; v0 is the original), `a1_policy_claim_rendering.txt`
(how the policy and claim are written into every A1 and B4 prompt). B4:
`b4_judge.txt`, `b4_chain_of_verification.txt`,
`b4_self_consistency_and_scaled_draft.txt`, `b4_lineitem_generator.txt`. A3:
`a3_prompted_zero_shot.txt`, `a3_prompted_3shot.txt` (the shot block is
regenerated from the train file; the run stored no digest to prove it is
byte-identical to what was sent). A2: `a2_cis_extraction.txt`. Contamination:
`contamination_guided.txt`, `contamination_control.txt` (**the control was
sent with the same system prompt as the guided arm, which names the Ombudsman
award series**). `exchangeability_no_prompt.txt` records that the test uses
raw log-likelihoods, no prompt.

### 11. The engine

- **Stages: 8** (admissibility, non-payables, room cap, proportionate
  deduction, sub-limits, sum-insured cap, deductible, co-pay;
  `src/bima/engine/claims.py`, 354 lines; `src/` overall 11,564 lines in 49
  files).
- **Policy fields read: 8 of PolicySpec's 23** (`sum_insured`,
  `cumulative_bonus_pct`, `deductible`, `co_pay`, `room_rent` (4 of its 5
  sub-fields), `sub_limits`, `waiting_periods`, `zone`). **`exclusions` is
  never read**, although the module docstring says stage 1 applies them.
  Stage 1 checks waiting periods only. *Superseded 11 Nov (A0, HEADLINE
  N-A0-1):* stage 1 now applies the policy's own exclusions
  (`src/bima/engine/exclusions.py`); since 27 Nov the road-ambulance rule (List I
  item 67, L8(b)) is a step of stage 2 (`bima.engine.ambulance`,
  `reports/A0b_engine_rules.md` §2).
- **Rules:** waiting periods by kind (initial, PED, specific disease,
  maternity) with the accident carve-out; the 145 IRDAI non-payable items (in
  code, `src/bima/reference/non_payable.py`).
- **Listed conditions are matched medically (since 28 Nov 2026, owner
  decision).** A specified-disease waiting period's list and a sub-limit's name
  apply when the diagnosis contains the word (as before) or a term of the
  word's disease group in a fixed table: 34 groups, 81 terms, each cited to an
  ICD-10 (WHO 2019) code and its verbatim title, inclusion term or block note,
  checked against the WHO browser on 28 Nov (61 URLs;
  `src/bima/engine/disease_synonyms.py`,
  `data/reference/icd10_who2019_extract.json`); word boundaries; no model.
  Procedures (hysterectomy, joint replacement, ...) stay literal.
- **Metamorphic relations: 13** since A0 (11 Nov 2026; before that 9: MR1, 2,
  3, 6, 7, 8, 10, 11, 12). Pass counts over 200 claims (seed 11): MR1, 2, 3, 4,
  5, 6, 7, 9, 12, 13 200/200; MR10 176/176; MR11 81/81; MR8 41/41. On 300
  claims (seed 7) MR4, 5, 9, 13 300/300 (`reports/A0_engine_fixes.md` §2). (`reports/03` says MR8
  skips 80% "because most claims are pre-existing"; in fact 41 of 200 are
  pre-existing, MR8 checks exactly those and skips the 159 that are not.)
  Six deliberately injected engine defects are each caught by a relation and
  missed by the gate's bound checks (October, `reports/03` §4.2, HEADLINE G7).
  Since A0, **10 of the 13 relations have a planted-mutant test** (MR2, MR8,
  MR11 do not; HEADLINE G6b, `docs/LIMITATIONS.md` P1), so "each relation kills
  a planted mutant" is not claimed.

### 12. The gate

Interval width as a share of the bill, 176 payable seed-11 claims
(`results/gate_study.json`, recomputed per claim):

| Median | Q1 | Q3 | IQR | Mean | Worst-decile mean | Max |
|---|---|---|---|---|---|---|
| 0.0000118 | 0.0000077 | 0.1404 | 0.1404 | 0.0716 | 0.3100 | 0.4281 |

**Bimodal by room-cap breach:** 104 claims with no breach have median width
0.0000082 (max 0.000031); 72 breach claims have median 0.1525 (max 0.4281).
(`reports/03` §2.1 says the exempt list narrowed the maximum to 0.411; the
file and the recomputation both give 0.4281.)

Catch rate by perturbation, new gate:

| Perturbation | No breach (104) | Breach (72) | Total (176) |
|---|---|---|---|
| −100%, −50%, −10%, −1% | 104 | 72 | 176 |
| +1% | 104 | 1 | 105 |
| +10% | 104 | 5 | 109 |
| +50% | 104 | 57 | 161 |
| +100% | 104 | 67 | 171 |

Miss rate on breach claims for over-payment: 98.6% at +1%, 93.1% at +10%,
20.8% at +50%, 6.9% at +100%; 0% at every under-payment. **False alarms:**
0 of 200 (study); 0 of 240 (unit tests, seeds 11/404/77); **0 of 560 and 0 of
4,000** in the 14 Oct sweep (`results/gate_soundness.json`; Wilson upper
bounds 0.68% and 0.096%). The "560 claims over seven seeds" that reports 03
and 05 cite did not exist as a test before 14 Oct. **Per-charge-head rates
cannot be computed**: the study never passes per-head working to the gate.

**Examiner review (28 Nov, RB).** The 176 are the payable claims of the 200 seed-11 claims of the first generator (one policy template), not the 300 B3 test claims; the other 24 are Excl01 repudiations. On the B3 test claims the gate is much looser (G9b, G10b). False alarms: the 0 of 4,000 are distinct claims of one template; on B3 test 24/300 before the P2 fix, 0/300 after (G9, G9b).

### 13. Statistical procedures

| Procedure | Implementation | Used in |
|---|---|---|
| Wilson interval | `src/bima/eval/stats.py` `wilson` | A1 exact rates over claims; B4 rates; B2 naive accuracy |
| Cluster bootstrap (percentile) | `cluster_bootstrap`, 10,000 resamples, flagged fragile below 8 clusters | clusters: A1 claim, B2 source document (20), A3 award (99 health); B1 unclustered (4 documents only); seed 20260924 |
| Paired bootstrap | `paired_bootstrap_diff`, 10,000 | A1 scaled, B4 scaled (seed 11); Phase 2 (seed 20260924); contamination gap. **A3 life resamples examples, not awards**, 10,000 per seed × 3 seeds, pooled (`scripts/analyse_a3_life.py`) |
| McNemar | `src/bima/eval/metrics.py`: exact binomial below 25 discordant pairs, else continuity-corrected χ² | A3 ladder; Phase 2; B4 scaled raw p; **A3 life pooled across 3 seeds as n = 1,245 (the same 415 items three times)** |
| Benjamini-Hochberg | `benjamini_hochberg`, α 0.05, one family per experiment | Phase 2: A1 15, B4 10, B2 6, A3 36, B1 4; A3 life 8. **B4 scaled: none computed** (report 05's "adjusted p < 0.0001" has no artefact) |
| Wilcoxon signed-rank | scipy | B1 per-query nDCG |
| Isotonic calibration | sklearn, `out_of_bounds="clip"` | B2, on held-out calibration documents |
| Equal-mass ECE | `ece_equal_mass`, `ece_sweep` (5–30 bins), cluster-bootstrap CI with **2,000** resamples | B2 Phase 2 |
| Equal-width ECE, MCE, Brier | `metrics.calibration_report`, 10 bins | `runs/b2/results.json` |
| Fisher combination | χ² = −2Σ ln p, df 2k | exchangeability (60 sequences) |
| One-sample t-test | scipy | exchangeability excess (n = 56 after 4 identity controls) |
| Sign test | **not computed anywhere**; "p = 0.125" in `reports/07` is prose only | — |
| MDE | `mde_mcnemar` (α 0.05, power 0.80) | A1 (ψ 0.5 → 16.0% at n 150), B4 (ψ 0.15 → 10.7% at n 100) |
| Design effect | `design_effect` (ANOVA ICC) | Phase 2 A1, B2, A3 |

## Results and figures

### 14. Figure data

**Paper figures and tables (28 Nov):** `docs/paper/figures_data/` (written by `scripts/make_paper_data.py` from the result JSONs; `MANIFEST.json` has each source file's SHA-256 and producing commit; `tests/test_paper_data.py` fails if a CSV goes stale): Figure 1 (B3 ladder), Figure 2 (A3 by test set), Tables 1-5, A3 v2 and Phase 2, B6 human-test and silver-dev, B7 readers, and Table 9's spend (`spend_by_task.csv`, from `scripts/spend_reconciliation.py`). Figure 2's v3 prompted point in `docs/paper/build_paper.py` was 0.745 (Haiku 5.5), which predates the L10 arms; the best prompted arm is now 0.793 (3-shot Opus 5.5, `N-A3-8`), and the B10 paper refresh is to use it. The October CSVs:

CSV files in `results/figures/` (written by `scripts/make_paper_figures.py`;
see `results/figures/README.md` for columns, sources and n):
`b2_reliability.csv`, `gate_detection.csv`, `gate_interval_width.csv`,
`a1_by_complexity.csv` (Gemini, n = 150, prompt v0: the Claude per-claim
records were lost to bug 15), `a1_n12_by_complexity.csv`, `b4_ladder.csv`,
`b4_ladder_per_claim.csv`. Checks against reported numbers all match (B2 ECE
0.1227 → 0.0719; the 0.8–0.9 bin, which is an equal-*width* bin, 82
predictions at 0.849 confidence, 50.0% right; all 8 gate perturbations; gate
widths; A1 and B4 exact rates), except two figures in `reports/05` that cannot
be reproduced (item 15). Findings in the data: no LLM method settles any of
the 19 PED-repudiated claims correctly; CoT is right on 66/76 two-step claims
but 21/51 four-step ones; structured and direct answers get 0 of 52
proportionate-deduction claims right; raw ECE is lowest for logistic
regression (0.039), which isotonic calibration makes worse (0.084).

### 15. Concrete failure examples

`results/failure_examples.md`: an LLM settlement that is wrong and why, an
LLM judge approving a wrong answer, a line-item answer contradicting its own
working, and a bill mis-transcription, each with file references. Bill
transcription (B3) has no data: no real bills were obtained. Two `reports/05`
figures are **not reproducible** from stored files, because
`run_b4_scaled.py` keeps only the first three gate violations per claim and no
console log survives: the "₹16,970" contradiction (the stated ₹41,555 is in the
file; the ₹58,525 heads sum is not) and "mis-transcribed by ₹20–870 on nearly
every claim" (the recorded gaps run ₹10–₹4,89,840, median ₹1,000, over 96
claims).

### 16. Withdrawn and reversed results

| Result | Old | New | Why |
|---|---|---|---|
| A1 call count / cost | 144 calls, $0.058 | 432, $0.6969 | bug 12 (counter kept only the last provider) |
| A1 between-method claims | "PAL wins", "CoT at Google is the efficient frontier", "structured output hurts" (n = 12) | withdrawn at n = 12 (MDE 70 pts); PAL > CoT (+23.3) and structured-hurts (0.0%) **restored** at n = 150; "efficient frontier" never restored | sample size |
| B2 accuracy | 0.917 | 0.847 [0.757, 0.911] | bug 1 (one 4-document split) |
| B2 calibration | ECE 0.0000 | 0.1227 raw | bug 2 (calibrated on scored rows) |
| B2 majority baseline | 0.812 | 0.466 | bug 3 (inverted) |
| B2 n | 2,209 | 2,308 | stored results came from a corpus state no longer on disk |
| B2 "TF-IDF beats metadata" | +0.013 | not established [−0.012, +0.046] | interval |
| B1 nDCG | 0.72 | 0.35 BM25 | bug 4 (proxy marked 52.7% relevant) |
| B1 "hybrid worse than dense" | −0.023 | not established | interval |
| A3 ladder ordering | bert-base 0.838 > legal-bert 0.789 | inside seed variation | bug 5 |
| A3 few-shot helps / hurts | +0.020 / −0.051 | not established | intervals |
| **A3 health "fine-tuning beats prompting decisively"** | weakest encoder > best prompted arm | **holds against Gemini only**; on the 141 clean examples no encoder beats Claude Haiku zero-shot with an interval clear of zero | 14 Oct leakage audit |
| A3 health "InLegalBERT → ContractNLI is the headline" (`docs/MODELS.md`) | +0.034 macro-F1 | BH-adjusted p 0.18 on the full set (not significant); +0.059 [+0.009, +0.109] on the clean set | correction; leakage |
| B4 gate effect | +12 pts (n = 26) | withdrawn (interval touched 0), then +38 / +42 at n = 100 | sample size; see Q2 for what it measures |
| B4 "detection and improvement are opposed" | — | withdrawn | pattern of point estimates |
| B4 line-item gate | +48 pts | must not be claimed (98–100% false alarms) | |
| Gate lower bound | "no cheap lower bound exists" | 0/704 → 704/704 under-payments caught | bug 13 and Phase 3 |
| Contamination recency gradient | +0.0108 (n = 80) | −0.0030 (n = 160) | reversed on re-run |
| Exchangeability excess | p = 0.053 (25 seq.) | p = 0.21 (60 seq.) | re-run larger |
| Guided completion "null on both models" | — | null on Claude, small positive on Gemini (+0.0073) | |
| Life dataset | 4,226 examples, 3,450 / 38 / 738 | 2,314, 1,870 / 29 / 415 | bugs 18, 19 |
| Life headlines (4) | InLegalBERT+CNLI best (0.719); every rung adds; 109M beats 396M by 0.050; ladder separates | all withdrawn; ModernBERT+CNLI best (0.676); no macro-F1 interval clears zero | bugs 18, 19 |
| Wording D1 | median 0 defined terms | 12 | bug 20 |
| Corpus "fold recent awards into B2 adds 195 documents" | 195 | 1 (113 health awards) | composition not checked |
| Gate "560 claims over seven seeds" | cited, no test behind it | measured 14 Oct: 0 / 560 and 0 / 4,000 | no artefact |
| **A3 health, fine-tuned v. prompted (November)** | v2 (2 test books): encoders 0.814–0.837 v. zero-shot Claude 0.702, "fine-tuning beats prompting" | **reversed on v3** (5 books, 794 ex.): 3-shot Opus 5.5 0.793 beats every encoder after BH (ModernBERT −0.067 [−0.115, −0.019] to InLegalBERT+CNLI −0.108), HEADLINE N-A3-8, N-A3-9 | v2's ranking reversed by book (A3v2-3); v3 split |
| A3 health ContractNLI (November) | "helps", +0.059 on the Phase 2 clean set | −0.011 [−0.029, +0.007], p_BH 0.24 on v3 (N-A3-3) | v3 split |
| Metamorphic relations | "nine relations", then "thirteen, each kills a planted mutant" | 13 relations, 10 with a mutant test (G6b) | A0 added four; corrected `0972a97` |
| B6 classifier quality | macro-F1 0.821 on silver-dev (N-B6-4) | owner macro 0.359, micro 0.292 on two people's labels (N-B6-8) | silver-dev is two models' agreement |
| A1 voice | Sarvam 24/30 clips right (N-A1V-1) | 28/30 after the number-word fix (N-A1-15, official re-score; N-A1V-2 the scratch measurement) | explainer normalises number words |

### 17. Built features

Product slices are tracked in `FEATURES.md`. Track B's two features: **W1**
insurer scorecard (Ombudsman awards plus insurers' own NL-37/NL-39 returns
and the Ombudsman's H3 statement, every used total re-checked;
`reports/W1_scorecard.md`) and **W4** porting advisor (window, credits and
waits from each policy's own clause, a dated checklist, and V1 scores and
basket side by side, never ranked; `reports/W4_porting.md`). ~~Both await
route registration by Track A.~~ Registered: `POST /api/scorecard` and
`POST /api/porting` (`src/bima/api/router.py`). Track A's November
features (A0 to A7) are in `FEATURES.md` and section 20c. What
exists today: the prototype (`prototype/app.py`), which runs the real engine
and gate on four scenarios. Engine latency **0.15 ms/claim**
(`docs/STATUS_REPORT.md` §3, A1). Laptop latency: **not yet measured**
(Track A, T2, `docs/LAPTOP_SETUP.md`). Offline model artefacts built 14 Oct,
421.7 MB in total (`models/MANIFEST.json`).

**A5 additions (27-28 Nov, `reports/A5_appeal.md` section 6).** The letter
PDF embeds Noto Sans and Noto Sans Devanagari (SIL OFL 1.1, subset to 27.8 KB
and 161.0 KB, notofonts commit `92d2ea74`) and shapes Hindi with HarfBuzz
(`uharfbuzz` 0.57.0, Apache-2.0). The claim number is read deterministically
from the settlement letter: 174/174 read, 0 false reads in 173 letters
without one (synthetic, one format; F1 1.000, Wilson P and R [0.978, 1.000]).
The Appeal screen shows the B2 outcome model's estimate and the A3 entailment
model's reading of each offered precedent as **model estimates, never a
decision**; they are computed after the letter and change nothing in it.
The win chance is fragile to non-merits inputs (worked example 0.318; 0.263
with the year 2026; 0.476 with the text eight times longer). 338 of the 458
offerable precedents read were in the entailment model's training split; the
model reads 457 of 458 as not dealing with room-rent proportionate deduction.
Precedents stay BM25 (dense BGE-M3 not wired; reasons in the report). Fact
lock detection F1 (letters, from counts): micro 0.997 [0.994, 0.999], TP 895,
FP 0, FN 6.

### 18. Limitations and threats to validity

1. **Synthetic claims, one policy.** Every LLM and gate result uses claims
   from one generator with hard-coded prices, one bill layout, no ICU path,
   and one policy template. Detection rates and LLM accuracies are properties
   of that distribution.
2. **No held-out development set for the LLM experiments.** The claims used
   to debug prompts and token limits are inside every later test set.
3. **B4's +38/+42 is an oracle-repair upper bound**, measured against the
   engine the gate falls back to. The result is detection: 71.7% and 87.5% of
   wrong drafts flagged, 0 of 99 right drafts flagged.
4. **A3 health is compromised by a duplicated document**; the clean subset is
   141 examples from 2 documents. A re-split and retraining would settle it.
   *Done (v2 by source book, then v3 with five test books and a near-duplicate
   check; HEADLINE A3v2-0, N-A3-1 to N-A3-10):* the v3 test has 229 awards and
   detects differences of about 0.08 macro-F1 (`docs/LIMITATIONS.md` Track B 13).
5. **Labels are regex-derived.** Outcomes, grounds and therefore every A3, B1
   and B2 label come from rules with no human-checked sample and no agreement
   figure. A3's "ENTAILED/CONTRADICTED" equates the award's outcome with the
   fate of a single ground.
6. **Clustering.** B2's effective sample is ~111, not 2,308; B1's 200 queries
   come from 4 documents, so its intervals are too narrow.
7. **Contamination.** On Qwen2.5-3B the exchangeability excess is
   significant (R3: t = +2.65, p = 0.0105), where 0.5B was null; open models
   may have seen the award corpus. The pre-registered replication on
   SmolLM3-3B-Base (B8 item 5) has the same sign at half the size and is
   not significant (t = +1.66, p = 0.102, n = 56), so the effect is one
   family's result. Claude's guided-completion gap at n = 200
   is negative (−0.0051 [−0.0084, −0.0018]). Contamination cannot be ruled
   out by date, and the exchangeability test ran on 0.5B and 3B open models,
   not on the evaluated API models.
8. **Ground truth for A1/B4 is the engine**, which implements one reading of
   the rules (for example, the TPA order of operations, and proportionate
   deduction defaults). Where a real insurer reads a clause differently, both
   the engine and the "exact" metric inherit the engine's reading.
9. **Reproducibility gaps:** no evaluated A3 weights were saved (*October; v3
   and B6 weights are saved from November*); the A1
   150-claim per-claim records were lost (bug 15); the A3 health split files
   cannot be regenerated by current code; several run files lack provenance
   (A2 model, A1 n = 12 token limits).
10. ~~**Personal data** in the corpus blocks release until redaction exists.~~
    *Superseded 28 Nov:* the corpus is published with names, by the owner's
    decision N3, with Aadhaar- and PAN-shaped strings masked; award text in the
    app is redacted (section 6, HEADLINE N-B9-2, P-1;
    `docs/LIMITATIONS.md` Track B 6).
11. **Model versions behind OpenRouter IDs** are not pinned or recorded.
12. **A3 label noise is unmeasured.** The owner dropped the human label check
    (C5, 18 Nov); A3 labels stay script-made from award outcomes with no
    checked sample (`docs/LIMITATIONS.md` Track B 21).
13. **Detector precision for D3 and D4 stays withdrawn; D1 and D2 are
    builder-checked only.** The human re-check (C6) was dropped; D1 49/50 and
    D2 50/50 were judged by the builders' own rule (`docs/LIMITATIONS.md`
    Track B 22).
14. **B1 relevance is a proxy only.** The human relevance check (C8) was
    dropped; nDCG@10 and Recall@50 are against regex-ground Jaccard ≥ 0.5
    (`docs/LIMITATIONS.md` Track B 23).
15. **R6 is silver, human-audited** (two LLM families plus one person's review
    of disagreements and 20 agreed cells), not gold (`docs/LIMITATIONS.md`
    Track B 24).
16. **20 of the 130 parsed "health" specs are not standalone hospitalisation
    products** (agent-judged; `docs/LIMITATIONS.md` Track B 25). ~~Headline
    counts are unchanged pending the owner's decision.~~ Superseded 27 Nov
    2026 by owner decision L6: V1 scores and coverage figures are now stated
    on the **110** (HEADLINE V1-1b, V1-5b, V1-7c, V1-8b, V1-9b, W4-1b;
    `reports/L6_library_restated.md`); 130 remain "parsed". On the 110:
    clarity mean 69.09; a room-rent rule stated in **32 of 110 (29.1%)**,
    coverage mean 59.66; no findable definitions section 78 of 110 (70.9%).

### 19. Things worth knowing that no task covers

- `docs/STATUS_REPORT.md` figures the files do not support: e-Jagriti "all 54
  commissions" (30 represented); "2,429 verified real contracts" (2,190);
  "Health CIS 243" (not reproducible; 77 health CIS); "469 bundles" in
  `docs/STATUS.md` (121 source documents).
- `docs/MODELS.md` is stale on B1 (says the dense arms are pending; they ran).
- The B1 module docstring says relevance requires the same outcome at ~9%
  density; the code ignores outcome and the density is 41.2%.
- `reports/07` §5 per-class rows mix seeds (seed 2 for one arm, seed 0 for the
  other) instead of the 3-seed means in `results/a3_life.json`.
- Two of the four CGHS tables are the same document.
- The IRDAI reference tables are described as "verified by hand" but every row
  is `verified=False`.
- `data/raw/_browser_profile/` is a browser profile with saved logins and
  cookies from the crawler; it is gitignored but should be deleted when
  crawling is done (owner's decision).
- Prices quoted for Gemini Flash-Lite differ between `llm.py` ($0.05/$0.20
  per M) and `docs/API_KEYS.md` ($0.10/$0.40); recorded costs come from the
  API, so only estimates are affected.
- **16 Nov: the IRDAI reference tables are now checked against the circular
  itself** (`reports/B4_regulations_check.md`): all 18 standard exclusion codes
  and kinds, and 145 of 146 Annexure-A items, match; List I "Ambulance" is
  missing (with Track A). The `verified` column in the CSVs was not changed.

- **Paper terminology and house style (28 Nov review, `reports/review/RJ.md`).** *Number format superseded 28 Nov by the owner: Indian digit grouping and "Rs" in the text and the figures (Rs 2,61,000; Rs 1,48,275); RJ's edits that turned Indian grouping into international are dropped (§20e).* Rs without a full stop, ~~international grouping (Rs 148,275; 32.6 million, not 3.26 crore)~~; 'agreement within Rs 1' (never 'exact'); pass^3 = fraction of claims correct in all three independent runs (pass^k, τ-bench); policy specification / consistency gate / fact lock defined once; model names: Fable 5.2, Opus 5.5, Sonnet 5.5, Sonnet 4.6, Haiku 5.5, Haiku 4.5, Gemini 2.5 Flash-Lite (B4 drafts and judges and the Sep 150-claim study are Haiku 4.5 and Gemini 2.5 Flash-Lite).

### 20. Added on 16 November 2026 (Track B)

| Item | What | n / interval | File |
|---|---|---|---|
| Census, health | 1,820 UIN rows, 1,342 products, 30 insurers (IRDAI list, FY2013-14 to FY2022-23) | — | `results/b4_census.json` |
| Census, life | 7,196 UIN rows, 3,617 products (1,224 active), 27 insurers (to 2025) | — | same |
| Coverage | *superseded 28 Nov (see 20b):* retail individual health 71/691 products (10.3% [8.2, 12.8], a floor; 57/691 before the 16 Nov crawl and the last-page UIN read); active individual life 265/971 (27.3% [24.6, 30.2]) | whole census | `reports/B4_coverage.md` |
| Census source | owner's hand downloads of 15 Nov 2026, 44 files, SHA-256 each | — | `data/manual/irdai/MANIFEST.sha256` |
| Parser fixes | exclusion quotes clean 388 → 1,552 / 1,638 (proxy); 34/40 held-out, agent-read; field precision on the same 50 fields 46/50 before and after; with Excl02 lists attached 45/50 as measured (46/50 post-hoc after the exception fix) | — | `reports/B_parser_fixes_nov.md` |
| Bonus split | 45 specs stop crediting a rate as bonus; 296 of 26,600 basket pairs change payout | — | `results/spec_change_16nov_bonus.json` |
| Excl02 lists (switch off) | 54 of 74 read; with them, 690 of 26,600 pairs repudiated | — | `results/spec_change_16nov_lists_on.json` |
| A3 v3, Haiku 4.5 | 3-shot 0.708 [0.665, 0.748], zero-shot 0.668; one run | 794 ex. | `results/a3_v3.json` |
| A3 v3, Sonnet 5.5 / Opus 5.5 (added 27 Nov, L10) | 3-shot Opus 0.793 [0.754, 0.830] (best prompted), 3-shot Sonnet 0.790, zero-shot Opus 0.789, zero-shot Sonnet 0.778; 2 runs each (pre-registered from a dev pilot); every encoder − 3-shot Opus difference −0.067 to −0.108, all significant after BH; Opus/Sonnet − Haiku 5.5 +0.033 to +0.049; $27.27 | 794 ex. | `results/a3_v3.json`; `reports/B2_A3_v3_results.md` |
| B8 item 4 | published − rewritten accuracy: +0.007, +0.015, +0.015 (Haiku 5.5, Haiku 4.5, Gemini Flash-Lite); none significant | 196 pairs | `reports/B8_counterfactual.md` |
| B8 item 5 | SmolLM3-3B-Base exchangeability excess p = 0.102 | 56 seq. | `reports/B8_exchangeability_replication.md` |
| B7 answer key | v1 letters disagreed with the engine in 92/200 cases; letters v2 built; ceiling arm on v2 precision 1.00 [0.92, 1.00], recall 0.65 | 200 cases | `reports/B7_design.md` |
| B7 readers | payable exact of 600: OCR+rules 204, OCR+Haiku 350, OCR+Flash-Lite 345, Haiku vision 462, Flash-Lite vision 471; Sonnet vision 161/200 poor; every LLM arm beats OCR+rules on the primary test (BH); OCR word-joining on scans breaks head classification | 600 readings per arm | `reports/B7_readers.md` |
| B7 re-score (27 Nov, post hoc) | after three OCR word-join fixes written from B7's failures: OCR+rules 444 of 600 (was 204), OCR+Haiku 476, OCR+Flash-Lite 472, Flash-Lite vision 471 (unchanged); heads alone moved 2 of 600, the money was lost to glued IRDAI item names and a glued total | 600 stored readings per arm | `reports/B7_readers.md` addendum |
| B3 and B7 re-keyed medically (28 Nov; owner decision) | The specified-disease list and sub-limit names are matched by a fixed ICD-10 (WHO 2019) table (34 disease groups, 81 cited terms, `src/bima/engine/disease_synonyms.py`); only new pairing on the generators' diagnoses: Cholelithiasis under "calculus" (K80). Keys moved (v2 beside the locked files, v1 kept): B3 dev 1 / 2, **test 5 / 8**, hard 2 / 3, B7 0 / 7 (waiting period only / both). B3 test, run 0, three readings v1 (superseded) / v2_wait (fair) / v2_both (penalises following the sheet's sub-limit wording): Fable 5.2 direct 0.987 / **0.997** / 0.987, PAL 0.990 / 0.993 / 0.983; Opus 5.5 PAL 0.983 / 0.980 / 0.970; Sonnet 5.5 structured 0.980 / 0.977 / 0.967; Haiku 4.5 PAL 0.717 / 0.700 / 0.707; pass^3 on hard, Opus 5.5 PAL 0.99 / **1.00** / 0.99; stress set still no 100% arm. B7 payable exact, current heads, v1 → v2_both: OCR+rules 444 → 448, Flash-Lite vision 471 → 474 (v2_wait = v1); wrongful F1 Flash-Lite vision 0.723 → 0.717 (letters v2 not re-priced); B7 letters v2 re-priced with the medical match (7 of 200 change; F1 back to the v1 value on 5 of 6 arms; N-B7-8) | 300 / 100 / 600 | HEADLINE N-B3-11 to N-B3-13, N-B7-7; `results/b3_rescore_medical.json`, `results/b7_rescore_medical.json` |
| A4 default reader | Flash-Lite on the image since 27 Nov; A4's 60 images payout exact 16/16/14 of 20 (clean/scan/poor), was 5/3/4 with OCR (OCR with the word-join fixes 16/16/11); about $0.00029 a bill | 20 bills per quality | `reports/A4_claim_understander.md` 5.5 |
| LifeSpec precision | 43/50 = 0.86 [0.74, 0.93] as measured, agent-judged; four defects fixed after. *Superseded 28 Nov for the current parser* by P 0.918, R 0.713, **F1 0.803** [0.771, 0.834] over every field of the same 49 documents (HEADLINE N-B4-L2, `results/lifespec_f1.json`) | 50 fields | `results/life_field_sample.json` |
| Advisor data | NSS 75th round (2017-18) Tables A10 and A16, cross-checked (51 figures) | — | `results/nss75_extract.json` |
| Premium tables | none in 3,392 held PDFs (before the crawls; see 20b for the tables read from crawled prospectuses) | — | `scripts/survey_premium_tables.py` |
| Spend | **Superseded 28 Nov by the next row** (it was the ledger at 22:46 UTC on 15 Nov and left out the $18.00 spent before the ledger). all-time $243.92 recorded (incl. $30 estimated outside the ledger); November $98.13 + B8 $0.81 + B7 so far | — | `reports/SPEND_RECONCILIATION.md` |
| Spend, reconciled, final (28 Nov; HEADLINE S6, superseding S5) | **all spend recorded, all time: $317.74** after the A1 v2 and v3 runs ($18.00 + $269.71 billed + $30.00 estimate + $0.04 open reservations; `A1_advisor` $19.58 settled + $0.04 reserved; `reports/SPEND_RECONCILIATION.md`, re-run on `lead/integ` `b6b8d31`). *Superseded (S5):* $315.27 after the A1 step-5 runs (ledger's last event 27 Nov 20:28 UTC): $18.00 + $267.27 billed + $30.00 estimate; `A1_advisor` +$16.87 since the snapshot below; Anthropic direct $244.67. *Superseded snapshot (S4):* | — | `reports/SPEND_RECONCILIATION.md` |
| Spend, reconciled (28 Nov; ledger snapshot 27 Nov 18:30 UTC; superseded by the row above) | **all spend recorded, all time: $298.39** = $18.00 before the shared ledger (OpenRouter, to 25 Sep) + $250.39 billed calls in the shared ledger + $30.00 estimated for Track A's 22 Oct ladder, which ran outside it (from tokens, not billed); open reservations $0.00. The earlier totals are the same ledger at two moments on 15 Nov: $226.66 at 21:26 UTC (when the $30 estimate was recorded), $243.92 at 22:46 UTC (+$15.18 A5 letters on `A4A5_claims`, which the 16 Nov table showed as $0.00 because it predates them, +$1.28 B3, +$0.80 B8). Since then +$36.48 (B2 frontier arms $27.27, voice-adaptation TTS $4.77, B7 $2.92, A4A5 $0.98, A1 $0.26, B6 $0.26). By provider: Anthropic direct $227.80, OpenRouter $17.80 (+ $18.00 before the ledger), Sarvam $4.79. Caps $389.81 (lead prompt added $60 on 27 Nov). The A1 voice spend ($0.0197, 25 Nov) kept in the main clone's own ledger is now in the shared ledger (moved by lead/product), counted once. One provider-side figure: OpenRouter's counter $30.06 on 14 Oct against $30.15 recorded; no Anthropic console reading | ledger events | `reports/SPEND_RECONCILIATION.md`; `docs/paper/figures_data/spend_by_task.csv`; `python scripts/spend_reconciliation.py` |

### 20b. Added on 27 November 2026 (lead stream B4/L7/B5)

| Item | What | n / interval | File |
|---|---|---|---|
| L7 disclosures | NL forms fetched politely from 10 more insurers' own sites (robots.txt first, 2 s gap, every request logged; 6 sites answered robots.txt with HTTP 403 and were not touched); NL figures on 13 of 61 census cards (was 7 shown + 2 held back); 4,846 values, 1,277 printed-total checks (988 pass, 83 fail, 200 not checkable); every new raw string found on its page (1,171/1,171) | 18 insurers | `reports/W1_scorecard.md` § L7; `data/census/crawl_log_l7.csv` |
| W1 repudiated share | FY2024-25 YTD, 10 insurers: 1.6% (New India) to 16.4% (Cholamandalam MS); supersedes "1.6% to 7.4% across 6" (Niva Bupa is 7.45%, displayed 7.5%) | per-insurer Wilson | `results/w1_scorecard.json` |
| Coverage (28 Nov) | after the 27 Nov crawl: retail individual health 87/691 (12.6% [10.3, 15.3], a floor); active individual life 294/971 (30.3% [27.5, 33.2]); supersedes 71/691 and 265/971 | whole census | `reports/B4_coverage.md` |
| Crawl, 27 Nov | 22 insurers' own sites, 4,742 logged requests, 889 documents; HDFC Life and ICICI Lombard robots.txt 403 again; LIC answered; IndusInd General three 503s, stopped | — | `data/census/crawl_log_{a,b,c}.csv` |
| New specs | 342 parsed (V1 parser), 174 UINs; standalone hospitalisation 265 specs / 137 UINs (agent-judged; 15 not judged) | — | `results/b4_spec_product_lines.json` |
| Field precision, new specs | 39/50 = 0.78 [0.65, 0.87] strict; 45/50 = 0.90 [0.79, 0.96] allowing a left-out cap; agent-checked against full page text, pre-registered seed 20261127 | 50 fields | `results/b4_field_sample.json` |
| Premium tables | 238 tables, 19,105 printed premiums, 20 products (10 new outside HDFC ERGO), 0 against the grain | — | `results/b5_premiums.json` |
| CGHS city tiers | not fetched: cghs.mohfw.gov.in (robots.txt 404, no rules) links no rate files from its home page; the 2025 X/Y/Z lists sit behind its rate-list portal's login page. The basket keeps CGHS 2020 NABH × the user's price level | — | `results/b5_cghs_fetch.json`; `data/census/crawl_log_cghs.csv` |

### 20c. Added on 28 November 2026 (B10): Track A's product evaluations

Synthetic users, bills, letters, households and illustrations throughout; "checked by code" means a second
calculator or Excel written apart from the product, not a person. Rows are in `reports/HEADLINE_NUMBERS.md`,
section "Track A product evaluations, November" (and A6's own section).

| Item | What | n / interval | HEADLINE / file |
|---|---|---|---|
| A0 engine | reads each policy's exclusions (no number moved then; applied to the V1 coverage score on 16 Nov, V1-7b); metamorphic relations 9 → 13, 10 with a mutant test; ICU path under 7 tests; mixed ward + ICU stay priced as all ICU (limitation) | — | N-A0-1, G6b; `reports/A0_engine_fixes.md` |
| A0b engine rules (27 Nov) | road ambulance as List I item 67 unless the policy states a benefit (L8(b)); 660 frozen keys would change in 83 cases, flagged not re-keyed; non-payable citation the 2020 list (2024 has none, L8(d)); Annexure 30 still in force (L8(e)); L9 not settled, range kept | 660 cases | E4; `reports/A0b_engine_rules.md` |
| A2 My policy | 30 / 30 synthetic users exact, 157 / 157 schedule fields, 30 / 30 estimates reconciled (second calculator); hand check C2 30 / 30 within Rs 1; re-run after Excl02 unchanged (repudiated rooms 6 → 15) | 30 users | N-A2-1, N-C2-1, E6 |
| A4 My claim | first untuned run pays exact 26 / 140; after dev-set fixes and the Excl02 re-run 140 / 140, wrongful found 116 / 117, F1 0.996 [0.986, 1.000] (*superseded 28 Nov*, keyword reference); with the owner's medical match (reference calculator and engine both; E5b) 140 / 140, wrongful found 115 / 116, F1 230/231 = 0.996 [0.986, 1.000], the one moved case C098 (gallstones inside a 24-month list naming 'gallstone') repudiated by both; image path: OCR + rules 5 / 3 / 4 of 20 (11 Nov), Flash-Lite on the image 16 / 16 / 14 (default since 27 Nov) | 140; 20 per quality | N-A4-0, E5, E5-F1, E5b, E5b-F1, N-A4-OCR, N-A4-IMG |
| A5 Appeal | 450 model letters: 0 / 450 delivered with a violation, 12,163 / 12,163 figures traced; first-draft real errors Haiku 1 / 150, Sonnet 0, Opus 0 (owner's reading); C7 read 16 / 30 fine, 8 wrong argument, 6 wrong fact, both recurring faults fixed (0 in 27 regenerated letters, deterministic check); live model Haiku 5.5 at $0.0016 a letter; fact-lock F1 0.997; claim number F1 1.000 (synthetic) | 450; 30; 46 | N-A5-1, N-C7-1..4, N-A5L-1, N-A5-FL, N-A5-CN |
| A1 voice | 30 real clips (15 en, 15 hi): Sarvam 24 / 30 → **28 / 30** [0.79, 0.98] after the number-word fix; Whisper large-v3 20 → 24 / 30; voice adaptation (whisper-medium + LoRA on synthetic speech of common questions): script WER 0.191 → 0.058 (−0.133 [−0.207, −0.067]), 24 → 27 / 30, gain all on Hindi; still behind Sarvam + normaliser (28 / 30, WER 0.029), which stays the product path | 30 clips | N-A1V-1, N-A1-15, N-V-1..N-V-6 |
| A1 advisor | eligibility on the merged facts: 94 / 100 synthetic profiles have one policy meeting every condition; premiums for 0 of 110 candidates; pilot 18 / 18 replies passed the lock. **Step 5 (synthetic, pre-registered):** neither orchestrator (Haiku 5.5, Sonnet 5.5) passes P1-P10, so the template stays the default; shortlist out-of-pocket 100 / 100 v. an independent script; "not eligible" F1 0.975; slot accuracy template 0.659, Haiku 0.970, Sonnet 0.964; explainer accuracy 0.740 / 0.975 / 0.979; violation rate before the lock 4.4% / 3.6%; the lock on natural first attempts F1 0.280 (332 false alarms on quoted clause figures), on planted faults 960 / 960; $16.87. **v2 (after the prompt fix):** Haiku 5.5 fails P3 (slots 0.914), P4 (38 / 50) and P7 (112 / 150). **v3 (after the sex fill and the scenario route; current decision):** Haiku 5.5 passes P1-P5, P7 and P10 (slots 0.989, task success 48 / 50, report described 50 / 50, scenario 0.978) and fails P6 (field + Hindi 0.523; template 0.432), P8 (abstention F1 0.444, P 0.289, R 0.953) and P9 (consistency 0.894), so the template stays the default and the model is opt-in; the P6 drop is shared by the template, and the post hoc audit traces it to the keyword router (109/250 v3 wordings reach the field), not the gold; $1.30 | 100 profiles; 50 dialogues; 350 × 3 questions (v2 350 × 3; v3 500 × 3) | N-A1-P1, N-A1-P2, N-A1-1..N-A1-14, N-A1-16..N-A1-27 |
| A3 Terms to watch | market flags on 18 of 123 in-patient policies (27 flags); ~~on the 110 (L6): 16 of 110 (24 flags)~~ **current (28 Nov, AREG re-parse; the screen's market is the 110 since `3f2704e`): 18 of 110 [0.106, 0.244], 26 flags; 20 of 123, 29 flags**, no flag on a shared spec moves; dicey-wording flags: 0 shown as flags, every kind "possible" and provisional (no human-CV threshold supported) | 123 | N-A3T-1, N-A3T-2, N-B6-12 |
| A6 My policies | 100 / 100 synthetic households and 411 / 411 basket claims exact against an independent calculator; upload reader F1 1.00 on its own layouts, 0.36 (health) and 0.46 (life) on wordings it was not written for | 100 | N-A6-1, N-A6-2 |
| A7 ULIP true cost | IRR v. Excel 14 / 14 within 1e-7; parser round trip 126 / 126 synthetic illustrations; no real benefit illustration obtained | 14; 126 | N-A7-1..3; `reports/A7_ulip.md` |

### 20d. Added on 28 November 2026: examiner review (`reports/REPORT_REVIEW_RESPONSE.md`)

- A2 (28 Nov): of 80 sampled health awards, 11 allow the disputed deduction to be recomputed (1/30 corpus-wide, 10/50 deduction-mention). Engine agrees within Rs 1 with the insurer 5/11 and the Ombudsman 5/11. Classes: fact/medical 17, amounts without rule 19, rule not in engine 13, procedural/settled/closed 10, merged records 8, gate only 2. No UIN in any award. Source: results/a2_awards_engine_check.json. (RAW)
- D1 to D5 numbers used in the paper edits, each from `results/review_rd.json`: Rs 212,850 with differential billing "no"; Rs 169,250 / Rs 148,275 / Rs 20,975 (Fig 7.2 variant); 30 of 32 order clauses readable, deductible first in 30/30; 18 of 300 test keys under the wording order; 146 = 68 + 37 + 23 + 18 Annexure I items; 24 of 110 standalone products offer a consumables cover; 8 top-up specs (`data/reference/cover_types.csv`). (RD)
- *Superseded by §20e (final reference list after [1] is deleted).* New references for the paper: [24] Master Circular on Protection of Policyholders' Interests 2024, Ref. IRDAI/PP&GR/CIR/MISC/117/9/2024, 5 Sep 2024, p. 135, local copy; [25] insurancesamadhan.com home page, accessed 2026-11-28T01:40:53Z (RF); [26] τ-bench, [27] self-consistency, [28] chain-of-verification, to be verified by the owner (RJ; RJ numbered them [24] to [26]).
- Correction for Section 5.6: the demo's precedents are BM25, not RRF (RF, F1).

### 20e. Added on 28 November 2026: owner answers applied (final assembly, `lead/final`)

Sources: `reports/review/OWNER_AV3.md`, `OWNER_AREG.md`, `OWNER_AMISC.md`, `OWNER_AFIG.md`, `OWNER_AHF.md`, `RENC.md`;
HEADLINE section "Owner answers of 28 Nov 2026 applied". All synthetic; $0.

- **Key sets, split by section (owner, 28 Nov, answering the lead).** Section 7.2 model accuracy (text, Table 7.1,
  Table 7.1b, Figure 7.4) and the C3 manual check lead with **v2_wait**, because the stored B3 prompts and the C3 kit
  gave the sum-insured cap first; **v3** (wording order) is given beside, with the 282-unmoved-claim figure (every arm
  identical on the 282). The engine (Section 5.3, Figure 5.2), the gate (7.4, Table A.3), A2/A4/A6, Section 7.5 and
  the product use **v3**. v1, v2_both and v3_both go in Table A.4.
- **Wording order (v3)** (`results/b3_rekey_order.json`): keys higher on B3 test 18/300 (+Rs 3,900 to +Rs 1,00,000),
  dev 5/60, hard 20/100, B7 5/200. B3 on v3 (`results/b3_review_grid_v3.json`, `results/b3_rescore_v3.json`): Fable
  5.2 93.7% [90.3, 95.9] direct, 93.3% CoT, 93.3% PAL; Opus 5.5 PAL 92.0% [88.4, 94.6]; on the 282 unmoved claims
  99.6% / 99.3% / 99.3% / 97.9% (= v2_wait); 944 of 1,080 stored answers on order-moved claims give the cap-first key, 6
  the wording key; 48 of 55 McNemar pairs significant (as v2_wait); pass^3 Opus 5.5 PAL hard 86% [77.9, 91.5]; stress
  highest 79%. Sonnet 5.5 direct 91.7 / 71.3 / 66.7% by effort (`results/review_b3_stats_v3.json`).
- **C3 on v3**: 37 of 40 [80.1, 97.4] (`results/b3_handcalc_v3.json`); 00345, 00817, 00847 differ because both authors
  followed the kit's cap-first order. Main C3 figure stays v2_wait 40/40.
- **Gate and Section 7.5 on v3**: 84 of 105 incorrect drafts flagged, 0 of 95 correct; 72.7% [59.8, 82.7] (Haiku 4.5
  drafts), 88.0% [76.2, 94.4] (Gemini 2.5 Flash-Lite); CoVe false alarms 22% to 34%; Gemini judge −26 / −28 points
  (`results/b4_rescore_v3.json`). Structural errors T21 2/18, T07 0/62, T14 10/10 (`results/gate_error_types_v3.json`).
  October-generator gate study unchanged (704/704; 105/109/161/171 of 176; `results/gate_interval_position_v3.json`
  gives the same counts as `_v1icu.json`, which Figure 7.5 keeps). Examiner's top-up case Rs 7,00,000 on any policy;
  demo icu_high_value Rs 4,81,663.66.
- **June 2020 circular** (IRDAI/HLT/REG/CIR/151/06/2020, held, `results/review_areg.json`): clause 4 (associated
  medical expenses exclude pharmacy and consumables, implants and devices, diagnostics), 6 (differential billing) and
  7 (ICU charges) on p. 1, clause 8 (products filed from 1 Oct 2020, renewals from 1 Apr 2021) on p. 2; reference [28]
  in the final numbering (AREG's [29]). Spared heads read from 20 of 130 wordings (18 of 110); ICU carve-out in 5
  documents; 17 of 110 carry the differential-billing clause (RD); 16 of 300 test answers would be higher under clause
  7 (not applied: owner decision 28 Nov, clause 7 is not applied to records silent on ICU, the warning stays); gate interval Rs 1,48,274.50 to Rs 2,12,850.50.
- **Hand checks (owner §1, AMISC; `OWNER_NOTE_HANDCHECKS.md`, 28 Nov):** C3 and C4: both authors worked the items
  independently and by hand, then adjudicated their differences. The record is the owner's statement L2 (26 Nov), which
  is final (`docs/PERMISSIONS.md` §8). The sheets' disease words ("calculus" and the others) mean the disease; both
  authors applied this when they adjudicated 00093 and 00003 (settled). The one limitation: rule design. Neither
  author wrote engine code by hand (coding agents under the authors' direction), but the authors set the rules the
  engine follows; the check is independent of the engine's arithmetic and implementation, not of its rule design. A2
  award classification: single annotator, a coding agent (agent RAW); no kappa.
- **Latency (AMISC):** LLM latency on the B3 runs not measured (batch); 22 Oct pilot medians per call 6.05 s Haiku 4.5,
  6.75 s Haiku 5.5, 7.55 s Sonnet 5.5, 10.8 s Opus 5.5 (`results/llm_latency_stored_runs.json`). Fable 5.2 structured
  JSON: not run (no API credit).
- **Front matter (owner §4, AMISC):** title "Bima Sahayak: Policy-Grounded Computation and Verification for Indian
  Health-Insurance Claims"; AI-assistance statement (P102); repository private, available on request, tag "[TAG]".
- **Figure 1.1:** 32,655 health-insurance complaints received by the Insurance Ombudsmen in 2024-25 (CIO Annual Report
  2024-25, Statement H2, report p. 40; all lines 53,102, Statement L1G1H1, p. 34). The report's 3.26 crore, 8%, 53,184
  and 71% were dropped: none is in any document on disk (search of 28 Nov). Reference [1] (IRDAI Annual Report) is
  deleted and every later citation number falls by one.
- **Final reference numbers (after deleting [1]):** [23] Master Circular on Protection of Policyholders' Interests
  2024; [24] Insurance Samadhan; [25] τ-bench (Yao, Shinn, Razavi, Narasimhan; ICLR 2025; arXiv:2406.12045); [26]
  self-consistency (Wang et al.; ICLR 2023; arXiv:2203.11171); [27] chain-of-verification (Dhuliawala et al.; Findings
  of ACL 2024; 2024.findings-acl.212; arXiv:2309.11495); [28] IRDAI 151/06/2020. Author lists checked against arXiv
  on 28 Nov (AMISC).
- **RENC (O1c):** legal encoders with the B6 recipe scored macro-F1 0.283 (InLegalBERT) and 0.264 (Legal-BERT) on the
  186 human test clauses, against 0.347 for the shipped ModernBERT-large; neither found any of 7 hidden-limitation
  positives (N-B6-16).
- **Figures (AFIG, final assembly):** `scripts/make_report_figures.py` draws all 12 figures, Indian grouping and "Rs";
  Figure 7.4 bars v2_wait with v3 markers, Figure 5.2 in the wording order (`docs/paper/end_sem/figures/README.md`).
- **Number format (owner, 28 Nov):** Indian digit grouping and "Rs" in all new paper text, matching the figures.
- **Owner decisions (28 Nov, later):** clause 7 of the June 2020 circular is not applied to records silent on ICU stays (warning kept); the corpus release stays as published for now (N3).
- **Local open models (RSLM, O1c):** Qwen2.5-7B-Instruct (4-bit, greedy, same prompts) agreed on 12.7% [9.4, 16.9] of the 300 B3 test claims with PAL and 3.3% with direct answers (10.3% PAL in the current order); Mistral-7B-Instruct-v0.3 1.0% / 0.0%; Phi-3.5-mini 0.3% direct, PAL 2.0% [0.9, 4.3] (6/300; 7/300 on v3) (`results/b3_local_slm.json`).
- **Care Health documents:** the 4 "unclear" Care documents stay unclassified (owner §5 item 6); P23 as written.
- **Matcher vocabulary:** "MRD charges", "N-95 mask", "Respirometer", "Food charges" not matched; no change (owner §5
  item 5); stated as a limitation.

### 21. Added on 18 November 2026 (Track B): R6 silver PolicySpecs and the spec product-line check

**R6 design** (`docs/BUILD_PLAN.md` R6; `scripts/build_r6_kit.py`): 25 policy
wordings chosen at seed 20261118 before any extractor output was read,
stratified by how many fields V1 found (0-3: 8, 4-6: 9, 7+: 8) and
round-robin over insurers (`tools/r6/selection.json`). 15 fields
(`docs/POLICYSPEC_ANNOTATION_GUIDE.md`), each with a verbatim quote and page.

| Item | What | n / interval | File |
|---|---|---|---|
| Annotator A | Claude, in the owner's Cowork session (16 Nov), five helper sessions of five policies; read the PDFs via `pdftotext`; blind to B and to every parser output; 240 of 375 values filled, 27 with an empty quote (co-pay 0 / "none", cataract "none") | 25 policies | `tools/r6/annotator_a.json`, `annotator_a_NOTES.md` |
| Annotator B | Gemini 2.5 Flash via OpenRouter, temperature 0, guide + PyMuPDF page text; $0.38 (ledger `B5_r6_annotator`); 276 of 375 filled, 47 with the quote "unknown" | 25 policies | `tools/r6/annotator_b.json`, `scripts/run_r6_annotator_b.py` |
| Non-hospitalisation policies in the 25 | p02 Care Group Secure, p03 Niva Bupa Saral Suraksha Bima, p08 Care Secure (personal accident), p04 Oriental drone policy (found by annotator A); also p06 Care Student Explore (travel, removed 16 Nov) and p17 Star Group OPD Care (out-patient) | — | `results/spec_product_lines.json` → `r6_policies` |
| Scoring rule | fixed before the first run, two amendments after it with reasons; sets all25, **hosp21** (headline: without p02, p03, p04, p08), hosp19 (also without p06, p17); views U (strict) and N (unquoted 0 / "none" on co-pay and cataract counts) | — | `docs/R6_SCORING.md` |
| Anchoring (v2) | A 203/240 (27 empty quotes, 10 table quotes not found); B 195/276 (47 placeholder quotes, 29 not on the stated page, 15 of them one page later, 5 number not in quote). v1 (`anchor()`): A 163, B 170 | — | `results/r6_compare.json` → `anchoring` |
| Agreement before review, hosp21 | cell agreement **U 0.648 [0.568, 0.714]**, **N 0.708 [0.638, 0.768]**; value agreement (cells where either gave a value) U 0.573 [0.480, 0.652], N 0.646 [0.563, 0.718]. Outcomes (N): 168 agree on a value, 55 both "not stated", 61 one-sided, 17 disagree, 14 unanchored | 315 cells, 21 policies; policy-cluster bootstrap | same → `agreement.hosp21` |
| Agreement, other sets | all25 U 0.624 [0.555, 0.683], N 0.685 [0.624, 0.741]; hosp19 U 0.646 [0.561, 0.719], N 0.712 [0.635, 0.779] | 375 / 285 cells | same |
| Lowest-agreement fields (hosp21, N) | cataract sub-limit 5/21, co-pay % 11/21, exempt heads 12/21, room limit 14/21, maternity 14/21 | 21 each, Wilson in file | same → `per_field` |
| Parser v. pre-review silver, hosp21 | **U: P 0.788 [0.726, 0.845] (n 99), R 0.524 [0.430, 0.614] (n 149); N: P 0.822 [0.769, 0.874] (n 118), R 0.577 [0.491, 0.665] (n 168)**. Provisional: cells the annotators disagree on are left out until the owner's review. *Superseded by section 22 (scored against the silver after the review, HEADLINE N-R6-8b, N-R6-10)* | policy-cluster bootstrap | same → `parser.hosp21` |
| Parser v. each family alone, hosp21, N | v. annotator A (Claude): P 0.744 [0.673, 0.810], R 0.552 [0.478, 0.625]; v. annotator B (Gemini): P 0.782 [0.722, 0.841], R 0.562 [0.486, 0.638] | — | same |
| Parser weak spots (hosp21, N) | room limit P 1/9 (5 of the misses are a room category the parser filled where neither annotator found a room limit stated); ICU R 0/7; exempt heads R 0/5; proportionate deduction R 5/16 | Wilson in file | same |
| C1 review page | 161 items: 141 undecided cells (one-sided, disagree or unanchored in either view; 30 of them on the four non-hospitalisation policies, optional) + 20 agreed cells at seed 20261118; about one minute each | — | `tools/r6/review.html`; importer `scripts/import_r6_review.py` |
| Specs that are not hospitalisation products | of 130: 110 standalone hospitalisation; 8 not hospitalisation (4 personal accident, 3 out-patient, 1 drone); 8 add-ons; 3 narrow (2 surrogacy, PM-JAY); 1 home-and-health package. UIN codes: HLIP 98, HLGP 15, HLIA 7, PAIP 2, PAGP 1, none 7. Agent-judged. ~~V1-1 not restated (owner asked first)~~ superseded 27 Nov: restated on the 110 (owner decision L6) | 130 specs | `results/spec_product_lines.json`; `python scripts/check_spec_product_lines.py` |
| V1 on the 110 standalone hospitalisation products (L6, 27 Nov) | clarity 110/110, mean 69.09 (28.0–97.0); coverage 32/110 (29.1% state a room-rent rule), mean 59.66 (37.4–80.0), 11 distinct, tau-b v. basket B +0.921; no definitions section 78 (70.9%), dangling reference 49, discretionary 42, standard exclusion without code 33; portability clause 68/110. Was, on 133: 133/133, 69.07; 35/133 (26.3%), 60.63; 93 (69.9%); 69/133 | 110 | `results/v1_scores.json`; `reports/L6_library_restated.md` |
| Eligibility facts in the wordings (27 Nov) | of the 110: any entry age 13 (11.8%), sum-insured options 11 (10.0%), maternity cover determined 90 (81.8%: 60 excluded, 19 base, 11 optional), maternity wait 7, maternity sub-limit 3. Precision 46/47 (0.979 [0.889, 0.996]) on a fixed-seed sample after fixes; 40/49 before. Agent-judged | 110; 47 | `results/eligibility_facts.json` |

---

## Questions

**Q1. Which model family does A2's extractor use?** Google Gemini
(gemini-2.5-flash-lite), on the evidence of the runner's default
(`scripts/run_a2_llm.py`), the docs, and a cost per document ($0.00060) that
matches flash-lite's measured price. **The run file itself records no model**,
so this is inferred, not recorded. For R6: annotator B "a different family"
must then not be Gemini if A2 is to be graded independently; a Claude
annotator A shares no family with a Gemini extractor.

**Q2. B4: was the +38 to +42 point gate effect measured on the same 100
claims for every condition?** Yes. All 14 arms in
`runs/b4_scaled/results.json` hold the same 100 claim ids, and within a
generator every rung checks the identical draft. Paired differences
(deterministic gate minus each rung; percentile bootstrap over claims, 10,000
resamples, seed 0; correct = within ₹1):

| Generator | Gate − … | Δ | 95% CI | gate-only right / other-only right |
|---|---|---|---|---|
| Anthropic | none | +0.38 | [+0.28, +0.48] | 38 / 0 |
| Anthropic | self-consistency | +0.32 | [+0.22, +0.42] | 35 / 3 |
| Anthropic | chain-of-verification | +0.30 | [+0.19, +0.41] | 36 / 6 |
| Anthropic | judge @ Claude | +0.38 | [+0.28, +0.48] | 38 / 0 |
| Anthropic | judge @ Gemini | +0.65 | [+0.56, +0.74] | 65 / 0 |
| Anthropic | line-item gate | −0.03 | [−0.10, +0.04] | 5 / 8 |
| Google | none | +0.42 | [+0.32, +0.52] | 42 / 0 |
| Google | self-consistency | +0.32 | [+0.21, +0.43] | 36 / 4 |
| Google | chain-of-verification | +0.51 | [+0.41, +0.61] | 51 / 0 |
| Google | judge @ Claude | +0.42 | [+0.32, +0.52] | 42 / 0 |
| Google | judge @ Gemini | +0.71 | [+0.62, +0.80] | 71 / 0 |
| Google | line-item gate | −0.06 | [−0.11, −0.02] | 0 / 6 |

`reports/05`'s intervals ([+29, +47], [+32, +52]) used seed 11; the repo's own
`paired_bootstrap_diff` at seed 0 reproduces the figures above exactly.
**Caveat:** when the gate flags a draft, the runner substitutes the engine's
answer (`scripts/run_b4_scaled.py` L232–233), which is the ground truth. These
Δ figures are therefore an **oracle-repair upper bound**. What the paper
reports is detection, with Wilson intervals, by checker (Claude drafts;
Gemini drafts):

| Checker | Detects wrong drafts | Flags right drafts |
|---|---|---|
| Deterministic gate | 38/53 (71.7%); 42/48 (87.5%) | 0/47; 0/52 |
| Chain-of-verification | 46/53 (86.8%); 39/48 (81.3%) | 12/47 (25.5%); 19/52 (36.5%) |
| Self-consistency | 22/53 (41.5%); 29/48 (60.4%) | 13/47 (27.7%); 27/52 (51.9%) |
| Judge, same family | 0/53; 16/48 (33.3%) | 0/47; 30/52 (57.7%) |
| Judge, other family | 17/53 (32.1%); 1/48 (2.1%) | 28/47 (59.6%); 0/52 |
| Line-item gate | 42/53 (79.2%); 48/48 | 46/47 (97.9%); 52/52 |

Source: `results/b4_gate_detection.json` (`python scripts/b4_gate_detection.py`, no API).

**Q3. A3 ContractNLI: which encoders, and absolute scores with intervals?**
The "helps 4 of 4 encoders, adjusted p = 0.0062, n = 415" result is from the
**life** ladder (`reports/07`, `results/a3_life.json`). On health only
InLegalBERT ever had a +ContractNLI arm. What the life result is:

- "4 of 4" is the sign of the macro-F1 point difference; **none of the four
  macro-F1 intervals excludes zero**: bert-base +0.043 [−0.020, +0.127],
  legal-bert +0.021 [−0.029, +0.085], InLegalBERT +0.026 [−0.049, +0.121],
  ModernBERT +0.036 [−0.027, +0.108].
- "Adjusted p = 0.0062" is a BH-adjusted McNemar on **accuracy**, with the
  three seeds pooled as n = 1,245 (the same 415 items counted three times),
  significant for 3 of 4 encoders (bert-base p = 0.92); each of those three is
  individually significant on only one of three seeds. Pooling seeds this way
  overstates the evidence; the per-seed or seed-averaged test is the right one.

Absolute scores (seed mean, award-clustered 95% CI, 10,000 resamples):

| Life arm (n = 415, 134 awards) | macro-F1 [CI] | accuracy [CI] | per-seed macro-F1 |
|---|---|---|---|
| ModernBERT-large + CNLI | 0.676 [0.622, 0.729] | 0.820 [0.791, 0.850] | 0.673, 0.685, 0.672 |
| ModernBERT-large | 0.641 [0.584, 0.696] | 0.792 [0.758, 0.826] | 0.639, 0.616, 0.668 |
| InLegalBERT + CNLI | 0.634 [0.582, 0.683] | 0.789 [0.758, 0.821] | 0.653, 0.609, 0.641 |
| legal-bert + CNLI | 0.632 [0.575, 0.688] | 0.796 [0.765, 0.828] | 0.641, 0.637, 0.619 |
| legal-bert | 0.612 [0.560, 0.662] | 0.770 [0.738, 0.801] | 0.601, 0.616, 0.619 |
| InLegalBERT | 0.608 [0.558, 0.656] | 0.765 [0.731, 0.799] | 0.573, 0.591, 0.660 |
| bert-base + CNLI | 0.591 [0.541, 0.642] | 0.757 [0.723, 0.791] | 0.592, 0.580, 0.600 |
| bert-base | 0.548 [0.508, 0.586] | 0.757 [0.722, 0.792] | 0.569, 0.566, 0.509 |

| Health arm (n = 353, 99 awards; **includes the 212 leaked**) | macro-F1 [CI] | accuracy [CI] |
|---|---|---|
| ModernBERT-large | 0.839 [0.791, 0.881] | 0.874 [0.841, 0.906] |
| InLegalBERT + CNLI | 0.828 [0.783, 0.871] | 0.870 [0.836, 0.902] |
| InLegalBERT | 0.795 [0.748, 0.839] | 0.849 [0.815, 0.883] |
| bert-base | 0.774 [0.720, 0.827] | 0.835 [0.796, 0.873] |
| legal-bert | 0.774 [0.714, 0.832] | 0.840 [0.799, 0.878] |

Health ContractNLI effect (InLegalBERT + CNLI − InLegalBERT): accuracy
+0.021 [+0.008, +0.035], McNemar adjusted p 0.18 on the full set; macro-F1
+0.059 [+0.009, +0.109] on the clean 141. These intervals are slightly
different from `reports/02`'s (which resampled per seed); both are
award-clustered.

**Q4. B1: what is the relevance proxy, and how was it validated?** Graded on
the sets of denial grounds pleaded in the two awards, as extracted by a regex
classifier from the truncated premise (`src/bima/models/retrieval.py`
`relevance`, `JACCARD_THRESHOLD = 0.5`): **2** if the ground sets are
identical, **1** if their Jaccard overlap is ≥ 0.5, **0** otherwise (or if
either is empty). Outcome is not used. **It was never validated against human
judgement**: no annotated relevance set exists, and the ground classifier is
tested only on constructed sentences. The only control is the random baseline
(nDCG@10 0.2875), needed because 41.2% of the corpus counts as relevant to the
average query (70% of awards plead exactly one ground).

**Q5. The synthetic bills: how many in each experiment, and any reuse across
tuning and testing?** Counts are in item 5. **Yes, reused:** every experiment
draws from the same seed-11 sequence, so the sets are nested (12 ⊂ 26 ⊂ 100 ⊂
150 ⊂ 200). There is no separate tuning set. Changes made after looking at
outputs on claims that later became test claims: A1's per-method token limits
(PAL truncated at 1,800; gpt-5-nano empty at 250), the PAL sandbox's allowed
imports, the discarded first cross-provider A1 run, B4's line-item prompt
("≤ 12 words" reasons, 8,000-token cap) after "one probe truncated", the
gate's exempt-head refinement and MR2/MR8 rewrites (on the 200-claim study
set), and A1 paraphrases v1–v4 (written after the n = 12 run). Whether the
**prompt wording** itself was tuned on these claims is not recorded. The
honest framing: the LLM experiments have no held-out tuning set, and their
debug claims are the first claims of every test set.

### 22. Hand checks (imported 26 Nov from the hub, superseded; re-imported 27 Nov from the record page)

**Provenance (owner's statement, 26 Nov 2026, lead prompt L2):** "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." In the paper: hand-check labels were made by hand by the two authors; R6 annotators A (Claude) and B (Gemini) are model annotators. Record: the page "Bima Sahayak Hand Checks" (artifact `4pT9833wD9sJ1ZycruZdGJ`), exports in `tools/` (L3). C3 and C4 have two annotators (Daksh, Amey); C1, C2 and C7 one (Daksh). Minutes were not recorded. C5, C6 and C8 were dropped (section 18). The hub-based import of `387f786` is superseded (rows kept below, marked).

| Item | What | n / interval | File |
|---|---|---|---|
| C1 (R6 review), record page | 161 items reviewed (131 required); audit of 20 agreed cells: **2 not confirmed (0.10 [0.028, 0.301])**; silver after review 265 values, 110 "not stated", 0 undecided; every cell's value in `results/r6_silver_reviewed.csv` | 375 cells | `results/r6_review.json`, `reports/R6_review.md`, `tools/r6/r6_review_Daksh.csv` |
| C1 parser score, record page | v. silver after review, hosp21: **P 0.741 [0.656, 0.818], R 0.514 [0.441, 0.585]**; all25 P 0.728 / R 0.506; hosp19 P 0.764 / R 0.539; per field in `reports/R6_review.md`; annotator A (Claude) P 0.937 / R 0.845, B (Gemini) P 0.900 / R 0.771 | policy-cluster bootstrap | same |
| C1 F1 (28 Nov, from counts) | v. silver after review, hosp21, micro over 15 fields: **parser 0.607** [0.542, 0.670] (TP 126, FP 44, FN 119), **A (Claude, a model) 0.888**, **B (Gemini, a model) 0.831**; macro 0.563 / 0.874 / 0.825; weakest parser fields exempt heads 0.000, ICU 0.133, room limit 0.240 | policy bootstrap, 1,000 | HEADLINE N-R6-10; `results/r6_review.json` → `sets.*.*.f1` |
| C3, record page (**superseded 28 Nov by the next row** for the judgement notes; the submitted-figure counts stand) | **Daksh 40 / 40 and Amey 40 / 40 agree with the engine within Rs 1** (each Wilson [0.912, 1.0]); the two agree with each other on 40 / 40; no disagreement to settle; 5 claims carry a judgement note for the two to confirm together. Four claims (00093, 00199, 00214, 00626) are flagged as an **ambulance-rule ambiguity** (owner, 27 Nov: flagged, not re-keyed): under L8b (`lead/engine`) their engine payable would change; both people kept the ambulance line as payable, as the frozen key does. **Without them: each 36 / 36** (Wilson [0.904, 1.0]) | 40 claims x 2 | `results/b3_handcalc.json`, `reports/B3_handcalc.md`, `tools/handcalc/results_{daksh,amey}.csv` |
| C3 adjudicated (28 Nov 2026; Daksh and Amey, adjudication page; against the frozen key, **superseded 28 Nov by the next row** for the engine comparison; the verdicts stand) | The five judgement notes: **4 confirm, 1 differ**. **Engine v. the adjudicated answer 39 / 40** (Wilson [0.871, 0.996]); without the ambulance-rule claims 36 / 36 ([0.904, 1.0]). Differ: `B3-20261111-00093`, both read the waiting-period list as disease names (cholelithiasis is a calculus; 8 of 24 months served): repudiated, 0.00 v. the engine's 119,760.00. **In the paper:** say "each author's figures matched the engine on 40 / 40; after joint adjudication the engine matched on 39 / 40, the one difference a rule-reading question (keyword v. medical matching of the waiting-period list)" (superseded: see the next row for the wording after the owner's decision). Finding and what a medical reading would move: HEADLINE N-C3-2, `docs/LIMITATIONS.md` Track A My claim item 14 | 40 claims | HEADLINE N-C3-1c; `results/b3_handcalc.json` → `adjudication`; `reports/B3_handcalc.md` |
| C3 on the medical keys (28 Nov 2026; owner decision: match the waiting-period list and sub-limits medically, fixed cited table) | **Engine v. the adjudicated answer 40 / 40** (Wilson [0.912, 1.0]) with the waiting period re-keyed (00093 now matches, 0.00); **40 / 40** with sub-limits too: 00003 confirmed at 45,000.00 under the medical sub-limit (owner, RUN_NEXT_28NOV item 1; both notes give it); the rule that decides 00093 and 00003 (the sheets' disease words mean the disease) is settled: both authors applied it when they adjudicated them (`OWNER_NOTE_HANDCHECKS.md`). *Superseded 28 Nov (N-C3-1e):* 39 / 40 ([0.871, 0.996]) with sub-limits too; the one difference was `B3-20261111-00003`, engine 45,000.00 under the medical calculus sub-limit v. the adjudicated 112,900.00, which both people *confirmed* because their sheet stated a word test for sub-limits; both notes give 45,000.00 as the medical figure. Each person's submitted figure: 39 / 40 (wait re-keyed), 38 / 40 (both). **In the paper:** "each author's figures matched the engine on 40 / 40 under the rules as printed; after the waiting-period list was matched medically (an ICD-10-cited table), the engine matched the adjudicated answer on 40 / 40; matching sub-limits medically too, which the sheets had stated as a word test, also gives 40 / 40 (00003 at 45,000.00, the figure both notes give)" | 40 claims | `results/b3_handcalc.json` → `v2`; `reports/B3_handcalc.md` → Medical match; HEADLINE N-C3-1d |
| C2 | A2 "My policy" v. the hand check: **30 / 30 within Rs 1** (Wilson [0.886, 1.0]); 30 / 30 with the independent calculator; four differences of 4-5 paise | 10 users x 3 rooms | `results/a2_handcheck.json`, `reports/A2_handcheck.md` |
| C7 Part 1 | 30 delivered model letters: **16 fine, 8 wrong argument, 6 wrong fact**; faults: co-pay share called "unexplained" 8, engine figure given to the insurer 6 | 30 | `results/c7_letter_review.json`, `reports/A5_letter_review.md` |
| C7 Part 2 | the lock's 15 first-draft rejections: **1 real error, 14 the lock's mistakes** (session's earlier reading 2 v. 13; differs on R03) | 15 | same |
| C7 after fixes | 27 letters regenerated (3 scenarios now repudiated on Excl02): both faults 0 in first drafts and delivered letters, 0 lock violations; deterministic checks, not re-read by a person. Live model Haiku 5.5 passes the pre-registered criteria on 46 letters at $0.0016 a letter | 27; 46 | `results/a5_live_letters.json`, `reports/A5_live_letters.md`, `reports/A5_live_prereg.md` |
| ~~C1 (hub)~~ superseded | audit 1/20; silver 254/119/2; parser hosp21 P 0.752, R 0.529; A 0.950/0.871, B 0.885/0.771 | — | `387f786`: not the record (L3) |
| ~~C3 (hub)~~ superseded | 40/40, one reader, "minutes are the kit's estimates" | — | `387f786`: not the record (L3); minutes were estimates filled in by the converter, not measured |
| ~~C2, C7 (hub)~~ superseded | answers converted for Track A's importers | — | replaced by the record-page exports and the rows above |
| C4 labels (**superseded 27 Nov**: one-reader hub set; see C4 two annotators below) | 300 clauses (102 dev, 198 test), one labeller; prevalence: undefined term 16%, ambiguous 6%, not a clause 4.7%, discretionary 4%, hidden limitation 2.7%, conflicting 0 | 300 | `data/benchmarks/b6/gold.json`, `results/b6_gold.json` |
| C4 classifier (**superseded 27 Nov**: hub labels; see below) | B6 ModernBERT-large (mean of 5 seeds) on the human test set: macro-F1 0.368 (4 flags with positives); Claude pre-labels 0.399; Gemini 0.280. No flag reaches 0.80 precision on human dev with >= 10 predictions, so no display threshold | 198 test / 102 dev | `results/b6_gold_scores.json`, `scripts/score_b6_on_gold.py` |
| Not done (**now done, 27 Nov**, rows below) | LLM zero-shot baseline for B6 (planned within the $1.46 left in `B6_termrisk`); rule-detector baseline | — | — |
| C4 two annotators (27 Nov, lead/b6) | Labels by Daksh and Amey, each by hand (owner's statement, L2), record-page exports (L3). Kappa (all 300): ambiguous 0.888 [0.763, 0.977], discretionary 0.774 [0.500, 0.944], undefined term 0.748 [0.593, 0.872], hidden limitation 0.488 [0.148, 0.743], not a clause 0.893 [0.764, 0.976], conflicting 0.0 (one positive). Positive agreement (F1, Amey v. Daksh): 0.895, 0.783, 0.772, 0.500, 0.902. 30 clauses disagree on >= 1 flag (adjudication pending, about 45 to 60 min for the two) | 300 clauses, 87 documents; document-cluster bootstrap for kappa, clause bootstrap (1,000) for F1 | `results/b6_gold.json`, `tools/term_review/adjudication_queue.csv`, `reports/B6_dicey_terms.md` R1 |
| C4 gold (interim; **superseded 28 Nov** by the adjudicated gold below) | Pre-registered rule: per flag, the clauses both agree on; a disagreement excludes the clause for that flag; either person's not-a-clause excludes it (28). Test positives: undefined term 13, ambiguous 6, discretionary 5, hidden limitation 3, conflicting 0 | 183 test clauses | `data/benchmarks/b6/gold.json` |
| B6 classifier on the human test set (interim gold; **superseded 28 Nov**, see below) | Retrained (shipped) model, 0.50: owner macro-F1 **0.359** [0.211, 0.475], weighted 0.324, micro 0.292 (flags with >= 5 positives); pre-registered macro 0.302 [0.167, 0.425], micro 0.276 (4 flags). Per flag F1: ambiguous 0.24, discretionary 0.57, undefined term 0.27, hidden limitation 0.13 (listed separately: 3 positives). First training 0.362 / 0.307. Old 0.368 not comparable | 183 clauses | `results/b6_gold_scores.json`, `scripts/score_b6_on_gold.py` |
| B6 baselines (interim gold; **superseded 28 Nov**) | Sonnet 5.5 zero-shot owner macro 0.397 (micro 0.326; $0.264); Claude Haiku pre-labels 0.354; Gemini Flash-Lite 0.318; rule detectors D1 F1 0.18, D2 0.33 (P 1.00, R 0.20), D3 no positives (21 false flags), D4 0.00. No arm distinguishable | 183 clauses | same; `results/b6_zeroshot_sonnet55.jsonl`, `results/b6_rule_baselines.json` |
| B6 thresholds (interim gold; **superseded 28 Nov**) | 5-fold CV grouped by document over all labelled clauses: no flag reaches 0.80 precision with >= 10 above any threshold in any fold; **no flag supported, every flag "possible" and provisional in A3** (`configs/term_flags.json`, `threshold_set: human_cv`) | 259-268 per flag | same → `item2` |
| B6 silver-dev and A3 | Silver-dev (models' agreement) owner macro 0.830 (first) / 0.840 (retrained); A3's silver-dev thresholds (used until 27 Nov) give 0.341 / micro 0.284 on the human test set (interim gold; adjudicated: 0.333 / 0.343 first training, 0.347 / 0.346 retrained) | 1,311 / 183 (186 adjudicated) | same → `silver_dev` |
| B6 guideline check | "directly or indirectly": both people mark all 11 phrase clauses ambiguous; pre-labels 6/11 (Claude), 4/11 (Gemini); guideline Changes entry, silver relabelled (208 clauses), retrained once (5 seeds, 151 GPU min) | 11 clauses | `docs/TERM_LABELS.md` Changes; report R3 |
| C4 adjudication (28 Nov) | Daksh and Amey settled 34 of the 36 disputed labels on the 30 clauses (24 to 1, 10 to 0); 2 left blank on purpose stay out of the gold for that flag. Kappa and positive agreement above are before adjudication and unchanged | 30 clauses | `tools/term_review/adjudicated.csv`, `adjudication_notes.json`, `results/b6_gold.json`; HEADLINE N-C4-6 |
| C4 gold (adjudicated, 28 Nov) | Positives, test (186 after 12 not-a-clause): undefined term 22, ambiguous 7, discretionary 7, hidden limitation 7, conflicting 0; dev (90): 12, 12, 5, 2, 0; all (276): 34, 19, 12, 9, 0 | 198 / 102 / 300 | `results/b6_gold.json` → `gold_per_flag`; N-C4-3b |
| B6 classifier on the human test set (adjudicated) | Retrained (shipped), 0.50: macro-F1 **0.347** [0.229, 0.435], weighted 0.358 [0.268, 0.453], micro **0.346** [0.258, 0.426] over the 4 flags with >= 5 positives (ambiguous, discretionary, undefined term, hidden limitation; the owner's and the pre-registered sets now coincide; conflicting (0) listed separately). Per flag TP/FP/FN, P, R, F1: ambiguous 4/25/3, 0.14, 0.57, 0.22; discretionary 5/5/2, 0.50, 0.71, 0.59; undefined term 20/64/2, 0.24, 0.91, 0.38; hidden limitation 2/11/5, 0.15, 0.29, 0.20. First training 0.348 / 0.361 / 0.350 | 186 clauses; clause bootstrap (1,000); document-cluster macro [0.226, 0.453] | `results/b6_gold_scores.json` → `item1.primary/test`; `scripts/run_b6_human_eval.py`; N-B6-8b to 10b |
| B6 classifier on the human dev set (adjudicated; descriptive) | Retrained, 0.50: ambiguous 8/12/4, P 0.40, R 0.67, F1 0.50; discretionary 4/0/1, 1.00, 0.80, 0.89; undefined term 12/36/0, 0.25, 1.00, 0.40; hidden limitation 2/4/0, 0.33, 1.00, 0.50 (2 positives, listed separately). Macro (3 flags) 0.596 [0.438, 0.700], micro 0.475. 8 of the 12 dev ambiguous positives are the phrase clauses behind the item 3 relabel (partly built in) | 90 clauses | same → `item1.primary/dev`; N-B6-15 |
| B6 baselines (adjudicated) | Macro / micro on the test set: Sonnet 5.5 zero-shot 0.393 / 0.378 (rows reused, no new spend); Claude Haiku pre-labels 0.384 / 0.360; Gemini Flash-Lite 0.288 / 0.272. Rules (TP/FP/FN, P, R, F1): D1 13/82/9, 0.14, 0.59, 0.22; D2 1/0/6, 1.00, 0.14, 0.25; D3 0/22/0 (no positives); D4 2/6/5, 0.25, 0.29, 0.27. No arm distinguishable | 186 clauses | same; N-B6-11b |
| B6 thresholds (adjudicated) | No flag supported; every flag "possible" and provisional in A3. Only discretionary gets fold thresholds (OOF 3 predicted, 1 correct, P 0.333 [0.000, 1.000]); A3 library unchanged (0 flags; possible 6,320 / 3,236 / 1,035 / 960) | 275-276 per flag | same → `item2`; `configs/term_flags.json`; N-B6-12b |

