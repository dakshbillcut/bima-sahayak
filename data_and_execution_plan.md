# Bima Sahayak: Data Sources, Experiment Scope, and Execution Plan

**Aug 15 2026 to Nov 15 2026** · Version 1.0

---

# PART 1: WHERE THE DATA COMES FROM

Everything below was verified by fetching the actual page. Where something could not be confirmed it is marked **UNVERIFIED** and listed in the open-questions section.

## 1.1 The headline findings

**Good news.** Insurance Ombudsman award PDFs are **text-based, not scanned.** This was the single biggest risk in the whole project and it has resolved in our favour. No OCR stage is needed for the legal corpus.

**Bad news, and it changes the plan.** The Ombudsman's published award archive has **no index page**, filenames are not derivable, several previously-indexed URLs now 404, and the latest month anyone could confirm is **March 2022**. Roughly 18,000 awards are *issued* per year, but only a small fraction were ever *published*, and files appear to be disappearing. Recovery route is the Wayback Machine CDX API. **This must be tested on day one.** It is the single gate on the whole project.

**Third finding, which is a gift.** IRDAI mandates a **Customer Information Sheet (CIS)** on every health policy, with a fixed tabular template covering sum insured, sub-limits, deductibles, waiting periods, exclusions summary, and claims procedure. It is far easier to parse than a 66-page wording and contains most of what `PolicySpec` needs. **Parse the CIS first, fall back to the full wording only for what the CIS omits.**

## 1.2 Indian insurance primary sources

| Source | What | Format | Access | Difficulty |
|---|---|---|---|---|
| **CIO award PDFs** | Full award texts, ~13-15 awards bundled per monthly PDF, 2018 to Mar 2022 | **Text-based PDF** | Open download, no robots.txt, **no index** | **Medium-Hard** (URL discovery) |
| CIO "Book" digests | Award *summaries*, ~65-70 cases each, c. 2007-2015 | Text PDF | Open, `/GIC/<line>/<Name>-BookN.pdf`, `/LIC/...` | Medium |
| CIO annual reports | Centre-wise award counts and outcomes, FY20-21 to FY24-25 | Text PDF with real tables | Open, indexed | **Easy** |
| **Policy wordings + CIS** | Per-product, UIN-labelled, Excl01-Excl18 coded | **Text PDF** | Open per insurer CDN | **Easy** |
| **e-Jagriti** | Consumer forum judgments, national, from Jan 2025 | JSON | **Open unauthenticated REST API** | **Medium** |
| IRDAI main site | Annual reports, UIN repo, circulars, Handbook | PDF | **robots-disallowed**; `old.irdai.gov.in` works | **Hard** |
| GI Council | Monthly flash figures, yearbooks, 2022-2026 | PDF tables | Open, predictable URLs | Easy |
| **NCDRC** | Apex consumer forum judgments, ~24pp | **Text PDF, base64 inline** | **e-Jagriti `commissionId=11000000`** (undocumented; site itself has none) | **Easy** |
| IIB (Insurance Information Bureau) | Motor/health analytics | Unknown | Likely registration | **UNVERIFIED** |

**Award document structure** (verified): each award carries a parseable Complaint No. (`BNG-L-029-2122-0136` = centre / L or G / insurer code / FY / serial), an Award No., a 14-field structured header (complainant, policy no., policy type, sum assured, insurer, nature of complaint, hearing date), then narrative sections: facts, complainant's contention, insurer's reply, **Observations and Conclusion** (the reasoning), and the operative **AWARD**. Header fields extract badly with plain `pdftotext` because labels detach from values; use `pdfplumber` with coordinates.

**Award URL patterns** (harvest, do not generate):
```
https://www.cioins.co.in/AwardsMonthwise/<Mon><Year>/<CATEGORY>.pdf
https://www.cioins.co.in/GIC/<line>/<Name>-Book<N>.pdf
https://www.cioins.co.in/LIC/<category>/<Name>-Book<N>.pdf
```
Naming is chaotically inconsistent (`Sept2018` vs `Jan2021`, underscores vs spaces vs hyphens, one confirmed double-space, one confirmed misspelling `miscellanious`). Also `cioins.co.in` and `www.cioins.co.in` are **not** equivalent; test both.

**Day-one command** (must be run from an unrestricted network, it is blocked from the research sandbox):
```bash
curl "http://web.archive.org/cdx/search/cdx?url=cioins.co.in/AwardsMonthwise*&fl=original&collapse=urlkey&limit=5000"
curl "http://web.archive.org/cdx/search/cdx?url=cioins.co.in/GIC*&fl=original&collapse=urlkey"
curl "http://web.archive.org/cdx/search/cdx?url=cioins.co.in/LIC*&fl=original&collapse=urlkey"
```
This returns the definitive file list and recovers the 404'd files from Wayback snapshots. **The number that comes back determines the scale of the entire project.**

## 1.3 Reference tables to extract once

| Source | Count | Format | Effort |
|---|---|---|---|
| **IRDAI standard exclusions Excl01 to Excl18** | **18** (not 30, see correction below) | PDF circular IRDAI/HLT/REG/CIR/177/09/2019 | Hand-key, 1 hour |
| **IRDAI non-payable items** | **145** across 4 lists (67 optional, 37 in room charges, 23 in procedure charges, 18 in treatment cost) | PDF, Master Circular IRDAI/HLT/REG/CIR/193/07/2020 Annexure I | Hand-key, 2 hours |
| **PMJAY HBP 2022** | **1,949 procedures** with National Reference Price + Tier X/Y/Z rates | PDF, 4 MB | Table extraction, 1 day |
| **CGHS rates** (Oct 2025 revision) | ~2,584 procedures, stable code system (LB###, RI###) | PDF | Table extraction, 1 day |
| NHCX FHIR R4 IG | 17 profiles | **package.tgz + definitions.json.zip** | Already machine-readable |

> **Correction to earlier project documents:** the IRDAI standard exclusion range is **Excl01 to Excl18**, not Excl01 to Excl30. Verified against the 2019 circular and independently against a live HDFC ERGO Optima Restore wording. Update the architecture document.

## 1.4 Transfer learning corpora (all verified available)

The Indian insurance data is small, so intermediate-task training matters. Recommended chain:

**InLegalBERT init → LEDGAR → CUAD → ContractNLI → fine-tune on ombudsman awards**

| Dataset | Size | Licence | Why |
|---|---|---|---|
| **InLegalBERT** | Encoder, pretrained on 5.4M Indian SC/HC docs, 27 GB | **MIT, ungated** | Jurisdiction and register already absorbed. Cheapest certain win. Note: its pretraining corpus is *not* released |
| **ContractNLI** | **10,319 examples** (607 NDAs × 17 hypotheses), 3-way + evidence spans | **CC BY 4.0**, direct zip | **The isomorphic task.** Hypothesis tested against a whole contract, with a **NotMentioned** class. Insurers routinely deny on grounds the policy does not contain, and no 2-way NLI set gives you that label |
| **CUAD** | 510 contracts, 22,450 train QA spans, 41 clause categories | **CC BY 4.0**, commercial OK | Teaches "locate the governing clause in a long document", which is stage one of adjudication |
| **LEDGAR** (via LexGLUE) | 60,000 train provisions, 100 classes | CC BY 4.0 | Largest clause-type signal; representation shaping |
| ILDC / IL-TUR CJPE | 34,816 docs, binary allow/dismiss | **CC-BY-NC** | Outcome-label transfer in Indian legal register. NC licence makes any derived model non-commercial |
| Indian SC judgments (AWS Open Data) | 1950-2025, bi-monthly updates | **CC-BY-4.0, ungated** | `aws s3 ls --no-sign-request s3://indian-supreme-court-judgments/`. Only large Indian judgment corpus that is both open-licensed and ungated |
| SARA | 376 examples | Open | Too small to train on. Use as **held-out probe** of exclusion-clause rule application |

**Licence warning.** ILDC, IL-TUR and IL-PCSR are CC-BY-NC or NC-SA. Any published model that touches them is non-commercial only. A **CUAD + ContractNLI + LEDGAR + InLegalBERT** stack is entirely CC-BY/MIT and commercially clean. Choose deliberately.

## 1.5 Document AI

| Dataset | Use | Licence |
|---|---|---|
| **DocILE** | **Copy its annotation schema.** KILE (header fields by bbox) + LIR (line items with `line_item_id` grouping key). 6,680 annotated invoices, 55 field classes, MIT eval library with AP/F1 metrics | MIT code, access request form |
| **CORD** | **Copy its output JSON shape.** `menu{nm,cnt,price,sub}/sub_total/total` nesting is the closest public analogue to an itemised bill | CC BY 4.0 |
| **olmOCR-mix-0225** | 266,135 pages. Use as **10-20% replay mix** during LoRA to prevent catastrophic forgetting | ODC-BY-1.0 |
| DocLayNet | 80,863 pages, includes laws/regulations category. Structural segmentation for wordings | CDLA-Permissive-1.0 |
| PubTables-1M | 947,642 table instances. A hospital bill is a table | CDLA-Permissive-2.0 |
| Kleister Charity | Long PDF to sparse document-level keys. The right pattern for **policy wordings** | Not stated |

**Do NOT use:** XFUND (CC BY-NC-SA, poisons commercial use, and zero Indic coverage), OmniDocBench (research-only).

## 1.6 Speech

| Resource | Use |
|---|---|
| **`vasista22/whisper-hindi-large-v2`** | **The ASR choice.** Apache 2.0, ungated, 6.8% FLEURS / 10.98% CV-11 WER, trained on GramVaani telephone speech which matches a helpline acoustic profile |
| `ai4bharat/indic-conformer-600m-multilingual` | MIT but gated. Use only if all 22 languages are needed from one checkpoint |
| **GramVaani SLR118** | 5h dev + 3h eval, direct download, free for academic use. Rural Hindi telephone speech. Baseline half of the eval set |
| MUCS 2021 SLR104 | 89.86h Hindi-English code-switched, CC BY-SA 4.0. Only large open Hinglish speech corpus |
| IndicVoices | 11.2K transcribed hours, 22 languages, CC BY 4.0, gated |

## 1.7 What does not exist anywhere, and must be built

This list is the project's contribution surface.

1. **Any Indian insurance benchmark.** Official Indian sources are insurer-level aggregates only. Kaggle "Indian insurance" uploads do not disclose provenance and should be treated as synthetic hobbyist data.
2. **Any annotated hospital bill dataset, in any country.** A HuggingFace API search for "hospital bill" returns zero. The few candidates found are 15-17 raw unannotated PDFs, or synthetic templates with repeated "Dr. A. Smith" and identical date stamps.
3. **Any claim-level denial dataset, in any country.** CMS gives issuer-level aggregates only. Deep Claim's 2.9M claims are private. MIMIC has billing codes but no charges. **Ombudsman awards are the closest thing to ground truth that exists.**
4. **Any insurance or banking speech corpus in an Indian language.** Confirmed negative. Only paid vendor datasets (FutureBee 30h BFSI Hindi, Macgence, Defined.ai).
5. **Machine-readable versions of CGHS, PMJAY HBP, or any IRDAI list.** All PDF-only.
6. **Any Indic document-level layout/KIE dataset.** XFUND, DocILE, DUDE, OmniDocBench all have zero Indic coverage. Indic resources exist only at word/line OCR level.

## 1.8 Papers whose data was NOT released (correct the survey)

| Paper | Claim | Reality |
|---|---|---|
| **INS-ActBench** (2607.24273) | "code and benchmark available" | **Code only.** Repo cloned: 24 files, zero data files. Quick-start requires you to supply your own `LV1.1.json`. The availability claim is misleading |
| **INSEva** (2509.04455) | 38,704-example benchmark | "will be public soon". No repo, no HF |
| **AEPC-QA** (2603.07825) | 807-question benchmark | Deliberately **private** gold-standard |
| **InsLogicBench** (ACL 2026) | 2,621 QA pairs, claims adjudication with reasoning traces | **Not released.** No data availability statement anywhere. The most painful omission, it is the closest published work to our task |
| **Deep Claim** (2007.06229) | 2.9M de-identified claims | Not released, proprietary hospital EDI |

**Available and useful:** InsQABench (>95k samples, Apache 2.0, released), INS-MMBench (10,372 questions, Apache 2.0), InsuranceQA (12,889 train questions), RISC/RISCBAC generator (LGPL-3, pip-installable, for synthetic contract generation), Quebec RAG corpora (82 QA pairs, the only published consumer-advocacy RAG benchmark, with a citable 5-13% false-statement rate).

---

# PART 2: SCOPE. WHICH EXPERIMENTS ACTUALLY RUN

You were right that laddering everything is wrong. Nine weeks does not permit it, and a paper with three deep comparisons beats one with ten shallow ones. Here is the cut.

## Tier A: Full method ladder (these are the paper)

**A1. Deduction computation: generated versus computed.** 7 methods. This is the headline and it must be done properly.

**A2. Policy/CIS extraction.** 6 methods plus ablations on constrained decoding and layout.

**A3. Clause-denial entailment.** Encoder ladder versus LLM, with the ContractNLI transfer chain.

## Tier B: Light comparison, 2 to 3 options only

**B1. Retrieval.** BM25 vs off-the-shelf BGE-M3 vs fine-tuned, plus reranker. Half a day of compute.

**B2. Appeal outcome prediction with calibration.** Logistic regression vs LightGBM vs LLM, reporting ECE. The calibration angle is novel and cheap.

**B3. Bill extraction.** Zero-shot VLM vs LoRA fine-tuned. Two points, not a ladder.

**B4. Verification.** No-verification vs LLM-as-judge vs deterministic gate, with the error-correlation analysis.

## Tier C: Single choice, no comparison, report one number

- **Voice.** Take `whisper-hindi-large-v2`. Report WER and entity-WER on a 300-utterance insurance eval set, with and without lexicon boosting. That is one table row, not an experiment.
- **TTS.** Off the shelf. Not evaluated.
- **Advisory / IRR engine.** Deterministic arithmetic. Correctness is unit-tested, not benchmarked.
- **Agent orchestration.** Build the typed state machine. No architecture bake-off.

## Tier D: Cut entirely

- **SLM distillation.** Needs 20-30k verified traces which will not exist by November. Defer to future work and say so in the paper.
- **Lapse and mis-selling prediction.** No Indian data. Would require CASdatasets `uslapseagent` (US whole life, 29,317 obs) which does not transfer credibly. Mention as future work.
- **End-to-end agent benchmarking.** Build the demo, do not benchmark it.

---

# PART 3: WEEK BY WEEK

## Phase 0. Aug 15 to Sept 1: Literature review (complete)

| Dates | Work | Status |
|---|---|---|
| Aug 15-21 | Broad sweep across 10 themes; 190 candidate papers identified and verified against arXiv/DOI/ACL pages | Done |
| Aug 22-28 | Deep read of core works; annotated bibliography with per-paper takeaways | Done |
| Aug 29-Sept 1 | Gap analysis, taxonomy, problem statement; conversation with an industry practitioner | Done |

**Output:** 189-reference survey, 20-page IEEE draft, annotated bibliography, architecture document.

---

## Week 1. Sept 2 to 7: Data acquisition sprint

**The gate.** Day one, before anything else, run the Wayback CDX queries in section 1.2. The count that comes back decides the scale of everything downstream. If fewer than ~500 awards are recoverable, escalate immediately: fall back on the CIO "Book" digests (award summaries, weaker but usable for outcome labels) and lean harder on e-Jagriti consumer forum judgments.

| Day | Work |
|---|---|
| Mon-Tue | **Wayback CDX harvest.** Build the CIO award crawler. Download everything, both `www.` and bare domain. Log 404s and re-fetch from Wayback snapshots |
| Tue-Wed | Policy wording + **CIS** crawler for top 15 health insurers. Star Health, HDFC Ergo, ICICI Lombard, Niva Bupa, Care, Aditya Birla, Bajaj Allianz, Tata AIG, New India, Oriental, United India, National, Manipal Cigna, Reliance, SBI General |
| Wed | e-Jagriti: capture the POST schema for `getCaseDetailsBySearchType` from browser DevTools in one session. Enumerate commissions via the two verified GET endpoints. Build the crawler |
| Thu | Hand-key Excl01-Excl18 and the 145 non-payable items. Extract PMJAY HBP 2022 (1,949 rows) and CGHS (~2,584 rows) to CSV |
| Fri | Download transfer corpora: ContractNLI, CUAD, LEDGAR, InLegalBERT. Request DocILE access (form, takes days, do it now). Set up GPU environment, vLLM, PEFT, Weights and Biases |
| Sat-Sun | **Start collecting hospital bills.** Personal networks, friends, family, any hospital or TPA contact. This is the long pole and it starts now |

**Deliverables:** raw corpus on disk with counts; four reference tables as CSV; environment ready; DocILE request submitted.

**Risk:** if the CDX harvest fails, Week 1 becomes a scramble. Have the e-Jagriti fallback specced before Monday.

---

## Week 2. Sept 8 to 14: Corpus construction and schemas

| Work | Detail |
|---|---|
| **Award parser** | Split multi-award PDFs into individual awards. Parse Complaint No. and Award No. with regex. Extract the 14-field header with `pdfplumber` coordinates, not `pdftotext`. Segment narrative into facts / complainant contention / insurer reply / observations / award |
| **Structured award DB** | Postgres. Fields: centre, line (L/G), insurer, policy type, denial ground, clause cited, outcome (allowed/dismissed/partial), award amount, date, full text sections |
| **`PolicySpec` v1** | Pydantic schema. Every field carries `clause_id` and page number |
| **Hand-compile 5 wordings** | Do this yourself. You will learn more in one day than in a month of design. Use them as the gold set seed |
| **Bill annotation schema** | Copy DocILE. KILE fields: `patient_name, uhid, ipd_no, admission_date, discharge_date, hospital_name, bill_no, bill_date, policy_no, tpa_name, gross_amount, discount, net_payable, advance_paid, non_payable_total`. LIR fields with `line_item_id` grouping: `li_description, li_code, li_date, li_qty, li_rate, li_amount, li_department, li_payable_flag` |
| **Annotation guideline** | 10-15 pages, written before the first annotation. Non-negotiable |
| **Label Studio** | Self-hosted. Rasterise PDFs to PNG per page with `pdftoppm` (native PDF is Enterprise-only). Configure the OCR template: Rectangle + label + per-region TextArea |
| **Pre-annotation backend** | Run Surya or a baseline VLM first, import as *predictions*, so annotators correct rather than draw. Biggest throughput lever available |

**Deliverables:** structured award database with counts by insurer/ground/outcome; `PolicySpec` v1; 5 gold PolicySpecs; annotation guideline; Label Studio running with pre-annotation.

---

## Week 3. Sept 15 to 21: Annotation push one, and baselines

| Work | Target |
|---|---|
| **Annotate bills** | **150-300 pages, at least 10 distinct hospital/TPA formats.** Coverage beats count: 20 formats × 40 pages beats 2 formats × 400 |
| **Double-annotate 10%** | Measure inter-annotator agreement. DocLayNet hit 82-83% with a 100-page guideline. Publish your number, it is what makes the corpus credible |
| **Award entailment labels** | Derive (clause, fact pattern, label) triples. The award outcome gives the label largely for free. Manually verify a 500-item sample |
| **Gold PolicySpecs** | Extend to 20 products |
| **Baselines** | BM25 retrieval. Zero-shot LLM extraction on wordings and CIS. Zero-shot VLM on bills. Record everything in W&B |
| **Lock the test split** | Hold out ≥200 bill pages from hospitals absent from train, and a stratified award test set. **Never tune on these.** State this in the paper |

**Deliverables:** pilot annotated bill set with IAA number; entailment training set; 20 gold PolicySpecs; baseline numbers for A2, A3, B1, B3.

---

## Week 4. Sept 22 to 30: Extraction experiments and the claims engine

| Work | Detail |
|---|---|
| **Claims engine** | Deterministic rules interpreter. Proportionate deduction, sub-limits, co-pay, waiting periods, non-payable items. **Full unit test suite.** This is a few hundred lines and it must be provably correct |
| **A2 extraction ladder** | Regex baseline → text LLM zero-shot → text LLM few-shot → LayoutLMv3 → VLM zero-shot → VLM + LoRA → VLM + constrained decoding. Sweep 3B / 7B / 32B / frontier |
| **Ablations** | With/without constrained decoding (schema validity should hit 100% by construction), with/without layout, whole-doc vs page-chunked, CIS-only vs full wording |
| **B3 bill extraction** | LoRA fine-tune Qwen2.5-VL-7B. **r=8, α=16**, freeze the vision encoder at this data scale, 6-10 epochs, high input resolution (bills have 6-point line-item text), 10-20% olmOCR-mix replay |
| **Metrics** | Field-level exact match and F1, schema validity rate, grounding accuracy, **total reconciliation error** (does the sum of extracted line items equal the printed total, a self-checking metric needing no annotation) |
| **Annotation continues** | Push bills toward 400 pages |

**Deliverables:** working claims engine with tests; A2 results table complete; B3 two-point comparison; extraction quality good enough to feed Week 5.

**Before the break:** kick off any long training runs so they complete unattended. Write a one-page status note to yourself.

---

## Break. Oct 1 to 14

Optional low-effort continuation if you have help: annotation can proceed without you. Otherwise let queued training runs finish and leave everything else alone.

---

## Week 5. Oct 15 to 19: The headline experiment

| Work | Detail |
|---|---|
| **A1, all 7 methods** | LLM direct → LLM+RAG → LLM+CoT → LLM+self-consistency → PAL (LLM writes Python) → policy-as-code deterministic → hybrid |
| **Test sets** | (a) ombudsman awards stating billed/deducted/adjudicated amounts, real external ground truth; (b) rule-derived synthetic from real wordings, verified on a sample by a CA or insurance professional; (c) real settled claims from users, small N, the true held-out set |
| **Metrics** | Exact rupee match, MAE in ₹, **catastrophic error rate** (>10% off), cost, latency |
| **The variance study** | Run every method **5 times at temperature 0** and report standard deviation. A table showing the LLM giving four different numbers for one claim is the most persuasive figure in the paper. Do not skip this |
| **Error analysis** | For the deterministic engine, decompose residual error into extraction error vs spec error. If the finding is "the hard problem is document understanding, not reasoning", that reframing is itself publishable |

**Deliverables:** the money table; the variance figure; error decomposition.

---

## Week 6. Oct 20 to 26: Entailment and retrieval

| Work | Detail |
|---|---|
| **A3 transfer chain** | InLegalBERT init → LEDGAR → CUAD → ContractNLI → ombudsman fine-tune. Ablate each stage so you can report what each contributes |
| **A3 encoder ladder** | BERT-base, LegalBERT, InLegalBERT, ModernBERT-large, all fine-tuned. Versus LLM zero-shot, few-shot, and LoRA-tuned Qwen3-8B |
| **Significance** | **McNemar's test** on paired predictions. Do not claim a win from a higher number alone |
| **Cost column** | Report inference cost and latency alongside F1. If a 340M encoder beats an 8B LLM at 1/100th the cost, that is the finding |
| **B1 retrieval** | BM25 vs BGE-M3 off-the-shelf vs contrastively fine-tuned, plus cross-encoder reranker. nDCG@10, Recall@50, MRR |
| **Indic subset** | Run a Hindi/code-mixed query subset separately. Retrieval degradation on Indic queries in this domain is unmeasured; reporting it is a contribution |
| **Held-out probe** | Evaluate on SARA and the LegalBench `contract_nli_*` subtasks as external generalisation checks |

**Deliverables:** A3 and B1 tables with significance tests and cost columns.

---

## Week 7. Oct 27 to Nov 2: Calibration, verification, voice

| Work | Detail |
|---|---|
| **B2 outcome prediction** | Majority baseline → logistic regression on metadata → LightGBM tabular → LightGBM + text embeddings → LLM zero-shot |
| **Calibration** | Isotonic regression. Report **ECE, Brier score, reliability diagrams**. Show the LLM is badly overconfident. This is your cheapest novel contribution |
| **B4 verification** | No-verification → self-consistency → chain-of-verification → LLM-as-judge → deterministic gate |
| **The mechanism result** | Measure **error correlation between generator and LLM-checker**. Show that same-family checkers fail together, and that the deterministic gate has zero correlation by construction. Mechanism results beat scoreboards |
| **Voice, Tier C** | Record **300 insurance utterances** over a phone-quality channel: policy terms, "cashless", "pre-authorisation", "sum insured", "co-payment", rupee amounts, policy numbers, code-mixed. Transcribe. Evaluate `whisper-hindi-large-v2` for WER and **entity-WER**, with and without lexicon boosting. Use GramVaani SLR118 eval as the out-of-domain baseline |

**Deliverables:** B2 with reliability diagrams; B4 with the correlation analysis; one voice table.

---

## Week 8. Nov 3 to 9: Benchmark packaging and results writing

| Work | Detail |
|---|---|
| **Package the benchmark** | Four tracks: policy/CIS clause extraction; deduction computation; clause-denial entailment; vernacular insurance ASR. Even at 500-1000 items per track this is publishable on its own and it is the most-cited thing you will produce |
| **Licence review** | Decide the commercial posture. A CUAD + ContractNLI + LEDGAR + InLegalBERT stack is clean; adding ILDC makes everything non-commercial. Document the choice |
| **Ethics and privacy** | Bills contain patient data. Document the de-identification procedure. This section will be scrutinised |
| **End-to-end demo** | Assemble the full flow, one clean Hindi walkthrough. Not benchmarked, just working |
| **Write results** | All tables and figures into the paper. Results and experimental setup sections drafted |

**Deliverables:** packaged benchmark with datasheet; paper with every table populated.

---

## Week 9. Nov 10 to 15: Analysis, ablations, submission

| Work |
|---|
| Qualitative error analysis with a failure taxonomy and concrete examples |
| Any ablation gaps closed |
| Bootstrap confidence intervals on every reported metric |
| Compute budget reported: GPU hours and cost per method |
| Intro, related work and discussion finalised against the existing survey draft |
| Internal review pass, then submission-ready |

---

# PART 4: THE ANNOTATION BUDGET, STATED HONESTLY

Annotation, not compute, is the critical path. Rough hours:

| Item | Volume | Rate | Hours |
|---|---|---|---|
| Hospital bill pages (KILE + LIR, with pre-annotation) | 400-500 pages | ~3-5 min/page | **30-40** |
| Gold PolicySpecs | 20-30 products | 45-60 min each | **20-30** |
| Award entailment verification | 500 sampled triples | ~1 min each | **10** |
| Insurance speech recording and transcription | 300 utterances | ~2 min each | **10** |
| Double-annotation for IAA | 10% of bills | n/a | **4** |
| **Total** | | | **75-95 hours** |

Across 8.5 working weeks that is **9 to 11 hours per week of pure annotation**, sustained, on top of everything else. This is the single most likely reason the plan slips.

**Mitigations, in order of preference:** recruit one or two annotators and spend the guideline time to make them reliable; use aggressive pre-annotation so the work is correction rather than drawing; cut the bill target to 300 pages and widen format coverage instead of depth. Do not cut the held-out test set.

**On evidence for the data volume:** Donut fine-tuned on CORD beat LayoutLMv2 with only 80 samples, and full CORD is 800 training samples. A 2026 7B VLM has far stronger OCR and layout priors, so your fine-tune is schema adaptation rather than character recognition, which is the low-data regime. 400 well-chosen pages across 20+ formats is defensible.

---

# PART 5: OPEN QUESTIONS TO RESOLVE IN WEEK 1

1. **How many ombudsman awards are actually recoverable via Wayback CDX?** Everything scales from this. Run it Monday morning.
2. **Did CIO publish awards after March 2022?** ~18,000 are issued yearly but publication appears to have stopped.
3. **e-Jagriti POST schema and the judgment PDF download endpoint**, and whether those PDFs carry a text layer. Capture from DevTools in one session.
4. ~~Are NCDRC judgment PDFs text or scanned?~~ **ANSWERED.** ncdrc.nic.in publishes no judgments at all (administrative PDFs only). The National Commission is reachable through e-Jagriti at undocumented `commissionId=11000000`, absent from the published 54-commission list. Judgments are text-based and average 24 pages, richer than any other source found. See docs/MODELS.md.
5. **Does the IRDAI Handbook on Indian Insurance Statistics ship machine-readable tables?** Materially changes the effort estimate for market statistics.
6. **Licensing.** No explicit licence statement was found on CIO, GI Council, or any insurer site. Nothing is affirmatively open-licensed. For a published artefact this needs clearing rather than assuming.
7. **How many hospital bills can you actually obtain, and from how many distinct formats?** Start asking in Week 1.

---

# PART 6: CORRECTIONS TO EARLIER PROJECT DOCUMENTS

| Document | Correction |
|---|---|
| Architecture doc | IRDAI standard exclusions are **Excl01 to Excl18**, not Excl01 to Excl30 |
| Architecture doc | Add the **Customer Information Sheet** as the primary parse target, ahead of full policy wordings |
| Survey paper | INS-ActBench, INSEva, AEPC-QA and InsLogicBench have **no public data release**. If the survey implies otherwise, fix it. This also strengthens the benchmark-contribution argument |
| Architecture doc | ASR recommendation changes from IndicConformer to **`vasista22/whisper-hindi-large-v2`** (Apache 2.0, ungated, better reported Hindi WER, trained on telephone speech) |
| Survey paper | Add the finding that no annotated hospital bill dataset exists in any country, and no claim-level denial dataset exists in any country |
