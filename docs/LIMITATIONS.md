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
   (`reports/V1_step1_parse.md`). A misread rule gives a wrong estimate with a
   real clause cited next to it.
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
   spares only medicines; the 2020 product-filing guideline was not supplied
   and is itself superseded), so the range stays
   (`docs/REGULATORY_FINDINGS.md` section 5).
6. **ICU charges are paid as billed.** ICU days are not checked against the
   ICU limit, and a bill with room lines at more than one rate uses the
   highest for every room day.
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
   precision, judged by an agent, not a person), and a free-look period under
   30 days is not raised, because the sale date that decides which rule
   applied is not asked.
9. **The synthetic demo's charge levels are invented** and its yearly fund
   model is not IRDAI's monthly Annexure 9 calculation.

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
   on file (B5, 17,304 cells) are for 11 HDFC ERGO products, none of them among
   the 110 candidates; only a quote the user types is used. The "lowest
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
   slots right (0.66) and completes 16 of 50 dialogues; it misses common
   phrasings of the household ("Me 38, wife 35", "myself 50", "we are both
   29", "दो बच्चों के लिए"). With a model as orchestrator 0.96-0.97, but the
   model is off by default (item 10). The profile is always shown and editable.
8. **The fact lock checks figures, not meaning.** It refuses amounts, dates,
   periods, percentages, clauses and UINs no tool produced, and a short list of
   recommending phrases; it does not check that a sentence uses a correct
   figure in the wrong place, and bare counts and ages are not checked.
   Measured on 2,410 model first attempts against an independent checker: it
   raises **332 false alarms** for figures in clause quotes the model was
   shown (its allow-list holds the explainer's facts, not the quotes), costing
   a regeneration on 17% of explainer turns; it **does not read Hindi section
   words** (धारा, खंड), so a Hindi clause number goes unchecked (10 replies);
   and it allows figures the template computed that the model was not shown
   (14). On planted faults it caught 960 of 960.
9. **Eligibility edge cases (step 5, against an independent script).** A child
   aged 0 is compared with a minimum in days (91 days) and the policy is
   excluded, though a child of 0 whole years can be 0 to 364 days old (22 of
   11,000 pairs; it removes the only "eligible" policy for 2 of 100
   profiles); a maternity waiting period is checked only against a planned
   date, so a policy with no stated waiting period is "eligible" when no date
   is given (8 pairs). Ties are broken by product name case-folded, which
   ADVISOR.md does not say.
10. **No orchestrator model passed the pre-registered bar** (step 5): neither
   Haiku 5.5 nor Sonnet 5.5 describes the fit report when the profile becomes
   complete often enough (7/50 and 27/50 final turns), and both fail the
   scenario and abstention criteria as written (mostly on declines that quote
   a policy figure). The demo runs the template path; a model is an opt-in.
11. **The explainer's typed path is keyword routing.** Field questions without
   the field's word fail on the template (PED waiting period 9 of 27,
   specified-disease 12 of 27), "buy" or "pregnancy" in an explainer question
   routes it to the advisor (44 of 350), Hindi "रूम रेंट" is not a room-rent
   keyword, and a typed "how much will I pay" question with figures is not
   computed (the scenario form is). Explainer gold is the parse, so a wrong
   parse answered faithfully counts as right; the template's citation lands on
   one of the field's evidence pages for 28% of answers.
12. **The step-5 sets are synthetic and written by the agent that ran them**
   (one writer's phrasing, no users), and the profiles are the advisor's own
   generator.

---

## Track B

Research limitations and threats to validity, in plain words (B10). Each one
names the file where the evidence is.

### Data

1. **No human labels anywhere in the corpus results.** Outcome, denial
   grounds, A3 entailment labels, B1 relevance, V1 detector precision and
   W5's filter check all come from rules or from Claude agents. The human
   kits now exist (`tools/b8_*`, `tools/term_review`, `tools/handcalc`,
   `tools/r6`) but have not been filled in. On 18 Nov the owner kept five
   checks (C1 R6 review, C2, C3 hand calculation, C4 term labels, C7 letter
   review) and dropped three (items 21 to 23).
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
   and states medical conditions, and is to be published **unredacted** as a
   dataset on the owner's decision (N3); see `docs/PERMISSIONS.md` §0 and the
   datasheet. It is **public** on Hugging Face since 28 Nov 2026
   (`dakshchpra12/bima-sahayak-ombudsman-awards`, "No licence granted; research
   use only"), with phone numbers (2,386 records by pattern), addresses and
   emails as they are. Aadhaar-shaped and PAN-shaped numbers are masked by
   pattern (37 and 8 occurrences); a number written another way (for example
   12 digits without spaces) is not caught. (b) Inside the app, award text is **always redacted** first
   (`bima.privacy.redact.redact_award`, owner's decision of 14 Oct, confirmed
   16 Nov): no screen, letter or precedent snippet shows a complainant's name.
   The redactor's held-out recall is 0.835, so about one mention in six can
   still leak; anything shown publicly needs a human look as well.
7. **Market coverage is measured, and low for health** (16 Nov, against the
   owner's IRDAI downloads, plus the 16 Nov crawl of insurers' own sites): 71
   of 691 retail individual health products (10.3%) and 265 of 971 active
   individual life products (27.3%) have a held document. The health list
   stops at FY2022-23 and marks nothing withdrawn, so health coverage is a
   floor; held health UINs filed after the list ends are counted separately
   (`reports/B4_coverage.md`). LIC, HDFC Life and ICICI Lombard blocked the
   crawler (HTTP 503 or a firewall on robots.txt), so their gaps remain.
8. **The B1 benchmark cannot be regenerated as run:** query ids were not
   saved, the run used the pre-dedup corpus, and the code of the day is not
   recoverable.

### Synthetic claims (A1, B3, B4, B7)

9. **Synthetic, one layout family, no handwriting, hard-coded price bands with
   no cited source.** B3's sets are a stress mix chosen to make rules
   interact (22% repudiated in the pool, 30% with a deductible), not a sample
   of real claims.
10. **Answer-key ambiguity was found after the main B3 run** (11/300 test
    claims: "calculus", accident carve-out). Results are reported with and
    without them. The newest models' remaining errors sit mostly on these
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
    positives, too few to learn; the classifier's real accuracy waits for
    the human gold set.
19. **Several result files were written from dirty working trees** before
    November (R2 dataset, W5, V1 precision, model ladder M1), so their exact
    code is not recoverable.
20. **Spend outside the ledger:** Track A's 22 Oct model ladder (about $30) was
    computed from tokens, not billed figures. No spend has been reconciled
    with a provider console.

### Human checks dropped, and R6 (owner's decision, 18 Nov)

The owner and Amey do C1, C2, C3, C4 and C7. C5, C6 and C8 were dropped; their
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
    term-flag market population ("123 in-patient", a file-name filter) and
    B6's clause counts were not restated.
26. **Hand checks: two people for C3 and C4, one for C1, C2 and C7 (owner's
    statement, 26 Nov 2026, lead prompt L2; replaces the 25 Nov line that the
    owner did every check alone).** "Amey (co-author) did his C3 and C4
    annotations himself, while logged in to my (Daksh's) claude.ai account.
    There is no issue with this. All annotation, mine and Amey's, was done
    manually and then uploaded through a script." The page therefore did not
    observe answers being entered item by item. C3 now has between-person
    agreement (40 / 40, and each person 40 / 40 with the engine), but both
    people read the same sheet, so a rule the sheet states ambiguously
    (gallstones as "calculus", the ICU limit as the eligible rate; five claims
    carry such a note) could be read the same wrong way by both. C3's key is
    frozen: four claims would get a different engine payable under the
    ambulance rule (L8b) and are flagged, not re-keyed (owner, 27 Nov);
    agreement is given on all 40 and on the 36 without them. C1, C2 and C7
    rest on one reader. Minutes were not recorded, so no hand-check timing is
    reported (the hub import's median minutes were the kit's printed
    estimates and are withdrawn). The regenerated C7 letters (after the two
    fault fixes) have been checked only deterministically, not re-read.
27. **The B6 classifier does not hold up on human labels.** Scored on the 198
    human-labelled test clauses it reaches macro-F1 0.37 (0.82 on the
    models' silver-dev), below Claude's zero-shot pre-labels (0.40), and no
    flag reaches 0.80 precision on the human dev set, so every flag is shown
    only as "possible" (`results/b6_gold_scores.json`). Positives are few
    (dev: 0 to 18 per flag), so the per-flag numbers are noisy.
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
