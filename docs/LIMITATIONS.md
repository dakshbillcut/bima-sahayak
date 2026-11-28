# Limitations

What the product does not do, or does only under conditions a user should
know. Each track adds under its own heading. A limitation leaves this file
only when a test shows it is gone.

---

## Track A

### The personalised estimate ("My policy", A2)

1. **It is an estimate of how the policy's clauses apply to an expected
   bill.** The hospital's final bill and the insurer's assessment decide the
   real figure. Every response says so.
2. **The policy rules come from a wording parsed by rules, not read by a
   person.** Field precision on a sample of 50 was 0.92 [0.81, 0.97]
   (`reports/V1_step1_parse.md`; *superseded for the current parser:* 0.90
   [0.79, 0.96] after the 16 Nov fixes, HEADLINE V1-3b, agent-judged). Against
   the owner-reviewed silver of 25 wordings (C1) the parser's F1 is 0.607
   (precision 0.741, recall 0.514; HEADLINE N-R6-8b, N-R6-10): it misses about
   half the values a reader finds, so "not stated" often means "not read". On
   insurers it was not developed on precision falls to 0.78 (N-B4-P). A misread
   rule gives a wrong estimate with a real clause cited next to it.
3. **Parts of real wordings are not in the parsed form at all**, and the
   estimate does not apply what it cannot read. It says so with a flag where
   it can tell:
   - the list of conditions under a specified-disease waiting period (empty in
     all 74 parsed wordings that have one);
   - waiting-period lengths in wordings where only the exclusion code was
     found;
   - a co-pay that applies only outside the network, or only on reimbursement;
   - "2% of sum insured subject to a maximum of ₹5,000" style double caps;
   - disease-wise sub-limits that vary by sum-insured band.
4. **The schedule reader has never seen a real customer schedule.** It was
   written against three layouts invented for the evaluation. It shows the
   page and line for every value so the user can check, and a value read two
   different ways is not used until the user chooses.
5. **A stay with both ward and ICU days is priced as all ICU.** See
   `PARKING_LOT.md`, Track A, item 1. No primary-source rule for combining
   the ward and ICU ratios was found in the IRDAI documents held (checked
   27 Nov 2026, `docs/REGULATORY_FINDINGS.md` section 6), so the behaviour
   stays as it is.
6. **Exclusions are matched by narrow phrase lists**, never scored on real
   claim diagnoses (the project has none). A missed exclusion over-states the
   payout.
7. **The library is the 130 wordings parsed so far** (122 in the demo
   library since 27 Nov: the 8 that are not hospitalisation products are left
   out, owner decision L6; earlier text said 133), not the market. A policy
   that is not in it cannot be estimated unless its wording is uploaded, which
   needs a package the laptop demo does not install.
8. **Uploaded documents are read in memory and not stored.** There is no
   opt-in to store them yet, so nothing persists between visits: the browser
   holds the state for the session.

### The claim understander and writer ("My claim", A4)

1. **It has never read a real hospital bill or a real insurer's letter.**
   Every measurement is on synthetic bills from the project's own generator
   and synthetic letters written for the evaluation. Real bills have layouts,
   stamps, handwriting and abbreviations it has not seen. The user confirms
   every line before anything is computed, and that step is the safeguard;
   the API refuses unconfirmed input.
2. **"Not supported by the policy" means not supported by the policy as
   parsed.** If the parser missed a co-pay or a sub-limit, a deduction the
   insurer made correctly will be called unsupported. The result is a basis
   for a question to the insurer, and the screen says so.
3. **Many deductions come out "unclear" by design**: reasonable-and-customary
   cuts, missing documents, items "not related to the ailment", and
   non-payable deductions on consumables the IRDAI list matcher did not flag.
   The product names the document that would settle each; it does not judge
   them.
4. **Billing heads and insurer wording are recognised by keyword lists.** The
   lists were extended on a development set drawn from the same generator as
   the test set, so the test result shows they fit that generator's
   vocabulary, not that they generalise. An unrecognised line is "other"; an
   unrecognised deduction is "unclear".
5. **The engine's default for a proportionate deduction scales investigation
   charges** when the wording does not list exempt heads. IRDAI's 2020 norm
   (IRDAI/HLT/REG/CIR/151/06/2020, listed as superseded in 2024, replacement
   not found) kept diagnostics out. The audit states the rupees at stake; the
   default itself is unchanged. Checked 27 Nov 2026 (owner decision L9): the
   question is not settled by the documents held (the 2020 standard product
   spares only medicines), so the range stays
   (`docs/REGULATORY_FINDINGS.md` section 5). *Updated 28 Nov:* the 2020
   Consolidated Guidelines on Product Filing (IRDAI/HLT/REG/CIR/194/07/2020,
   123 pages) are now supplied (`data/manual/irdai/regulations/`,
   `PFG_2020_NOTE.md`); a full-text search finds no "proportionate" and no list
   of exempt heads, and the guideline is itself superseded (Health MC 2024,
   Annexure-6, item 2), so it does not settle L9 either. The earlier line that
   the 2020 guideline "was not supplied" is superseded. *Updated 28 Nov
   (review RD):* the June 2020 circular's own text (151/06/2020) is still not
   on disk; the 2024 bodies held do not restate it (28 Nov search: no
   'associate(d) medical expenses', 'differential billing' or 'proportionate
   deduction'). *Updated 28 Nov (AREG):* the circular is now held
   (`data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf`) and
   quoted with pages (clauses 4 to 7 p. 1, clause 8 p. 2); the warning quotes clause 4 and gives the payable
   with diagnostics spared. Default unchanged. Not checked (not supplied): IRDAI (Insurance Products)
   Regulations 2024; Health MC 2024 English annexure.
6. ~~**ICU charges are paid as billed.** ICU days are not checked against the
   ICU limit, and a bill with room lines at more than one rate uses the
   highest for every room day.~~ *Superseded 27 Nov (lead/product):* the ICU
   days and rate are read from the ICU lines (quantity x rate as printed, or
   typed by the user; never an ICU total divided by days), and an
   **ICU-only** stay is checked against the policy's ICU limit through the
   engine's ICU branch, with the associated charges scaled by the ICU ratio
   where the policy has a proportionate clause (as the standard product's
   clause does, 193/07/2020 Annexure 1 clause 4.1 Note 2, p. 121; the note
   on screen states the amount at stake under the superseded June 2020 norm,
   which did not permit it). What is still not done: (a) a **stay with both
   ward and ICU days** has its ward days checked and its ICU charges paid as
   billed, with a note, because no primary-source rule says how the two
   ratios combine (`docs/REGULATORY_FINDINGS.md` section 6); (b) ICU lines
   with no rate per day are not checked until the user enters it; (c) ICU or
   room lines at more than one rate use the highest for every day. The
   synthetic A4 bills have no ICU lines, so the A4 evaluation does not
   measure this path; the ten known-answer tests in
   `tests/test_claim_audit_icu.py` do.
7. **Scanned bills need an OCR engine the laptop demo does not install.**
   Without it the product says so and takes a text PDF, pasted text or typed
   lines. Which OCR reader is best is Track B's B7; RapidOCR is used
   meanwhile. *Superseded 27 Nov:* a photo or scan now goes to Gemini 2.5
   Flash-Lite on the image when online with a key (B7's recommended reader;
   A4's 60 images payout exact 16 / 16 / 14 of 20 without the confirmation
   step). This **sends the bill image to OpenRouter and Google**, which real
   users would have to consent to; the screen says so and offers to keep it
   on the computer. Offline, OCR + rules is still the reader, and it still
   needs RapidOCR. Even the default reader gets 4 to 6 bills in 20 wrong, and
   13 of those 14 reconcile, so the confirmation step stays the safeguard;
   four of them fail for OCR too with every line found (probably long item
   names cut by the image renderer), not investigated.
8. **The claim form's field labels were transcribed from scanned pages** of
   IRDAI's circular. No document after 2020 that the project holds
   supersedes or amends the form (checked 27 Nov 2026; documents not held,
   such as the Insurance Products Regulations 2024, were not checked).
   Insurers reprint it with additions; three are compared in
   `docs/REGULATORY_FINDINGS.md` section 4. Part B (the hospital's part) is
   not produced. The cautions are shown with the form.
9. **The cover letter is a fixed template.** It quotes the 15-day settlement
   sentence from the 2024 Policyholders' Interests Master Circular, read from
   the OCR layer of a scan; amendments after January 2025 were not checked.
10. **Road ambulance is paid only as the policy's own benefit** (IRDAI List I
    item 67, owner decision L8(b)). Where the parser found no ambulance
    benefit (98 of 130 wordings), an ambulance line is not payable, even if
    the policy does cover it in words the parser missed; the trail says so.
    A cap stated per policy year is applied as if no ambulance had been
    claimed earlier in that year.
11. **The non-payable list cited is the 2020 one**, marked as superseded: the
    2024 Master Circular on Health Insurance Business carries no list.
12. **The settlement-letter reader splits a deduction from its reason at the
    first " - "** (`bima.claims.settlement._split_reason`), so a bill line whose
    own name has a dash is cut short and not matched. It cost the one miss on
    A4's test set (C152). Not fixed; A4's test set is not re-scored after any
    fix (`PARKING_LOT.md`, Track A, first item 9).
13. **The A2 and A4 evaluations redraw their cases when the library changes.**
    Each case's policy is a seeded `random.choice` over the live library, so
    removing three travel specs redrew 6 of 30 A2 users and 56 of 200 A4 cases;
    a re-run then mixes data changes with rule changes. The drawn `doc_id`s are
    not pinned in a case file (`reports/A0b_engine_rules.md` section 1).
14. ~~**The specified-disease waiting period (Excl02) and sub-limits are matched
    by keyword, not medically**~~ **Decided 28 Nov 2026 (owner): "Match the
    waiting-period disease list (and sub-limits) medically, using a fixed, cited
    synonym table, no LLM."** Was (C3 finding, 28 Nov): the engine applied the
    wait only when a word of the policy's list was a substring of the diagnosis,
    and a sub-limit only when its name was, so "Cholelithiasis" (gallstones) was
    not "calculus"; Daksh and Amey adjudicated `B3-20261111-00093` as differ
    (0.00, not 119,760.00). **Now:** both match by a fixed table of ICD-10 (WHO
    2019) disease groups (`src/bima/engine/disease_synonyms.py`: 34 groups, 81
    terms, each cited to its code and verbatim WHO text, checked against the WHO
    browser on 28 Nov; the literal word still matches); the B3 sheet says so.
    Keys re-keyed beside the locked files (`keys_v2.json`; v1 kept as
    superseded): B3 dev 1 / 60, test 5 / 300, hard 2 / 100, B7 0 / 200 by the
    wait; with sub-limits 2 / 8 / 3 and 7 / 200. What remains: (a) **the table
    is finite** (it covers the words the generators and the wording parser use;
    a word outside it, or a diagnosis worded outside WHO's titles and inclusion
    terms, still falls back to the literal test; procedures such as
    hysterectomy have no ICD-10 disease group and stay literal; 16 candidate
    terms were left out with reasons, `LEFT_OUT`); (b) **models were scored on
    sheets that stated the sub-limit as a word test**, so the "both re-keyed"
    B3 scores mark wrong a model that followed its sheet on 3 test and 1 hard
    claims (HEADLINE N-B3-12; the fair reading is N-B3-11); (c) C3 claim `B3-20261111-00003` moves 112,900.00 → 45,000.00 under the
    medical sub-limit; the owner confirmed 45,000.00 for that reading (both
    notes give it; N-C3-1e), while the two people's page verdict for the
    keyword reading their sheet stated stays 112,900.00; the rule that the
    sheets' disease words mean the disease is settled (both authors applied it
    when they adjudicated 00093 and 00003; `OWNER_NOTE_HANDCHECKS.md`); (d) B7's
    letters v2 were re-priced with the medical match beside the locked file
    (N-B7-8). *(Was, before the 28 Nov review: letters v2 not re-priced, N-B7-7.)*

15. **The stage order is a modelling choice** (review RD, 28 Nov). Typed
    top-ups take the deductible and co-pay before the cap; other policies keep
    cap-first and are warned. 30 of 30 readable wording order clauses are
    deductible-first, so cap-first may under-pay ordinary policies whose cap
    binds (18 of 300 B3 test claims would move). *Superseded 28 Nov (owner §5.1, AV3):* the stage order
    follows the wordings that state one (deductible, co-payment, then the sum-insured cap) for every policy;
    the cap-first order of the earlier keys is kept as `stage_order("cap_first")`. No IRDAI document
    prescribes an order. The B3 language-model runs and the C3 kit were given the cap-first order, so on the
    18 order-moved test claims v3 scores them wrong for following their instructions; Section 7.2 and C3
    therefore lead with v2_wait and give v3 and the 282 unmoved claims beside (owner's split, 28 Nov).
16. **Differential billing is a claim input** (default unknown: deduction kept,
    amount stated) (review RD).
17. **No input for a consumables / claim-shield cover** (List I, or I-IV): the
    engine deducts those lines regardless; 28 parsed documents offer such a
    cover (review RD).
18. **Parser: spared heads not read** for any of the 30 standalone products
    whose wording defines associated medical expenses; two deductible misreads
    (Care Supreme Enhance wording, Care CIS overseas note) (review RD). *Superseded 28 Nov (AREG):* spared
    heads are now read for the 20 documents with the 2020 definition; not read for Oriental OSSSP's 'not
    applicable in respect of Medicines/...' form; for 11 of the 18 standalone ones the proportionate clause
    itself is not found (6 Care, 5 Aditya Birla Activ One), so no proportionate deduction is applied for them;
    a list read from a wording is taken as complete, so ambulance is scaled under those 20.
19. **ICU stays** (AREG, 28 Nov): with a silent policy record the engine scales the associated charges of an
    ICU stay above the ICU limit (as the 2020 standard product does); IRDAI 151/06/2020 clause 7 forbids
    this for products filed from Oct 2020. Applied where the wording carries it (5 documents); otherwise
    warned. Under clause 7, 16/300 B3 test keys would be higher. *Decided 28 Nov 2026 (owner):* clause 7
    is not applied to policies whose record is silent on ICU; the warning stays (AREG had recommended no).
20. **Non-payable matcher vocabulary** (owner 28 Nov §5 item 5, AMISC): 'MRD charges', 'N-95 mask',
    'Respirometer' and 'Food charges' (IRDAI List I items) are not matched, so the engine pays them; no
    change, because the B7 bill generator draws from the same table. Source:
    `reports/A2_awards_engine_check.md`, `reports/review/RAW.md`.
21. ~~B7 letters v2 were priced cap first~~ **Resolved 28 Nov (AV3):** re-priced in the wording order with the v3
    match beside the locked file (`data/benchmarks/b7/letters_v2_v3.json`, N-B7-10); 200/200 consistent with the v3
    reference. *(Was: 4 letters inconsistent with v3; B7's v3 wrongful-deduction F1 understated.)*

### The appeal writer (A5)

1. **The win chance is a weak model, shown as one.** The B2 outcome model
   reads only regex grounds, insurer, centre, year, sum insured and the
   length of the text, from awards dated 2004 to 2014; on a held-out later
   period it did no better than the majority (HEADLINE N-B8-1). On the
   worked example its estimate is 0.318 and moves to 0.263 if told the year
   is 2026 and to 0.476 if the same description is written out eight times
   (`win_chance.sensitivity`, shown on screen). It is labelled a model
   estimate, never a decision, and nothing in the letter uses it.
2. **The precedent readings are mostly not tests of the model.** 338 of the
   458 offerable awards read were in the entailment model's training split,
   so for them the reading is what it learnt; each is marked. They also show
   BM25 offering awards off the user's ground: on room-rent proportionate
   deduction the model reads 457 of 458 as not dealing with it. Its
   labels are rule-made from award outcomes (C5 dropped), and on unseen text
   its macro-F1 is 0.68 (HEADLINE A3-d). The readings are precomputed
   (`data/precedents/entailment.json`) because the laptop carries no award
   text.
3. **Precedents are still found by BM25**, whose relevance on this corpus is
   weak (nDCG@10 0.35, against a regex proxy no person checked). The dense
   retriever scored higher on that proxy but is not wired (decision and
   evidence in `reports/A5_appeal.md` section 6.4). Awards are offered, never
   cited unless the user ticks them.
4. **The claim number is read only from a labelled line.** Measured on
   synthetic letters of one format (174 of 174 read, 0 false reads in 173
   letters without one; `results/a5_claim_number_eval.json`); a real letter
   that prints the number in a table header or under an unusual label gives
   "not found" and the user types it.
5. **The PDF prints Latin and Devanagari only.** Other Indian scripts
   (Tamil, Bengali, and so on) are listed as unsupported and print as a
   replacement mark; the Word file carries them. Copying Hindi out of the
   PDF is exact in MuPDF; pypdf and pdfminer add spaces at some cluster
   edges (the characters and their order are right). The templates write in
   English; Hindi appears only where the user edits the letter.

### ULIP and endowment true cost (A7)

1. **It has never read a real benefit illustration.** None of the 2,525 held
   life PDFs carries a filled-in one, and of five insurer pages tried, three
   blocked us and two had their sample only as an image. The parser, the demo
   and every A7 evaluation use synthetic illustrations in IRDAI's prescribed
   layouts; a real insurer's PDF may lay its table out differently. The user
   checks every row before anything is computed, and the API refuses an
   unconfirmed parsed table.
2. **Only two layouts are parsed**: Annexure 1 Part A (linked life) and
   Annexure 6 (non-linked non-par life). Part B, pension annexures and
   Annexure 4 (participating plans) go to the typed-in form.
3. **The IRR is only as good as the illustration's figures**, which are the
   insurer's projections at assumed 4% and 8% gross returns, not forecasts.
   Premiums are taken at the start of each year and benefits at the end;
   monthly or half-yearly payment shifts the IRR slightly. Taxes are not
   modelled on either side.
4. **The term-plus-index-fund comparison has no sourced prices.** There is no
   term premium table and no expense ratio from a source: the term premium is
   the user's own quote (without one only the break-even premium is shown),
   and the 1% expense ratio is a stated, editable assumption.
5. **The regulatory minimum life cover is not checked.** It is set in
   Schedule I, clause 3 of the IRDAI (Insurance Products) Regulations, 2024,
   which the project does not hold; the flag says "not checked" and shows the
   cover multiple only.
6. **The judgement thresholds are nobody's rule** (age 60 at maturity,
   retirement at 60, premium above 10% of income, IRR more than 1 point below
   the alternative). They are labelled and editable.
7. **The award evidence is mentions, not findings**: how often a phrase
   appears in Ombudsman life awards registered as mis-selling against other
   life awards (W5). The "premium unaffordable" phrase family matches any
   mention of income or salary.
8. **LifeSpec fields are read by rules** (43/50 = 0.86 [0.74, 0.93] field
   precision on the pre-fix specs, *superseded for the current parser by*
   precision 0.918, recall 0.713, **F1 0.803** [0.771, 0.834] over every field
   of 49 documents, HEADLINE N-B4-L2; surrender value after lock-in is found in
   only 3 of 30 documents that state it; judged by an agent, not a person), and a free-look period under
   30 days is not raised, because the sale date that decides which rule
   applied is not asked.
9. **The synthetic demo's charge levels are invented** and its yearly fund
   model is not IRDAI's monthly Annexure 9 calculation.

### My policies (A6)

1. **No real schedule has been read.** The upload reader is A2's schedule
   reader plus patterns for premium, frequency, floater, UIN and the life
   fields. On its own three synthetic layouts it reads every field; on a
   wording its patterns were not written for it reads 22% (health) and 30%
   (life) of the fields, none wrongly (F1 0.36 and 0.46, precision 1.00;
   HEADLINE N-A6-2, `results/a6_reader_eval.json`). What is
   not read, the user types.
2. **Several policies on one member give a range, not a figure.** The health
   master circular (para 18(a)) says the insurers settle the balance "as per
   the policy conditions" without saying how; A6 shows at least the most one
   policy pays alone and at most the bill or the sum of what each pays alone.
3. **The basket is the advisor's**: six claim types priced at CGHS 2020
   Delhi/NCR package rates × a price level, split by an assumed bill shape;
   no ICU, no OPD, no pre- and post-hospitalisation. Synthetic bills, not
   forecasts. The headline assumes every waiting period served (48 months);
   waiting periods still running are listed separately.
4. **A typed-in policy applies only what was typed.** Its waiting periods,
   exclusions and sub-limits are unknown, so it may pay less than shown.
   Benefit (fixed-sum) policies are listed but not added to the rupees.
5. **A floater's one-year drawdown is one stated scenario** (each member's
   largest non-maternity basket claim, in member order), not a forecast of
   claims.
6. **Life cover has no rule behind it.** No regulation on disk sets an income
   multiple; the cover is shown in years of income, and a shortfall only
   against the user's own multiple. Sums assured on one life are added.
7. **The 30-day renewal window is a display choice.** The grace period quoted
   is the health circular's; for a health policy the renewal premium is taken
   to fall due on the end date. No grace period is shown for life policies.
8. **e-Insurance Account statements are not read** (none on disk to write
   against).
9. **The evaluation is checked by code, not by hand**: 100 households match an
   independent calculator written by the same agent from the same documents;
   the hand-checked figures are the known-answer tests.

### The advisor ("Find a policy", A1)

1. **Decision support, not advice.** The advisor filters, runs the engine on a
   basket of likely claims and orders by the criterion the user picks. It does
   not rank by judgement, takes no commission and says on every report and
   reply that it is not a recommendation by a licensed adviser. **A public
   launch of a feature that helps choose a policy needs legal review or a
   licensed partner** (owner's decision L13).
2. **Eligibility is mostly "not stated".** Of the 110 candidates the parse
   states entry ages for 11, sum-insured options for 11 and maternity for 90
   (28 Nov). A fact that is not stated is never read as met or not met; such
   policies are "listed, unconfirmed" with "confirm on the insurer's page"
   (e.g. a "Young Adult" product is listed for a 38-year-old because its entry
   age is not read). Restoration is read on 16 of the 110. OPD cover and
   network hospitals are never checked. A child with no child limits stated
   is checked against the general range only when it starts below 18 years.
3. **The basket is a stated model, not a forecast.** Six claims chosen by age
   and sex (ADVISOR.md section 2), priced from the CGHS 2020 Delhi/NCR list
   (government package rates, below private prices) times a price level the
   user sets; no city-tier adjustment, because no rule for one is on file. A
   CGHS package already includes a standard room and the room is added on top,
   which overstates every bill by about the same amount. No ICU stay is in the
   basket. Each claim is priced alone, in the fifth year, with every waiting
   period served unless a planned date is given. Expected cost a year uses NSS
   75 (2017-18) admission rates, which exclude childbirth.
4. **Premiums are almost always "not available".** The printed premium tables
   on file (B5, 19,105 cells for 20 products since 28 Nov, HEADLINE N-B5-2;
   earlier 17,304 cells for 11 HDFC ERGO products) match none of the 110
   candidates by UIN (checked 28 Nov); only a quote the user types is used. The "lowest
   premium" order therefore lists only quoted policies in order and the rest
   unordered.
5. **Many policies tie.** At CGHS rates many policies pay a basket in full;
   ties are in product-name order, and the report says so. The candidates are
   110 documents, not 110 products: a product with a wording and a CIS, or two
   versions, appears more than once (shown with its UIN).
6. **The candidate list is agent-judged** (Track B, 18 Nov, `N-SPEC-1`), not
   checked by a person.
7. **Slot filling is pattern-based offline, and weak.** On 50 scripted
   synthetic dialogues (step 5, 28 Nov) the offline parser gets 110 of 167
   slots right (0.66) and completes 16 of 50 dialogues; on 50 new ones (v2)
   81 of 139 (0.58) and 13 of 50. It misses common phrasings of the household
   ("Me 38, wife 35", "myself 50", "we are both 29", "दो बच्चों के लिए"). With
   Haiku 5.5 as orchestrator 0.91-0.97, but a model does not record a
   member's sex from a relation word ("grandmother", "भाई", "चाचा", "28 साल की
   हूँ") reliably (every v2 miss), and the model is off by default (item 10).
   *Since 28 Nov a deterministic fill* (`slots.fill_sex`, in the slot parser
   and in the model's `update_profile`) sets a missing sex from the user's own
   words, and the members note names the words used. It reads **only the
   listed relation words** (English, Hindi, Hinglish: wife, दादी, chacha, सास
   ...), the user's word for a spouse, an explicit "I am a woman", and the
   **listed first-person verb and adjective forms** before हूँ / hoon ("की हूँ",
   "रहता हूँ", "rehti hoon"). Anything else (a name, a relation word not in
   the table, a verb form not listed, words that disagree) leaves the sex
   unset, and words with no sex (partner, parent, child, cousin, बच्चा) fill
   nothing; it never overrides a sex already given. An unset sex means no
   delivery claim for that member in the basket and the NSS **all-persons**
   admission rate in the expected cost a year. It was designed on the v2
   failures (v2 is now a development set); its effect on the orchestrator is
   measured only on the v3 test (`reports/A1_advisor.md` 6.6-6.7): with Haiku
   5.5, 182 of 184 slots (0.989) and 48 of 50 dialogues (HEADLINE N-A1-22);
   offline, 126 of 184 (0.685) and 12 of 50, so the default template path
   still misses a third of the slots (synthetic generated dialogues).
   The profile is always shown and editable.
8. **The fact lock checks figures, not meaning.** It refuses amounts, dates,
   periods, percentages, clauses and UINs no tool produced, and a short list of
   recommending phrases; it does not check that a sentence uses a correct
   figure in the wrong place, and bare counts and ages are not checked.
   Measured on 2,410 model first attempts against an independent checker
   (step 5) it raised 332 false alarms for figures in clause quotes the model
   was shown and did not read Hindi section words (धारा, खंड). **Both fixed on
   28 Nov** (the quotes `ask_policy` passes are in the allow-list; धारा, खंड,
   खण्ड are read); re-scored post hoc on the same replies, micro F1 0.280 to
   **0.865** [0.814, 0.914] (TP 80, FP 7, FN 18). What is left: it allows
   figures the template computed that the model was not shown (14), reads
   "एक प्रतिशत" ("a percentage") as 1% (3), and raises 6 amount false alarms
   (in 3 a 16-digit document id read as an amount). On planted faults it
   still catches 960 of 960.
9. **Eligibility edge cases (step 5, against an independent script).** A
   maternity waiting period is checked only against a planned date, so a
   policy with no stated waiting period is "eligible" when no date is given
   (8 pairs). *Fixed 28 Nov:* a child aged 0 against a minimum in days
   (91 days) was excluded, though a child of 0 whole years can be 0 to 364
   days old (22 of 11,000 pairs, 2 of 100 profiles); it now reads "not
   stated: confirm on the insurer's page" unless the age in days is given
   (`age_days`, which only the API and the model's `update_profile` take; the
   profile editor and the offline slot parser do not ask for it). The
   tie-break (product name, case-insensitive) is now written in ADVISOR.md.
10. **No orchestrator model passed the pre-registered bar.** Step 5: neither
   Haiku 5.5 nor Sonnet 5.5 described the fit report when the profile became
   complete often enough (7/50 and 27/50 final turns), and both failed the
   scenario and abstention criteria as written. After the prompt fix, on new
   pre-registered sets (v2, Haiku 5.5 only, P7 and P8 restated): the report is
   described on 50/50 final turns, but Haiku still fails slot accuracy (0.914
   v. 0.95) and task success (38/50 v. 45) on members' sex, and typed scenario
   questions (112/150 v. 0.90: it asks for one input, often the family,
   instead of naming the scenario's inputs). The demo runs the template path;
   a model is an opt-in. The two obvious next fixes (sex from the relation
   word; a scenario rule in the prompt) were found on the v2 set and need a
   fresh test. *Both made 28 Nov* (items 7 and 11; orchestrator rule 8); the
   fresh pre-registered v3 test (`reports/A1_v3_prereg.md`, with amendment A)
   is their only measurement. **v3 result (28 Nov, synthetic; `reports/A1_advisor.md`
   6.7, HEADLINE N-A1-21..27):** the fixes worked (slots 0.989, task success
   48/50, typed scenarios 0.978), but Haiku 5.5 **fails P6** (field + Hindi
   answers 392/750 = 0.523 v. 0.90), **P8** (abstention F1 0.444, P 0.289,
   R 0.953) and **P9** (consistency 447/500 = 0.894 v. 0.90). **So the model
   stays opt-in and the template is the default.** The field-question drop is
   shared by the template (0.740 in step 5 → 0.432 on v3). The **post hoc
   audit** (A1_advisor 6.8) traces it to the explainer's keyword router, which
   reaches the field for only 109 of the 250 v3 wordings (108/109 template and
   327/327 Haiku right when it does); gold errors are 6 of 142 template and 15
   of 358 Haiku wrong rows, and correcting them moves no criterion past its
   bar. So v2's 0.975 partly measured the keyword list's fit to the v2
   wordings. Any new model claim needs a fresh v4 set (with the generator's
   gold-doubt guard), pre-registered.
11. **The explainer's typed path is keyword routing.** Field questions without
   the field's word fail on the template (PED waiting period 9 of 27,
   specified-disease 12 of 27 in step 5). In step 5 "buy" or "pregnancy" in an
   explainer question routed it to the advisor (44 of 350) and Hindi
   "रूम रेंट" was not a room-rent keyword; *fixed 28 Nov* (with a policy
   selected, a field or scenario question goes to the explainer; "रूम" is a
   room-rent word): post hoc on the same questions 337 of 350 reach the
   explainer. Still routed to the advisor: a question that states a condition
   ("I already have diabetes ...", 10) or names a city (3). *Since 28 Nov* a
   typed "how much will I pay" question about the selected policy that states
   the bill, the days and the sum insured runs the engine (as the "What would
   I pay?" form does); otherwise the reply names all four inputs and points to
   the form. The inputs are read by patterns: an amount without a label they
   know, or two amounts for one input, is read as missing, and the reply asks
   for it rather than guessing. Item 14 says what a typed "bill" means.
   Explainer gold is the parse, so a wrong parse answered faithfully counts as
   right; the template's citation lands on one of the field's evidence pages
   for 28% of answers.
12. **The step-5 and v2 sets are synthetic and written by the agent that ran
   them** (one writer's phrasing, no users), and the profiles are the
   advisor's own generator. The v2 questions reuse step 5's structure and 76
   of its (policy, field) pairs, with new wordings; the v2 dialogue set had
   one gold error (v2en05), reported beside the pre-registered numbers. The
   v3 dialogues (28 Nov) are drawn by a seeded generator from one author's
   phrase tables, so their truth is structural but they are more regular than
   real speech; 190 of the 250 v3 field/Hindi questions reuse a (policy,
   field) pair from step 5 or v2 with a new wording.
13. **Voice is tested on 30 real clips only** (15 English, 15 Hindi, read from a
   script by several speakers, not the owner; about 2 minutes of audio).
   Sarvam `saaras:v4` leads to the script's answer on 28 of 30 [0.79, 0.98]
   after the number-word fix (HEADLINE N-A1-15, the official re-score); the
   two misses are acoustic ("डिस्कशन" for "डिडक्शन"; "from a bill" for "from
   my bill"). The speech goes to Sarvam's servers. Adapting Whisper on
   synthetic speech of common questions helps whisper-medium (script WER
   0.191 → 0.058, 24 → 27 of 30 right, the gain all on Hindi; N-V-2, N-V-3)
   but does not beat Sarvam plus the normaliser (28 of 30, WER 0.029; N-V-1,
   N-V-4), which stays the product path. The training speech is synthetic
   (Sarvam `bulbul`) from template questions; the test is the same 30 clips,
   so one or two clips move any rate (24 → 27 is McNemar p = 0.25, not
   significant).
14. **A typed "bill" is the total, room included (decided by the owner, 28
   Nov).** Until 28 Nov the engine added days × room rent on top of the amount
   the user called the bill. "My bill is ₹2,00,000 for 4 days in a ₹8,000 a day
   room" was computed on a bill of ₹2,32,000. Now the room (days × rate) comes
   out of the typed total and the rest is priced as treatment, so the engine's
   bill is the user's figure. The reply says "₹X total, of which ₹Y room". A
   room of the whole bill or more is asked about, with no figure. The "What
   would I pay?" form's field reads "Total bill, room included", and
   `/api/assistant/scenario` takes `bill_total` (`reports/A1_advisor.md` 6.9).
   What remains:
   * Without a room rent, the room is assumed at the policy's entitlement, or
     at ₹5,000 when no cap was read, and the reply says so. A user in a dearer
     room gets a payout on the wrong split.
   * The bill is split into heads with rounding per head, so a bill that is not
     in hundreds can come out a rupee or two off the typed total.
   * The v3 test (scored at 395fb73) used the old reading. Its figures under the
     new reading are recorded after the score, as amendment B
     (`reports/A1_v3_prereg.md` 5b). The Haiku replies are not re-scored, and
     the decision does not change.

---

## Track B

Research limitations and threats to validity, in plain words (B10). Each one
names the file where the evidence is.

### Data

1. **No human labels in the corpus results.** Outcome, denial grounds, A3
   entailment labels, B1 relevance, V1 detector precision and W5's filter
   check all come from rules or from Claude agents. *The 26 Nov line "the
   human kits ... have not been filled in" is superseded:* on 18 Nov the owner
   kept five checks and dropped three (items 21 to 23), and the five are done,
   **made by hand by the two authors** (owner's statement, L2; record page,
   L3; item 26): C1 (R6 review of 161 items, Daksh; HEADLINE N-R6-6b to
   N-R6-10), C2 (A2 hand check, 30 / 30, Daksh; N-C2-1), C3 (hand calculation
   of 40 claims, Daksh and Amey, each 40 / 40; N-C3-1b), C4 (300 clause labels,
   Daksh and Amey; N-C4-1 to N-C4-5) and C7 (30 letters read, Daksh; N-C7-1 to
   N-C7-3). They check product outputs and the B6 and R6 references, not the
   corpus-level labels above. R6's annotators A (Claude) and B (Gemini) are
   models, not people. Minutes were not recorded. For C3 and C4 both authors
   worked the items independently and by hand, then adjudicated their
   differences on 28 Nov (30 C4 clauses, 5 C3 judgement notes; N-C4-6,
   N-C3-1c).
2. **Grounds are mentions, not reasons.** A denial ground is any regex match
   in the award, including the complainant's and insurer's submissions
   (`src/bima/parsing/award_parser.py`).
3. **208 award records are several awards stuck together** (book-split
   failures over 50,000 characters). They are in every corpus count; A3, B1
   and B2 drop them. All 113 "recent health" awards come from one such PDF.
4. **Line of business comes from file names**, and 59% of the recent awards
   (15% of the older ones) have no date.
5. **Outcome rates shift sharply by year** (health awards decided for the
   policyholder: 96% in 2011, 30% in 2012, 0% of 122 in 2014). Most likely
   this is which books and centres fall in which year, not real-world
   change. B2's 0.82 grouped-fold accuracy does not survive a time split
   (`results/b8_b2_time_split.json`).
6. **Personal data, two rules.** (a) The research corpus names complainants
   and states medical conditions, and was published **without name redaction**
   as a dataset on the owner's decision (N3); see `docs/PERMISSIONS.md` §0 and the
   datasheet. It is **public** on Hugging Face since 28 Nov 2026
   (`dakshchpra12/bima-sahayak-ombudsman-awards`, "No licence granted; research
   use only"), with phone numbers (2,386 records by pattern), addresses and
   emails as they are. *Decided for now (owner, 28 Nov 2026):* the release
   stays as released; the owner may decide separately later (not open). Aadhaar-shaped and PAN-shaped numbers are masked by
   pattern (37 and 8 occurrences); a number written another way (for example
   12 digits without spaces) is not caught. (b) Inside the app, award text is **always redacted** first
   (`bima.privacy.redact.redact_award`, owner's decision of 14 Oct, confirmed
   16 Nov): no screen, letter or precedent snippet shows a complainant's name.
   The redactor's held-out recall is 0.835, so about one mention in six can
   still leak; anything shown publicly needs a human look as well.
7. **Market coverage is measured, and low for health** (against the owner's
   IRDAI downloads, plus the 16 and 27 Nov crawls of insurers' own sites): 87
   of 691 retail individual health products (12.6%; 71, 10.3%, on 16 Nov) and
   294 of 971 active individual life products (30.3%; 265, 27.3%, on 16 Nov)
   have a held document. The health list stops at FY2022-23 and marks nothing
   withdrawn, so health coverage is a floor; 197 held health UINs filed after
   the list ends are counted separately (`reports/B4_coverage.md`). HDFC Life,
   ICICI Lombard, Care, Star, Royal Sundaram, Liberty and Zurich Kotak answer
   robots.txt with HTTP 403 and IndusInd General answered 503s, so their gaps
   remain; LIC answered on 27 Nov.
7b. **The parser is less precise on insurers it was not built on** (28 Nov):
   0.78 [0.65, 0.87] strict on a fresh sample of the 342 new specs, against
   0.90–0.92 on the development library; the main miss is a limit's printed cap
   left out. Agent-checked, not by hand. The new specs are not in the demo
   library yet.
7c. **The scorecard has NL figures for 13 of 61 insurers.** 27 are life
   insurers (no NL forms; life claims forms not collected), 5 no longer file, 2
   are held back for the owner (Care, Star), and 14 could not be read under the
   crawl rules (9 blocked, 3 not found, 2 held back because their health
   totals do not reconcile) (`reports/W1_scorecard.md` § L7).
7d. **Basket prices have no city tier.** CGHS's 2025 X/Y/Z rate lists are not
   linked from cghs.mohfw.gov.in's pages (its rate list is a portal behind a
   login page), so the basket keeps CGHS 2020 NABH rates times the user's price
   level; nothing on disk (CGHS 2020, PM-JAY HBP 2.0, NSS 75) has a city tier.
8. **The B1 benchmark cannot be regenerated as run:** query ids were not
   saved, the run used the pre-dedup corpus, and the code of the day is not
   recoverable.

29. **8 of 80 sampled health award records merge several awards** (one holds
    104), so the K0 health count (3,254) counts records, not awards.
    Re-segmentation not done (review RAW, 28 Nov).
30. **The CIO book probe** (`src/bima/acquisition/cio_probe.py`) sent up to six
    requests in parallel with no delay and did not check robots.txt at the time;
    cioins.co.in has no robots.txt (404 on 28 Nov 2026). The datasheet's earlier
    "robots.txt checked first, rate-limited" was wrong; it was replaced by the
    owner's wording on 28 Nov 2026 in `docs/AWARD_CORPUS_DATASHEET.md` and on the
    Hugging Face card, datasheet copy and manifest (revision `484d3b4`, HEADLINE
    N-B9-3) (review RF, AHF).
31. **The shipped BM25 index carries per-award term counts including name
    tokens** (R-I3) (review RF).

### Synthetic claims (A1, B3, B4, B7)

9. **Synthetic, one layout family, no handwriting, hard-coded price bands with
   no cited source.** B3's sets are a stress mix chosen to make rules
   interact (22% repudiated in the pool, 30% with a deductible), not a sample
   of real claims.
10. **Answer-key ambiguity was found after the main B3 run** (11/300 test
    claims: "calculus", accident carve-out). Results are reported with and
    without them. The C3 adjudication (28 Nov) took the
    medical reading for the waiting period on one of the calculus claims
    (Track A, My claim, item 14), and the owner then decided the medical match
    (28 Nov): the calculus claims are re-keyed in `data/benchmarks/b3/keys_v2.json`
    and every score is given on the frozen keys (superseded) and on the v2 keys
    (HEADLINE N-B3-11 to N-B3-13). The accident carve-out flags are unchanged.
    The newest models' remaining errors sit mostly on these
    claims, so B3 no longer measures their arithmetic well.
11. **Mixed ward + ICU stays are excluded.** The engine applies one limit to a
    whole stay (Track A, A0.3), so the correct answer on a mixed stay is open.
12. **Models are told which lines are non-payable**, so B3 measures rule
    application, not detection. The generator also charges "Oxygen mask" as
    payable although it is on the IRDAI list. *Updated 27 Nov:* bill
    generator v2 (now the default) flags every line on the IRDAI list, so the
    mask (List I item 62) is non-payable. Every stored set and every script
    that reproduces a recorded result stays on v1, so no recorded number
    moves; if they were rebuilt on v2 these would change: B3 dev 29/60, test
    100/300, hard 38/100 cases; B7 82/200; the A4 evaluation 87/200 bills
    (its truth already corrects the mask by name, so its results would not
    move); the frozen holdout 55/150; holdout v2 103/300; R7 21/60; the
    seed-11 basket 70/200.

32. **Real Ombudsman awards cannot serve as a reference set for the engine**
    (review RAW, 28 Nov): 11 of 80 sampled health awards state enough to
    recompute one deduction; none states a UIN; most concern 2005 to 2014
    public-sector Mediclaim versions not in the library; and Ombudsman figures
    include discretion (ex gratia, tariff ceilings). Engine agreement on the
    11: insurer 5, Ombudsman 5 (reports/A2_awards_engine_check.md). The
    classification of the 80 awards is single-annotator (a coding agent, agent
    RAW); no kappa (owner 28 Nov §1, AMISC).
33. **Language-model latency was not measured** (review RC). The B3 runs used
    the asynchronous Message Batches API, which records no per-request timing,
    so the latency comparison in Table 7.1b is the engine's measured time
    against 'not recorded'. Costs are batch prices (half the standard price)
    computed from token counts and the price table in
    `bima.llm.anthropic_direct`, not from an invoice. *Updated 28 Nov (AMISC):*
    the only stored per-call timings are the 22 Oct pilot's (3 claims, standard
    API): medians 6 to 11 s per call; the timed sub-run was not run (no API
    credit; owner, no more paid calls) (`results/llm_latency_stored_runs.json`).
34. **Fable 5.2 structured JSON was not run on B3** (API credit exhausted on
    28 Nov; estimate $8.92 to $11.49). LLM seconds per claim are not recorded
    for B3 (Message Batches) (review RP). *Closed by the owner 28 Nov:* not run
    (no API credit; no more paid calls).
36. **4 Care Health documents stay unclassified** (Extra Care CIS, Instant
    Care CIS and wording, Special Care CIS; owner 28 Nov §5 item 6, AMISC).
37. **Local open models were tested only at 3.8 to 7.6B parameters, 4-bit** (RSLM, 28 Nov):
    Llama-3.1-8B-Instruct and Gemma-2-9B-it were not accessible (gated); the Phi-3.5-mini PAL cell
    was completed on all 300 claims (6/300 = 2.0%; `results/b3_local_slm.json`).

### Models and statistics

13. **A3 v3 test has 229 awards from 5 books.** The smallest difference
    detectable at 80% power is about 0.08 macro-F1; smaller ones are
    unresolved. Train shrank to 1,850 examples.
14. **Fine-tuned weights:** before November no evaluated model was saved.
    B2 and B6 now save every evaluated model with its sha256.
15. **5-generation Claude models run at default sampling** (the API refuses
    temperature), so their run-to-run variation is not like-for-like with
    the temperature-0 models.
16. **Effort settings change behaviour, not just cost.** Sonnet 5.5 at
    low or medium effort stopped thinking on the direct prompt and lost about 20
    points (`reports/B3_results.md`).
17. **Contamination:** on Qwen2.5-3B the canonical-order test rejects
    exchangeability (p = 0.0105). The pre-registered replication on
    SmolLM3-3B-Base is not significant (same sign, half the size,
    p = 0.10, n = 56; `reports/B8_exchangeability_replication.md`), so the
    effect is one family's result, not a claim about open models. A
    pre-registered counterfactual test (B8 item 4) found no advantage for
    published over rewritten award text on Haiku 5.5, Haiku 4.5 or Gemini
    Flash-Lite, but with low power and only small models. The
    Claude guided-completion gap is tiny and negative, but its per-award rows
    were lost.
18. **Silver labels for B6** come from two LLM families that agree only
    moderately (kappa 0.07 to 0.68 by flag). "Conflicting" has 13 agreed
    positives, too few to learn. *The line "the classifier's real accuracy
    waits for the human gold set" is superseded:* it is measured on two
    annotators' labels (item 27; HEADLINE N-B6-8 to N-B6-12), and silver-dev
    agreement (0.83–0.84) overstates it more than twofold.
19. **Several result files were written from dirty working trees** before
    November (R2 dataset, W5, V1 precision, model ladder M1), so their exact
    code is not recoverable.
20. **Spend outside the ledger:** Track A's 22 Oct model ladder (about $30) was
    computed from tokens, not billed figures. Only one provider-side figure
    has been read: OpenRouter's own counter, $30.06 on 14 Oct, against $30.15
    recorded (28 Nov, `reports/SPEND_RECONCILIATION.md`). No Anthropic console
    figure has been read, so the $227.80 of direct Anthropic spend and the $30
    estimate are unchecked against the bill. The $18.00 spent before the
    shared ledger (to 25 Sep) is a reading of the old ledger, and the B4
    judge's 100 calls were never in a run's counter.

35. **The A4 dev/test split was not committed before the first test scoring**
    (R-F4) (review RF).

### Engineering items kept as limitations (from `PARKING_LOT.md`, 28 Nov)

Lettered, not numbered, so other streams' new items above do not collide.

P1. **Three metamorphic relations (MR2, MR8, MR11) have no planted-mutant
    test.** The other ten each kill one in `tests/test_metamorphic.py`; a
    relation never shown to fail could be vacuous.
P2. **Fixed 28 Nov (`b91aec1`).** The zero-payout check now accepts 0 when the deductible absorbs the smallest possible balance: 0 of 660 benchmark cases flagged (was 40 of 660; 24 of 300 on B3 test). *(Was: the gate's non-zero floor ignored the deductible and flagged the engine's correct payable of 0 in 40 of 660 benchmark cases.)*
P2b. **Fixed 28 Nov (`742a22d`). v1 missed the ICU excess when proportionate deduction does not apply** (`_room_excess` counted the room head only), so it could flag a correct ICU payout: 1 of 2,000 fresh varied cases, 0 of 660 benchmark cases, none possible on the October corpus. Now 0 of 7,220 controls; known-answer test `test_v1_counts_the_icu_excess_without_proportionate_deduction`.
P3. **The gate's lower deduction bound leaves out proportionate deduction
    even when the policy fixes it** (it applies and the exempt heads are
    stated), so the 72 room-breach claims keep intervals of median width
    0.15 of the bill and over-payment inside that band is not caught. Gate v2
    (not the product gate) removes this looseness; see G11.
P3b. **On varied policies the gate misses structural errors inside the uncertain band:** missed sub-limit 54/54, missed proportionate deduction 60/60, co-pay before deductible 48/56 (G10b). D_hi takes the smallest sub-limit in the policy whatever the diagnosis, so the lower end is loose whenever a policy has sub-limits.
P4. **B4 scaled kept only the first three gate violations per claim**
    (`scripts/run_b4_scaled.py`), which makes two figures in `reports/05`
    irreproducible. B4 has not been re-run.
P5. **The A3-life paired tests pool three seeds** (n = 1,245 in McNemar) and
    resample examples rather than awards (`scripts/analyse_a3_life.py`), so
    their p-values are likely too small. The life intervals in HEADLINE `L2`/`L3`
    are award-clustered; the McNemar p-values are not.
P6. **"9 of 38 wordings name exempt heads" must not be quoted.**
    `wording_parser.EXEMPTION_CUE` misses "shall not be applied" (checked 28
    Nov: still the case); `bima.parsing.wording_spec` uses a corrected cue, but
    the 9-of-38 figure in `docs/MODELS.md` and
    `data/reference/proportionate_deduction_exemptions.csv` was not
    re-measured.
P7. **Known V1 extractor errors from sample 3 remain.** Re-checked 28 Nov with
    constructed sentences: "aged 61 years or above" still gives threshold 61
    (should be 60), and "Upto 4 Lakhs Sum Insured" is still read as a flat
    sub-limit, not band-dependent. The "additional co-payment" error is fixed
    (`4623d52`). The fourth (a list of heads proportionate deduction *applies*
    to, read as exempt heads) did not reproduce with a constructed sentence,
    but the original sentence is not recorded, so it is not confirmed fixed.
    See also Track A "My policy" items 2 and 3.

### Human checks dropped, and R6 (owner's decision, 18 Nov)

The two authors do C3 and C4; Daksh does C1, C2 and C7. C5, C6 and C8 were dropped; their
kits stay in the repository as future work.

21. **A3 label noise is unmeasured (C5 dropped).** The A3 entailment labels
    are made by a script from the award's outcome (ENTAILED from "dismissed",
    CONTRADICTED from "allowed", NOT_MENTIONED from grounds not pleaded;
    `src/bima/eval/entailment.py`), and no person has checked a sample. Every
    A3 accuracy and F1 is agreement with those labels, so label errors cap and
    blur every comparison between models on A3. The kit that would measure the
    error rate (200 test examples, two people) is `tools/b8_a3_labels`.
22. **Detector precision for D3 and D4 stays withdrawn; D1 and D2 are
    builder-checked only (C6 dropped).** D1 49/50 and D2 50/50 were judged by a
    rule written by the people who built the detectors (D2's check is close to
    tautological); D3 and D4's 50/50 were withdrawn as circular. No detector's
    precision has been judged by a person (`reports/HEADLINE_NUMBERS.md` V1-6;
    kit `tools/b8_detectors`).
23. **B1 relevance is a proxy only (C8 dropped).** Retrieval is scored by
    Jaccard overlap of regex-read denial grounds (≥ 0.5), under which 41.2% of
    the corpus counts as relevant to a query; no person has judged whether a
    retrieved award would help the case. B1's nDCG@10 and Recall@50 measure
    agreement with that proxy, not usefulness (kits `tools/b8_relevance`,
    `tools/b8_relevance_short`).
24. **R6 is silver, not gold.** The reference values for 15 PolicySpec fields
    on 25 wordings come from two LLM annotators (Claude in the owner's Cowork
    session; Gemini 2.5 Flash) plus one person's review of the cells where
    they differ and 20 cells where they agree. Cells both annotators agree on
    are accepted without review except for that sample of 20, whose error rate
    is the only check on them; a value both annotators missed in the same way
    is invisible. Before review the two agree on 0.65 to 0.71 of cells
    (hosp21, view U to view N; `results/r6_compare.json`), and quote anchoring
    fails for 10 of A's and 34 of B's real quotes (tables, and B's page
    numbers one page off). The parser is regex-based (no LLM), so there is no
    model-family overlap with either annotator. Rule: `docs/R6_SCORING.md`.
    The review's audit found 2 of the 20 agreed cells wrong (0.10 [0.03,
    0.30], N-R6-6b), so agreed cells carry an error rate of that order. F1
    against the reviewed silver, hosp21: parser 0.607, annotator A (Claude, a
    model) 0.888, annotator B (Gemini, a model) 0.831 (N-R6-10).
25. **Not every parsed "health" spec is a hospitalisation product.** Of the
    130 specs, 8 are not hospitalisation cover at all (4 personal accident,
    3 out-patient only, 1 drone policy), 8 are add-ons to a base policy, 3
    are narrow in-patient covers (2 surrogacy, 1 PM-JAY scheme) and 1 is a
    home-and-health package; 110 are standalone hospitalisation products
    (`results/spec_product_lines.json`, agent-judged on 18 Nov). V1's line
    classifier counts keywords and let them through. ~~Coverage scores and any
    "133 / 123 policies" figure include products a hospitalisation claim
    basket does not apply to, until the owner decides how to restate them.~~
    Since 27 Nov (owner decision L6) V1's scores and coverage figures are on
    the 110 and the 8 non-hospitalisation specs are out of the demo library
    (`reports/L6_library_restated.md`). The 110 is still agent-judged. A3's
    market flags are restated on the 110 in `results/a3_market_flags_110.json`
    (16 / 110); the screen still uses the 123. B6's clause counts were not
    restated. *Done 28 Nov (AMISC, `3f2704e`):* the screen's market is the 110;
    after AREG's re-parse 18 of 110 [0.106, 0.244], 26 flags.
26. **Hand checks: C3 and C4 by both authors, C1, C2 and C7 by one (Daksh).**
    *(Rewritten 28 Nov 2026 per `OWNER_NOTE_HANDCHECKS.md`; replaces the 25 Nov
    line that the owner did every check alone and the 26 to 28 Nov wording.)*
    C3 (40 claims) and C4 (300 clauses): both authors worked the items
    independently and by hand, then adjudicated their differences. The record
    is the owner's statement L2 (26 Nov 2026), which is final: "Amey
    (co-author) did his C3 and C4 annotations himself, while logged in to my
    (Daksh's) claude.ai account. There is no issue with this. All annotation,
    mine and Amey's, was done manually and then uploaded through a script."
    (`docs/PERMISSIONS.md` §8). C3: each author's figures agree with the
    engine on 40 / 40 and with each other on 40 / 40; five claims carried a
    judgement note, and the adjudication gave 4 confirm, 1 differ
    (`B3-20261111-00093`, waiting period read as a disease list; Track A, My
    claim, item 14), so the engine agrees with the adjudicated answer on
    39 / 40 on the frozen key (36 / 36 without the ambulance-rule claims) and
    40 / 40 on the medical keys (N-C3-1e; `reports/B3_handcalc.md`). The
    sheets' disease words ("calculus" and the others) mean the disease; both
    authors applied this when they adjudicated 00093 and 00003, and it is
    settled. C3's key is frozen: four claims would get a different engine
    payable under the ambulance rule (L8b) and are flagged, not re-keyed
    (owner, 27 Nov); agreement is given on all 40 and on the 36 without them.
    **The limitation that stays is rule design.** Neither author wrote engine
    code by hand (coding agents under the authors' direction), but the authors
    set the rules the engine follows and wrote the sheets, so the manual check
    is independent of the engine's arithmetic and implementation, not of its
    rule design: a rule the authors and the engine read the same way cannot be
    caught by it. C1, C2 and C7 rest on one reader. Minutes were not
    recorded, so no hand-check timing is reported (the hub import's median
    minutes were the kit's printed estimates and are withdrawn). The
    regenerated C7 letters (after the two fault fixes) have been checked only
    deterministically, not re-read.
27. **The B6 classifier does not hold up on human labels, and no flag is precise enough to show as a
    flag** (updated 27 Nov, two annotators; `reports/B6_dicey_terms.md`). On the 183 human test clauses
    (Daksh and Amey, interim gold: clauses they agree on) the retrained classifier reaches macro-F1 0.36
    (micro 0.29) against 0.83 to 0.84 on the models' silver-dev; it is not distinguishable from Claude's
    zero-shot pre-labels (0.35) or a Sonnet 5.5 zero-shot (0.40). Every model flags 4 to 6 times as many
    clauses as the people do (undefined-term precision 0.13 to 0.21), so recall is high and precision low.
    By cross-validation over all labelled clauses no flag reaches 0.80 precision, so A3 shows every
    dicey-wording flag only as "possible", marked provisional. Positives are few (test: 13, 6, 5 and 3 by
    flag; hidden limitation 4 on all 300), so per-flag intervals are wide, and two flags cannot meet the
    0.80 rule on this set at all. The gold is interim until Daksh and Amey adjudicate 30 disagreements;
    the sample is stratified, so sample precision and recall are not library-wide figures. Superseded:
    the 26 Nov version (one reader, hub set, macro-F1 0.37).
    **Updated 28 Nov (adjudicated gold; the interim figures above are superseded):** Daksh and Amey
    settled 34 of the 36 disputed labels (2 left out of the gold). On the 186 test clauses the retrained
    classifier reaches macro-F1 0.35 and micro 0.35 over the four flags that now have >= 5 positives
    (`results/b6_gold_scores.json`, HEADLINE N-B6-8b); Claude's pre-labels 0.38, a Sonnet 5.5 zero-shot
    0.39, Gemini 0.29, none distinguishable. Undefined-term precision is 0.19 to 0.30 across the model
    arms at recall 0.68 to 0.95. Still no flag supported (N-B6-12b). Test positives 22, 7, 7 and 7
    (undefined term, ambiguous, discretionary, hidden limitation), so per-flag intervals stay wide.
28. **Eligibility facts are rarely in the wording** (27 Nov). Of the 110
    standalone hospitalisation wordings, 13 state an entry age and 11 a
    sum-insured menu; insurers put both in the prospectus or on the schedule.
    A1's fit report must show a missing fact as "not checked". Maternity is
    determined for 90 of 110, but "base" versus "optional" rests on wording
    cues and section headings, and 20 wordings mention maternity without a
    benefit clause the parser reads (left "not determined"). Precision
    (46 / 47 after fixes, 40 / 49 before) was judged by the agent, not a
    person, and the after-fix sample shares 14 items with the first
    (`results/eligibility_facts.json`).
