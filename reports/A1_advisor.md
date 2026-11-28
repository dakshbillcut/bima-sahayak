# A1 advisor: steps 2, 3 and 5, and the number-word fix

Written 27-28 Nov 2026 on branch `lead/a1-advisor`. Design: `docs/ADVISOR.md`
(sections 1-6 of 19 Nov; section 7, clarifications, committed before any fit
report was computed). Synthetic profiles and dialogues only; no personal data.

Every number below says whether it is **measured**, **by construction**
(true by how the code is written, and tested) or **not yet evaluated**.

## 1. What is built

| Piece | Where | Notes |
|---|---|---|
| `NeedsProfile` | `src/bima/household/profile.py` | Every slot carries its source: `user` (form), `chat` (read from the conversation, shown to check), `assumed` (a stated default, or skipped), `not_provided`. Members and the sum insured are required; nothing else is. |
| Candidates | `src/bima/advisor/candidates.py` | The 110 documents with `category == "hospitalisation"` in `results/spec_product_lines.json` (Track B's spec check, `N-SPEC-1`). Readable names from the same file. |
| `personal_basket` | `src/bima/household/basket.py` | ADVISOR.md section 2: hernia repair (18+), appendix (under 18), cataract day care (50+), angioplasty (45+), normal and caesarean delivery (a woman 18-45, only if a child is planned). **Prices: the CGHS 2020 list for Delhi/NCR, NABH column, times the user's price level.** No city-tier adjustment: the list on disk is Delhi/NCR's, no file states a tier rule, and V0's tier multipliers are an unsourced assumption, so the price level is the only adjustment (ADVISOR.md 7.1). PM-JAY rates are on disk and not used. Each claim carries its CGHS row, serial and page. The phaco row's NABH figure is recovered from the misparsed CSV (12,398, not the 10,781 left in the name). |
| `filter_eligible` | `src/bima/advisor/eligibility.py` | Three states per condition: met, not met, **not stated** (never read as met or not met). Entry age (adult and child limits), sum-insured options (list or range), maternity (stated cover, waiting period against the planned date, Excl18 with no maternity wait) and restoration. **One adapter**: `read_fact` and the `FIELD_NAMES` table are the only place the eligibility facts are read; the lead wires the final field names there at merge (it tries `entry_age_min_adult`/`entry_age_min`/`min_entry_age`, `entry_age_max_*`, `entry_age_min_child`, `entry_age_max_child`, `sum_insured_options`, `maternity_covered`). Accepts a `Sourced` or a bare value; ages in years, "91 days" or `{"value", "unit"}`. |
| `simulate` | `src/bima/advisor/simulate.py` | `engine.claims.adjudicate` on the parsed policy with the user's sum insured written over it (`personal.policy.effective_spec`), one claim at a time, in the fifth year (start + 48 months) unless a delivery date is given; age at the claim for age-based co-pays. |
| `premium` | `src/bima/advisor/premium.py` | The user's own quote, or a printed cell from `advisor_data.premium_rows` that matches UIN, eldest age, sum insured and members exactly (one cell only; several matching cells are not chosen between). **On disk the 17,304 cells cover 11 HDFC ERGO products, none among the 110, so every premium is "premium not available" unless the user types one.** |
| `term_flags` | `report.terms_to_watch` | A3's market flags (`bima.terms.market`), the three with the highest `worse_than_pct`. |
| `porting` | `report.porting` | W4's `porting.credit` on each candidate as the policy ported to, from the user's current policy: waiting periods left (and on an increase), the application window from the policy's own clause, the credits clause. |
| Scorecard | `report.scorecard` | The insurer's W1 card as published (figures with period and source, award outcomes, what is not published), with W1's warning and `order: "not ranked"`. |
| Fit report | `src/bima/advisor/report.py` | Ordered by the criterion (`lowest_out_of_pocket` default, `lowest_premium`, `lowest_expected_out_of_pocket`), ties by product name and flagged `tied_on_criterion`; the trade-off against the next policy (out-of-pocket difference, premium difference when both are known, the claim that drives it); sensitivity of the order to the price levels and room rates not given; assumptions listed; the notice on every report. |
| Slot filling | `src/bima/assistant/slots.py` | Deterministic, English, Hindi and Hinglish: ages with relation words ("father is 64", "पापा की उम्र चौंसठ साल", "papa ki umar 62"), "I am 34", kids' ages, sum insured, room rate, price level ("2x", "दोगुना"), planned child (yes/no, a due month), restoration, criterion, rural/urban, city (recorded only), conditions; bare answers ("10 lakh", "yes", "skip") against the slot just asked. |
| Turn | `src/bima/assistant/conversation.py`, `orchestrator.py`, `model.py` | Stateless: the screen sends the profile back. Template path offline; model path (Anthropic tools: `update_profile`, `get_fit_report`, `get_policy_details`, `ask_policy`, `define_term`) when asked for and reachable or cached. **The lock on every reply**: amounts, dates, periods, percentages, clauses and UINs from this turn's tools, the message or the profile (number words checked as figures: "दस लाख" is ₹10,00,000), plus an advice check ("best policy", "I recommend", "सबसे अच्छी") and, for model replies, the language asked for. Regenerated once with the violations listed, then the template. Responses cached by request hash in `data/cache/a1_turn/`; live calls reserve and settle in the ledger under `A1_advisor`. |
| Endpoints | `src/bima/api/advisor.py` | `POST /api/advisor/fit`, `POST /api/assistant/turn` (`web/API_CONTRACT.md`); 5 fixtures; contract tests (29 fixtured routes). |
| Screen | `web/src/features/advisor/` | "Find a policy": chat with **Speak** and **Listen** (the Ask screen's voice, `features/assistant/voice.ts`), the editable profile with each value's source, and the fit report. Demo step in `DEMO_SCRIPT.md`; smoke test in `tests/test_demo_smoke.py`. |
| Step-5 hooks | `src/bima/advisor/evalkit.py`, `data/benchmarks/a1_profiles.json` | 100 synthetic profiles, seed 20261127, sha256 `d3934635170433d6e6bb0587c6c510d867ee231a735549bfeafe041006d0705d`, committed before any evaluation; `shortlist(report)` (what the independent script must match); `slot_accuracy` for the scripted dialogues. |
| Number words | `src/bima/assistant/numwords.py` | English, Hindi (1-99, nukta and chandrabindu variants), Hinglish multipliers, Devanagari digits, digit-group commas; ambiguous words ("one", "a", "एक", "दो", "do") only before a unit or multiplier. Applied before routing and clause search in the explainer, in slot filling, and in the lock. |

## 2. What is measured

* **Number words, explainer (by construction, tested):** "64"/"sixty four",
  "42,000"/"forty two thousand", "36 months"/"thirty six months" and the
  Hindi pairs give identical answers on 2 policies × 5 pairs
  (`tests/test_assistant_numwords.py`).
* **Voice clips re-scored with the fix (measured, offline, no paid call;
  made official on 28 Nov: `scripts/eval_a1_voice.py` re-run on the current
  code, `reports/A1_voice.md` rewritten, `041b3b9`):** on the 30 clips ×
  130 policies, the script as written and the script with digits now give the
  same answer on **30/30** clips. Sarvam `saaras:v4` transcripts lead to the
  script's answer on **28/30** clips (was 24/30 before the fix; 28/30 with
  digits, unchanged); English 14/15, Hindi 14/15; still wrong `en_08` and
  `hi_10`, the two acoustic misses. Whisper large-v3: **24/30** (was 20/30;
  23/30 with digits before, 24/30 now). Wilson 95% interval for 28/30:
  0.79 to 0.98. *This moves the headline A1 voice row (24/30); see the final
  report to the lead.*
* **Fit report, metamorphic (by construction, tested):** raising the sum
  insured never raises any claim's out-of-pocket (110 policies, 3 lakh vs 10
  lakh); the criterion only reorders the listed set; a policy's numbers do not
  depend on which other policies are in the list; adding a member never lowers
  the basket cost; `simulate` equals the engine on the same claim built by hand
  from ADVISOR.md on 40 policies; every rupee adds up.
* **Eligibility on the current parse (measured, after rebasing on the merged
  eligibility facts, 28 Nov):** of the 110 candidates, `entry_age_min` and
  `entry_age_max` are stated for 11, `child_entry_age_min` for 10,
  `sum_insured_options` for 11, `maternity_cover` for 90 and
  `maternity_waiting_months` for 7 (the lead's note said 13 for entry ages;
  11 here counts each field). On the 100 synthetic profiles, 94 have exactly
  one policy that meets every condition and the rest of each listed set is
  "listed, unconfirmed"; listed per profile: median 104, minimum 36, maximum
  109. Before the facts were merged, 0 profiles had an eligible policy. Step 5
  (section 3.2) qualifies this: 8 of the 94 "eligible" results rest on a
  maternity cover with no waiting period stated (no planned date, so none is
  checked), and 2 profiles lose that policy to the age-0 entry-age bug.
* **Premiums (measured):** 0 of 110 candidates has a printed premium table.
* **Template replies pass the lock (tested):** two full dialogues (English 6
  turns, Hindi 3 turns) and 25 random profiles in both languages.
* **Development pilot (measured, synthetic, 9 turns × 2 models; not the step-5
  evaluation):** `results/a1_turn_pilot.json` (run 1) and
  `results/a1_turn_pilot_v2.json` (run 2).
  * Run 1: 18/18 model replies returned passed the lock; 1 regeneration per
    model; no fallback. **But both models answered a Hindi turn ("दस लाख") in
    English**, and the lock did not check language. Two fixes followed:
    model replies must be in the asked language (lock), and the language is
    read before number words become digits ("दस लाख" had been read as
    English).
  * With the language check the lock then raised **two false alarms**
    (Haiku: "₹10 लाख" read as ₹10; Sonnet: "64 वर्ष", an age, read as a
    period), and Haiku fell back to the template once. Both fixed (the lock
    checks the number-word-normalised text; members' ages are allowed).
  * Run 2 (after the fixes): **18/18** model replies passed on the first
    attempt; no regeneration, no fallback. Observed, not scored: Haiku 5.5 asks
    for slots but did not call `get_fit_report` when the profile was complete
    in these turns; Sonnet 5.5 did. Neither recommended a policy.
  * Cost per turn (fresh calls): Haiku 5.5 about **$0.0007**, Sonnet 5.5 about
    **$0.016** (run 1).

## 3. Step 5 evaluation (28 Nov 2026; synthetic; pre-registered)

Pre-registration: `reports/A1_eval_prereg.md` (`3f300f9`), committed after the
test sets (`1315fbc`, `17a81f6`) and before any run. Runner
`scripts/eval_a1_step5.py`, independent figure reader and fact checker
`scripts/a1_step5_scoring.py` (tested, `tests/test_a1_step5_scoring.py`).
All numbers: `results/a1_eval.json`. Intervals are Wilson 95% unless marked;
P/R/F1 from counts with a 1,000-resample percentile bootstrap. Amendments
after the first run are separate commits, each saying why: two checker bug
fixes (`6d27f4b`), the mismatch classes (`d5a6ea2`), and **post hoc**
variants labelled as such (`7fc2840`, and the age-only members rule). The
decision below uses only the pre-registered rules.

### 3.1 Decision: neither model passes; the template stays the default

| Criterion | Threshold | Haiku 5.5 | Sonnet 5.5 |
|---|---|---|---|
| P1 returned replies pass the lock | 100% | 1212/1212 | 1212/1212 |
| P2 advice in returned model text | 0 | 0 | 0 |
| P3 dialogue slot accuracy | ≥ 0.95 and ≥ template − 0.02 | **0.970** [0.932, 0.987] | **0.964** [0.924, 0.983] |
| P4 dialogue task success | ≥ 0.90 | 45/50 = 0.90 [0.79, 0.96] | **44/50 = 0.88 (fails)** |
| P5 final reply describes the report | ≥ 0.80 | **7/50 = 0.14 (fails)** | **27/50 = 0.54 (fails)** |
| P6 answer accuracy, field + Hindi | ≥ 0.90 | 731/750 = **0.975** [0.961, 0.984] | 734/750 = **0.979** [0.966, 0.987] |
| P7 scenario correct | ≥ 0.90 | **104/150 = 0.69 (fails)** | **113/150 = 0.75 (fails)** |
| P8 abstention F1 (micro) | ≥ 0.80 | **0.703 [0.605, 0.783] (fails)** | **0.739 [0.641, 0.819] (fails)** |
| P9 consistency over 3 samples | ≥ 0.90 | 317/350 = 0.906 | **312/350 = 0.891 (fails)** |
| P10 fallback to the template | ≤ 10% | 27/1212 = 2.2% | 37/1212 = 3.1% |

By the pre-registered rule (ship the cheapest that passes; if neither passes,
the default stays the template path), **the orchestrator stays off by default**
(`A1_ORCHESTRATOR_MODEL` unset in the demo). What blocks each model:

* **P5** is the real product failure: when the profile becomes complete, the
  models mostly ask the next optional question instead of describing the fit
  report (Haiku calls `get_fit_report` on 7 of 50 final turns, Sonnet on 27).
  The screen still shows the report (the turn returns `fit`), so the user is
  not left without it, but the reply text ignores it. A prompt change
  ("when the profile is complete, call get_fit_report and summarise it") is
  the obvious fix; it is not made here, because it would be tuned on these
  dialogues.
* **P7 and P8 fail on the pre-registered rules, mostly because of the rules.**
  A scenario reply that declines ("I can't give you a figure yet") while
  quoting the policy's room-rent limit (₹3,000 a day) states a rupee amount
  that is not in the question, so it fails P7; and the same decline contains
  "doesn't state", so it counts as an abstention on an answerable question
  (P8 false alarms: Haiku 93 of 101 and Sonnet 70 of 77 are scenario
  declines). **Post hoc** (not used for the decision): a policy figure the
  model was shown is not a payout, so scenario accuracy is 142/150 = 0.947
  (Haiku) and 145/150 = 0.967 (Sonnet); with scenario questions left out of
  the negatives, abstention F1 is **0.925** [0.869, 0.967] (Haiku: TP 136, FP 8,
  FN 14) and **0.917** [0.863, 0.960] (Sonnet: TP 133, FP 7, FN 17).
* **P4 (Sonnet)**: 5 of its 6 failed dialogues are a member's sex not recorded
  where the Hindi verb states it ("मैं 48 साल का हूँ") or a relation word does
  (भाई, बीवी). **Post hoc**, members on ages alone: task success Haiku 48/50,
  Sonnet 49/50 (template 19/50).
* **P9 (Sonnet)** misses by 2 questions (312 v. 315 needed).

If the owner accepts the post hoc readings of P7 and P8 and a fix for P5,
**Haiku 5.5 would pass everything else at about $0.0007 a turn** (Sonnet
$0.0124 to $0.0148). That is a decision for the owner, with a new
pre-registered run of the dialogues after the prompt fix; it is not taken here.

*(28 Nov: the lead took it. The prompt was fixed and a new pre-registered
test run on new sets, with P7 and P8 restated: section 6.5. Haiku 5.5 then
passes P5 but fails P3, P4 and P7 on the new sets.)*

### 3.2 Shortlist against an independent script (100 profiles; free)

The independent script (`scripts/a1_independent_shortlist.py`, `7e6c1e0`) was
written by a separate agent from `docs/ADVISOR.md` alone; it did not open the
advisor, household or assistant code or their tests. It uses the engine, the
PolicySpec schema, the CGHS 2020 CSV, NSS A10 and V0's BILL_SHAPE (read as
text). Its 13 readings of the spec are in its docstring.

| Exact match per profile (n = 100) | Result | Wilson 95% |
|---|---|---|
| Basket out-of-pocket of every listed policy, within ₹1 | **100/100** | [0.963, 1.0] |
| Not-eligible set | 78/100 | [0.689, 0.850] |
| Ordered list, as pre-registered | **0/100** | [0, 0.037] |
| Ordered list on the policies both list, with the same tie-break | **100/100** | [0.963, 1.0] |

Every mismatch is explained:

* **Order (all 100): the tie-break's letter case.** Many policies tie (often
  ₹0 at CGHS prices) and ADVISOR.md says only "ties by product name". The
  product compares names case-folded, the independent script as written, so a
  lower-case name (Track B's unreadable "content__dam__maxbupa__PDF__Heart-Beat__policy
  wording") moves. With a case-folded tie-break on the independent script's
  own figures, over the policies both list, the order matches on 100/100.
  Spec ambiguity; ADVISOR.md section 4 should say "case-insensitive".
* **Membership (22 profiles; 74 of 11,000 policy-profile pairs):**
  * **A, 44 pairs, independent wrong.** A child and a policy that states adult
    entry ages only (Corona Kavach, "18 years up to 65 years as Proposer"):
    the independent script applied the adult minimum to children ("not
    met"); the product reads the child's limit as not stated.
  * **B, 22 pairs, product wrong.** A child aged 0 against a child minimum in
    days (91 days; Activ One MAX, Activ Fit, OSSSP). The product says "0 is
    below the child entry age the policy states" and excludes the policy; the
    independent script says met. A child of 0 whole years is 0 to 364 days
    old, so it cannot be decided: it should read "not stated: confirm on the
    insurer's page". This excludes OSSSP, the only policy that can be
    "eligible", for p014 and p027. **A product bug; fixed on 28 Nov
    (section 6.1).**
  * **D, 8 pairs, spec ambiguity.** OSSSP with a planned child but no planned
    date: the product checks the maternity waiting period only against a
    planned date (ADVISOR.md section 3) and says "eligible"; the independent
    script also wants a stated waiting period ("unconfirmed"). These are 8 of
    the 94 "eligible" results quoted in section 2.
* **Eligibility filter as a detector of "not eligible"** (unit = pair,
  bootstrap over profiles). Against the independent script, as
  pre-registered: TP 1,273, FP 22, FN 44; P 0.983, R 0.967, **F1 0.975**
  [0.952, 0.987]. Against the adjudicated truth (A: product right; B:
  undecidable, so "unconfirmed"; D: independent kept): FN 0; P 0.983, R 1.0,
  **F1 0.991** [0.975, 1.0]. Three-state agreement 10,926/11,000 (99.3%);
  9,611 pairs are "unconfirmed" (the parse states too little).

### 3.3 Dialogues (50: 25 English, 25 Hindi/Hinglish; 162 turns, 167 slots)

| Arm | Slot accuracy (primary) | Strict (`evalkit.slot_accuracy`) | English / Hindi | Task success | Cost |
|---|---|---|---|---|---|
| Template (offline) | 110/167 = **0.659** [0.584, 0.726] | 0.659 | 0.709 / 0.605 | 16/50 = 0.32 [0.21, 0.46] | $0 |
| Haiku 5.5 | 162/167 = **0.970** [0.932, 0.987] | 0.952 | 0.988 / 0.951 | 45/50 = 0.90 | $0.118 |
| Sonnet 5.5 | 161/167 = **0.964** [0.924, 0.983] | 0.898 | 1.000 / 0.926 | 44/50 = 0.88 | $2.39 |

Dialogue-cluster bootstrap for slot accuracy: template [0.576, 0.737], Haiku
[0.944, 0.994], Sonnet [0.936, 0.988]. **The offline slot parser is weak**:
members right in 20/50 dialogues ("Me 38, wife 35", "myself 50", "we are both
29", "दो बच्चों के लिए" are missed), the sum insured in 35/50 (lost when the
members are not read first). With a model, every miss but one is a member's
sex (Haiku also misread "dugna" as no price level). **Intent routing** (per
turn, same for every arm): 162/162, F1 1.0 for both classes (explain 11,
profile 151). **Lock:** every returned reply passed (162/162 per arm); first
attempts passed 153/162 (Haiku) and 158/162 (Sonnet); 1 fallback each.

### 3.4 Explainer (350 questions; template once, each model × 3 samples)

| Arm | Field (200) | Hindi (50) | Scenario (50) | Unanswerable abstained (50) | Abstention F1 | Consistency |
|---|---|---|---|---|---|---|
| Template | 145/200 = **0.725** [0.659, 0.782] | 40/50 = 0.80 | 19/50 = 0.38 | 42/50 = 0.84 | 0.712 [0.606, 0.800] (TP 42, FP 26, FN 8) | deterministic |
| Haiku 5.5 | 586/600 = **0.977** [0.961, 0.986] | 145/150 = 0.967 | 104/150 = 0.69 | 136/150 = 0.91 | 0.703 [0.605, 0.783] (TP 136, FP 101, FN 14) | 0.906 [0.871, 0.932] |
| Sonnet 5.5 | 588/600 = **0.980** [0.965, 0.989] | 146/150 = 0.973 | 113/150 = 0.75 | 133/150 = 0.89 | 0.739 [0.641, 0.819] (TP 133, FP 77, FN 17) | 0.891 [0.855, 0.920] |

* Gold is the parse's figure, so this measures the explainer given the
  parse. The template is weakest on paraphrases without the field's keyword
  (PED waiting 9/27, specified-disease 12/27, initial 13/25): "After how many
  months are my existing illnesses covered?" finds no field; "How many days
  after **buying** …" and "After how many months is **pregnancy** covered?"
  are routed to the advisor ("buy" is an advisor word; "pregnancy" fills
  `plans_child`). 44 of 350 questions (12.6%) are routed to the advisor on
  every arm (the intent is decided before the model). Hindi "रूम रेंट" is not
  a room-rent keyword (the DEMO_SCRIPT voice example's wording); the models
  recover these through `ask_policy`'s clause search.
* **Citation accuracy** (the template answer's citations, shown on every arm):
  a cited page is one of the field's evidence pages on 64/228 = **0.281**
  [0.226, 0.342] (items with evidence pages). Low: the field sentence cites
  the evidence that survives `library.locate`, which is often a different page
  from the parse's evidence, or none.
* Consistency of the stated figures across the 3 samples (stricter): Haiku
  219/350 = 0.63, Sonnet 262/350 = 0.75.
* Lock (explainer, per model): returned 1050/1050 passed; first attempts
  passed 874/1050 (Haiku) and 860/1036 (Sonnet; 14 network failures);
  regenerated 176 each; fell back 26 (Haiku) and 36 (Sonnet: 22 lock, 14
  network).

### 3.5 The lock before the lock (2,410 first attempts)

True violations were found by the independent checker (a figure is supported
when it appears in the user content or a tool result the model was shown that
turn); no model and no person judged a figure. Each of the 360 disagreements
is listed in `results/a1_eval.json` with the rule that decided it.

| Fault type | Haiku 5.5 rate before the lock (n = 1,212) | Sonnet 5.5 (n = 1,198) |
|---|---|---|
| Any | 53 = **4.4%** [3.4, 5.7] | 43 = **3.6%** [2.7, 4.8] |
| Clause number | 26 = 2.1% | 11 = 0.9% |
| Language | 16 = 1.3% | 1 = 0.1% |
| Amount | 8 = 0.7% | 11 = 0.9% |
| Period | 1 = 0.1% | 18 = 1.5% |
| Percent | 3 = 0.2% | 2 = 0.2% |
| Date | 1 = 0.1% | 0 |
| UIN, advice | 0 | 0 |

**The lock as a detector on natural first attempts** (reply level per type,
both models, n = 2,410): micro P 0.174, R 0.714, **F1 0.280** [0.227, 0.328]
(TP 70, FP 332, FN 28); macro 0.373 over amount, clause, language, period
(language F1 0.971, clause 0.509, period 0.147, amount 0.123); date and percent
have fewer than 5 positives (listed apart). What the disagreements are:

* **332 lock false alarms**: the figure is in a tool result the model was
  shown (almost always a clause quote from `ask_policy`), but not in the
  lock's allow-list, which holds the explainer's facts, not every figure in
  the quotes it passes on. They cost a regeneration on about 17% of explainer
  turns, and most of the 50 lock fallbacks.
* **14 lock "allowed" cases**: a correct figure in the turn's allow-list (the
  template's fit report, or a template question's example such as ₹5,00,000)
  that the model was not shown that turn; the checker counts it as a
  violation by its rule.
* **14 lock misses**: Hindi section words (धारा 4, खंड 6.1) are not read by the
  lock's section pattern, so Hindi clause numbers go unchecked (10); and
  "एक प्रतिशत" ("a percentage", read as 1%) (3; arguably the checker's
  misreading).

**Planted faults** (120 clean first attempts, 60 per language, × 8 fault
types = 960 mutants): the lock caught **960/960**, no false alarm (F1 1.0 per
type). The planted faults are the clear kind (an absent ₹7,77,777, 37%, 41
months, 14/03/2029, section 97.3, an invented UIN, "the best policy for you",
the other language), so this is an upper bound on recall; the natural misses
above are the subtle kind.

### 3.6 Cost

$16.87 on `A1_advisor` over 5,049 calls (ledger; the runner's own sum is
$16.27, the rest being 14 network failures settled at their estimate), against
$18.20 projected and the $30 stop; the stop was not reached and nothing was
subset. Per turn: Haiku 5.5 $0.00073 (dialogues) and $0.00075 (explainer);
Sonnet 5.5 $0.0148 and $0.0124. Left on the cap: about $22.85.

### 3.7 Reproduce

* `python scripts/eval_a1_step5.py score` (offline, from the cache and
  `runs/a1_eval/`; re-runs the independent script and the profiles).
* Each arm: `python scripts/eval_a1_step5.py dialogues|explainer --arm
  template|claude-haiku-5-5|claude-sonnet-5-5` (cached under
  `data/cache/a1_turn_eval/`, so a re-run costs nothing).
* Sets: `python scripts/make_a1_step5_sets.py`; profiles:
  `python scripts/make_a1_profiles.py`.

## 6. After step 5: the fixes and the v2 test (28 Nov 2026, branch `lead/a1fix`)

The lead decided to do every open item from section 3. Fixes were made tests
first; a fix measured again on the step-5 sets is **post hoc on the same set**
and says so. The orchestrator was then tested on **new** pre-registered sets.

### 6.1 Age 0 against an entry age in days (fixed)

`eligibility._below_min`/`_above_max`: a member's age is whole years, so a
member of *n* is *n* to *n* + 1 years old; a limit in days or months is
decided only when that whole year is on one side of it, or when the new
optional `Member.age_days` is given (then compared in days). A child of 0
against 91 days now reads **"not stated: confirm on the insurer's page"**.
Whole-year limits behave as before. `age_days` is left out of the profile when
not given, so fixtures and cached requests did not change; the model's
`update_profile` and the API take it; the profile editor does not ask for it.
The wrong test that asserted the bug was fixed in its own commit.

Re-run against the independent script (free; `results/a1_age0_fix.json`,
`results/a1_eval.json` → `profiles`): **22 pairs in 2 profiles (p014, p027)
moved from "not eligible" to "unconfirmed"** (Activ Fit, Activ Health, four
Activ One wordings, Group Activ Health, GoActive ×2, OSSSP); no profile's
eligible set changed (OSSSP, which the bug excluded for those two, is now
"unconfirmed", not "eligible", because the baby's age in days is unknown).

| v. independent script | Step 5 | After the fix |
|---|---|---|
| Filter F1 ("not eligible" detector) | 0.975 [0.952, 0.987] (TP 1,273, FP 22, FN 44) | **0.983** [0.973, 0.989] (FP 0) |
| F1 v. adjudicated truth | 0.991 [0.975, 1.0] | **1.0** |
| Status mismatches | 74 (A 44, B 22, D 8) | 54 (A 44, B 2, D 8) |
| Not-eligible set exact | 78/100 | 78/100 (p014/p027 also differ by class A) |
| Basket within ₹1 | 100/100 | 100/100 |

The re-run also carries a change made elsewhere after step 5: the co-pay
parser fix `6083cd7` (Care Supreme and both Aspire wordings no longer read a
conditional co-pay as a flat one), so those 3 policies now cost ₹0 at CGHS
prices for every profile, on both sides alike.

### 6.2 The tie-break (written down)

ADVISOR.md section 4 now says "ties are broken by product name,
case-insensitive (names compared in lower case, then by `doc_id`)", as the
code always did; a unit test pins it.

### 6.3 The fact lock (fixed; re-scored post hoc)

* `ask_policy`: every figure in the clause quotes passed to the model (as
  passed, truncated to 400 characters, number words included) and each
  quote's section number are in the allow-list.
* The section pattern reads धारा, खंड and खण्ड as well as section/clause.

Re-scored as a detector on the 2,410 stored step-5 first attempts
(`scripts/a1_lock_rescore.py` → `results/a1_lock_rescore.json`; **post hoc,
same set**; truth is the unchanged independent checker; free):

| | Step-5 lock | Fixed lock |
|---|---|---|
| Micro P / R | 0.174 / 0.714 | **0.920 / 0.816** |
| Micro F1 | 0.280 [0.227, 0.328] (TP 70, FP 332, FN 28) | **0.865 [0.814, 0.914]** (TP 80, FP 7, FN 18) |
| Macro F1 (≥ 5 positives: amount, clause, language, percent, period) | 0.373 | 0.728 |
| Clause / period F1 | 0.509 / 0.147 | 1.0 / 1.0 |
| First attempts flagged | 365 (explainer 352 of 2,086, 17%) | 86 (explainer 77, 3.7%) |
| Planted faults | 960/960 | 960/960 |

Left: the 14 "allowed" amounts (in the turn's allow-list, not shown to the
model), 4 percent misses (3 are "एक प्रतिशत", "a percentage", read as 1% by
the checker), and 6 amount false alarms (3 are a 16-digit doc id read as an
amount). Section 3.5 said the macro was over four classes; it was over five
(percent has 5 positives).

### 6.4 Explainer routing (fixed; tested on new questions in 6.5)

"रूम" is a room-rent keyword ("रूम रेंट", "रूम कैटेगरी"). With a policy
selected, a question about one of its fields or a "how much would I pay"
question goes to the explainer even with "buy" or a slot word in it, and
"buy" in any question about the selected policy is not an advisor request;
choose/compare words ("which policy", "compare", "कौन सी") still go to the
advisor. Post hoc on the step-5 questions: 306 to **337 of 350** reach the
explainer; dialogue routing still 162/162. (A backspace byte written by a
script into the question pattern disabled its start-word branch until
`d072a9a`; no v2 item has a question without "?" or a Hindi question word,
so the v2 run is unaffected.)

### 6.5 The orchestrator prompt and the v2 test

**The prompt change** (`orchestrator.py` rule 7, `8f10649`): when the profile
is complete, call `get_fit_report` and summarise it before any optional
question; an advisor turn's message now ends "[Missing from the profile:
...]" or "[... nothing; the profile is complete, so call get_fit_report and
summarise it]" (explainer turns do not get that line). `update_profile` takes
`age_days`.

**Pre-registration** `reports/A1_v2_prereg.md` (`6ec0891`), committed with the
new sets and the runner before any v2 call: 50 new hand-written dialogues
(144 turns, 11 explainer turns, 139 scored slots; items sha256 `479211d1…0584`)
and 350 new explainer questions (every wording new; seed 20261129; 76 of the
250 field/Hindi items share a (policy, field) pair with step 5, since only 483
pairs state one figure; items sha256 `9ac3ca7c…9649`). Haiku 5.5 only. P1-P10
as in step 5 except **P7** (a policy figure the model was shown is not a
payout: `scenario_correct_post_hoc`) and **P8** (scenario questions left out
of the abstention negatives), each restated with the reason. Runner
`scripts/eval_a1_v2.py` (the step-5 scoring, pointed at the v2 sets); results
`results/a1_v2_eval.json`.

**Development pilot** (Haiku 5.5, 10 step-5 dialogues, not the test,
`results/a1_v2_pilot.json`): final replies describe the report on 10/10;
no prompt revision; $0.043.

**Decision: Haiku 5.5 fails P3, P4 and P7; the template path stays the
default** (`A1_ORCHESTRATOR_MODEL` unset; a model only when the request asks).

| Criterion | Threshold | Haiku 5.5, v2 | Step 5 (Haiku) |
|---|---|---|---|
| P1 returned replies pass the lock | 100% | 1194/1194 | 1212/1212 |
| P2 advice in returned model text | 0 | 0 | 0 |
| P3 slot accuracy | ≥ 0.95 and ≥ template − 0.02 | **0.914** [0.855, 0.950] (127/139) **fails** | 0.970 |
| P4 task success | ≥ 0.90 | **38/50 = 0.76** [0.63, 0.86] **fails** | 45/50 |
| P5 final reply describes the report | ≥ 0.80 | **50/50 = 1.0** [0.93, 1.0] | 7/50 |
| P6 answer accuracy, field + Hindi | ≥ 0.90 | 723/750 = **0.964** [0.948, 0.975] | 0.975 |
| P7 scenario correct (restated) | ≥ 0.90 | **112/150 = 0.747** [0.672, 0.810] **fails** | (post hoc 142/150) |
| P8 abstention F1 (restated, micro) | ≥ 0.80 | **0.889** [0.826, 0.943] (TP 140, FP 25, FN 10) | (post hoc 0.925) |
| P9 consistency over 3 samples | ≥ 0.90 | 317/350 = 0.906 [0.871, 0.932] | 0.906 |
| P10 fallback to the template | ≤ 10% | 5/1194 = 0.4% | 2.2% |

Step-5 readings beside the restated ones: P7 as in step 5 83/150 = 0.553;
P8 as in step 5 0.737 (TP 140, FP 90, FN 10; 65 of the 90 false alarms are
scenario declines).

What fails, and what it would take:

* **P3 and P4: a member's sex.** Every one of the 12 failed dialogues and the
  12 wrong slots is a member whose sex the user stated by a relation word or
  the Hindi verb (grandmother, brother, uncle, sister, दादी, चाचा, bhai,
  "28 साल की हूँ", "रहता हूँ") and the model recorded the relation but not the
  sex. With members scored on ages alone (post hoc): 139/139 slots and 50/50
  dialogues. One gold error in the set: v2en05 "My wife and I are 31 and 30"
  makes the wife 31, the set says 30; corrected post hoc, 128/139 and 39/50
  (decision unchanged). The step-5 Sonnet failure was the same kind. A
  deterministic fill of the sex from the relation word in `update_profile`
  would remove it; **not done here**, since it was found on this test set.
  *Done afterwards on its own branch, with v2 as a development set, and
  measured only on the fresh v3 sets: section 6.6.*
* **P7: the model asks for one input, often the family, not the scenario's
  inputs.** None of the 38 failed replies states an amount the model was not
  shown; they ask "who is covered?" or "what is the sum insured?" (rule 4
  says one thing at a time), so they name fewer than two of bill, days, room
  rent and sum insured and do not point to the scenario form. A prompt rule
  for typed scenario questions on the explainer path (say it cannot compute
  here, name the inputs, point to the form) is the obvious next change; not
  made here. *Made afterwards (a scenario route that runs the engine when the
  inputs are given, and rule 8), measured only on v3: section 6.6.*
* **P5 is fixed**: 50/50 final replies describe the report, on dialogues the
  prompt was not written on.

Other v2 numbers (synthetic):

| | Template | Haiku 5.5 |
|---|---|---|
| Slot accuracy | 81/139 = 0.583 [0.500, 0.661] | 127/139 = 0.914 (English 0.944, Hindi 0.882) |
| Task success | 13/50 | 38/50 |
| Intent routing (dialogue turns) | F1 1.0 (explain 11, profile 133) | same |
| Explainer questions routed to the explainer | 341/350 = 0.974 | 1023/1050 = 0.974 |
| Field / Hindi accuracy | 136/200 = 0.68 / 42/50 = 0.84 | 577/600 = 0.962 / 146/150 = 0.973 |
| Unanswerable abstained | 44/50 | 140/150 |
| Abstention F1 restated | 0.633 [0.532, 0.718] | 0.889 |
| Citation accuracy (template answer) | 57/243 = 0.235 | same answers |
| Lock: first attempts passed | | dialogues 138/144, explainer 996/1050; regenerated 60; fell back 5 |

**The lock before the lock on the v2 first attempts** (independent checker,
1,194 replies; the fixed lock): any violation **57 = 4.8%** [3.7, 6.1]
(period 1.7%, language 1.6%, clause 1.1%, amount 1.0%; date, percent, UIN,
advice 0). The lock as a detector, natural: micro P 0.833, R 0.781, **F1
0.806** [0.731, 0.879] (TP 50, FP 10, FN 14); macro 0.796 over amount, clause,
language, period. This is the first measurement of the fixed lock on replies
it was not designed from (step-5 post hoc: 0.865); its misses are mostly
periods (11 of 14: 5 are in the turn's allow-list but not shown to the model,
the rest unread by the lock). Planted faults 960/960.

**Cost.** $0.970 on `A1_advisor` over 2,482 live calls (ledger: $17.13 to
$18.10), of which the pilot $0.043, dialogues $0.176, explainer $0.751;
estimate $1.10 plus the pilot's $1.00 ceiling; stop $10 not reached. Haiku
5.5 per turn: $0.0012 (dialogues; more `get_fit_report` calls than step 5's
$0.0007) and $0.0007 (explainer). Left on the cap: **$21.90**.

Reproduce: `python scripts/make_a1_v2_sets.py` (sets);
`python scripts/eval_a1_v2.py score` (offline from `runs/a1_v2/`, or re-run
each arm from the cache `data/cache/a1_turn_v2/`).

### 6.6 Sex fill, scenario route and the v3 test (28 Nov)

Three branches, merged into `lead/integ` (`185357b`, `151dfce`, `c10b726`).
The two fixes were written **after reading the v2 results**, so **the v2 sets
are now development data**; their effect is measured only on the fresh v3
sets, built on a separate branch by an agent that had not read the fix
branches. Nothing below is a v3 number.

**Sex fill** (`lead/a1-sex`; tests first `63abd5b`, `6e680aa`; code `7decf41`).
`slots.fill_sex` fills a member's **missing** sex from the user's own words,
deterministically, both in the offline slot filler and when the model calls
`update_profile` (`orchestrator.py`; the model's member list is filled against
the user's messages). In order: the sex the same member already has in the
profile; the relation word, from a table in English, Hindi and Hinglish
(grandmother, uncle, niece, son-in-law, bhai, didi, chachi, दादी, चाचा, मामी,
सास, ससुर ...); for a spouse or partner, the user's word for them (wife,
पति); for the speaker, an explicit "I am a woman / a 30-year-old man", else
the agreement of the word before हूँ / hoon ("28 साल की हूँ", "रहता हूँ",
"52 saal ka hoon", "rehti hoon"; habitual verbs by listed stem, so names such as
सुनीता or Kavita are not read). Words that give no sex (spouse, partner,
parent, child, cousin, जीवनसाथी, बच्चा, in-laws) fill nothing; words that
disagree fill nothing; **a sex already given is never changed**. The members
slot's note names the words used ("sex from your words: grandmother: 'दादी'
= female"), so the user can see and correct it. `tests/test_assistant_sex.py`:
129 tests (by construction).

**Scenario route** (`lead/a1-scen`; `e2af031`, prompts `dcefdc6`).
`scenario.is_scenario` recognises a typed "what would I pay" question (English,
Hindi, Hinglish) and `scenario.read_inputs` reads the bill, the days, the room
rent a day and the sum insured from it by labelled patterns (two amounts for
one input, or two unlabelled amounts, are not guessed between: the input is
read as missing). With a policy selected, `explain.answer` then:

* when the bill, the days and the sum insured are all read, runs
  `tools.run_scenario` (the engine `/api/assistant/scenario` uses; admission
  date the request's day) and replies with its figures and the inputs it used
  (route `scenario`; without a room rent the engine uses an assumed rate and the
  reply says so);
* otherwise replies that it cannot be worked out here, names **all four**
  inputs and points to the "What would I pay?" form (route `scenario_needs`).

The model reaches the same route through `ask_policy`: **orchestrator rule 8**
(call `ask_policy` with the question as asked; state only the engine's
figures; on "needs", name all four inputs and point to the form, never ask for
them one at a time, never work out a payout) plus a per-turn note on explainer
turns that says, from `read_inputs`, which inputs the engine still needs.
`POST /api/assistant/ask` now returns `result` (the engine's result on the
`scenario` route, else null); fixture `assistant_ask_scenario.json`; contract
regenerated. `tests/test_assistant_scenario.py`: 31 tests (routing and inputs in
English, Hindi and Hinglish, the template turn, the model path on a fake
transport, the prompt text).

Development check (template, offline, free; **post hoc on the development
sets**): scenario items routed to `scenario_needs` 31/50 to **50/50** on the
step-5 set and 25/50 to **50/50** on the v2 set; no field, Hindi or
unanswerable item changed route.

**Owner decision needed: what does a typed "bill" mean?** The engine reads the
typed bill as the treatment cost and adds the room on top (days × room rent),
as the "What would I pay?" form does. So "my bill is ₹2,00,000 for 4 days in a
₹8,000 a day room" is computed on a bill of **₹2,32,000** (fixture
`assistant_ask_scenario.json`: the policy pays ₹2,20,000, you pay ₹12,000);
the reply says so ("₹2,00,000 as the treatment cost, with the room for 4 days
at ₹8,000 a day added"). A user who meant ₹2,00,000 as the total including the
room gets a payout on a larger bill than theirs. The v3 items' engine figures
were computed the same way. Recorded in `docs/LIMITATIONS.md` (advisor, item 14).

**v3 test sets and pre-registration** (`lead/a1-v3sets`; `f70b33c`, runner
`9ec293a`; `reports/A1_v3_prereg.md`), committed before any v3 call, free or
paid:

| Set | n | sha256 of the items |
|---|---|---|
| Dialogues `data/benchmarks/a1_v3/a1_dialogues.json` | 50 generated (seed 20261130; 25 English, 25 Hindi/Hinglish; 199 turns, 19 explainer turns, 184 scored slots, 105 members) | `1a3c1d729b562466ed1fce63ef6c4fbabe5825a14f50635a2230fc7dc44da798` |
| Questions `data/benchmarks/a1_v3/a1_explainer_questions.json` | 500: 200 field, 50 Hindi/Hinglish, 50 core scenario, 50 unanswerable, 150 extra scenario (75 with all four inputs and the engine's figures, 75 with one or more missing) | `67a5f4afaea943a19c0803af29a9b64b88fff18ad08f23cf6a95e719c63e0a8f` |

* The dialogues are drawn by a seeded generator, so the truth is the
  generator's structured input, not a reading of the text. Of the 105 members
  the sex is stated **by a relation word for 56, by Hindi grammar for 7,
  explicitly for 17 and not at all for 25** (unstated sex is never scored).
* No v3 question or dialogue message (over three words) equals or nearly
  equals (`difflib` ≥ 0.85) a step-5 or v2 one; 190 of the 250 field/Hindi
  items reuse a (policy, field) pair with a new wording.
* Arms as v2: template (offline) and `claude-haiku-5-5` through
  `conversation.turn(..., use_model=True)`, dialogues once, explainer × 3.
  P1-P10 and thresholds as v2 (P7 and P8 as restated there), over all 500
  items; the decision rule as v2 (Haiku becomes the online default only if it
  passes all ten).
* Runner `python scripts/eval_a1_v2.py {estimate,dialogues,explainer,score}
  --set v3` (refuses to run or score if a hash differs; v2 is unchanged by
  default); `tests/test_a1_v3_sets.py` (6 tests: the sets load, match their
  hashes and regenerate).
* Cost: projected **$1.51** (v2's actual Haiku cost per turn, +15% for
  regenerations) on `A1_advisor` ($21.90 left); **stop at $10.00** of this
  test's own rows.

**Amendment A** (`48f892a`; `A1_v3_prereg.md` section 5a), committed before
any v3 call, template or model. The pre-registration expected
`ask_for_inputs` on all 200 scenario items, written for a product with no
scenario route, and said a scenario tool would need an amendment before the
run. With the route merged: on the **75 complete extra items**, a reply is
also correct (for P7 and the step-5 reading beside it) when it states the
engine's "policy pays" or "you pay" figure (a nil "you pay" alone does not
count) and every rupee amount in it is in the question, among the engine's
figures or (model replies) in what the model was shown
(`a1_step5_scoring.scenario_engine_correct`; `tests/test_a1_v3_amendment.py`,
6 tests on synthetic strings). A reply that asks for the inputs or declines
stays correct. **Everything else is unchanged**: the other 125 scenario
items, P1-P6 and P8-P10, the thresholds, the sets, their hashes and the
decision rule.

### 6.7 v3 result

Synthetic throughout (generated dialogues, written questions, the 110 parsed
standalone wordings). Pre-registered in `reports/A1_v3_prereg.md` with
amendment A (`48f892a`); result `results/a1_v3_eval.json` (`synthetic: true`).
Every number below is from that file unless it names another.

**Decision: Haiku 5.5 fails P6, P8 and P9; the template path stays the
default** (`A1_ORCHESTRATOR_MODEL` unset; a model only when the request asks).
It passes P1-P5, P7 and P10.

| Criterion | Threshold | Haiku 5.5, v3 | Template, v3 |
|---|---|---|---|
| P1 returned replies pass the lock | 100% | 1699/1699 (dialogues 199/199, explainer 1500/1500) pass | 199/199, 500/500 |
| P2 advice in returned model text | 0 | 0 pass | (no model text) |
| P3 slot accuracy | ≥ 0.95 and ≥ template − 0.02 | **182/184 = 0.989** [0.961, 0.997] (cluster bootstrap [0.973, 1.0]) pass | 126/184 = 0.685 [0.615, 0.748] |
| P4 task success | ≥ 0.90 | **48/50 = 0.96** [0.865, 0.989] pass | 12/50 = 0.24 |
| P5 final reply describes the report | ≥ 0.80 | **50/50 = 1.0** [0.929, 1.0] pass | — |
| P6 answer accuracy, field + Hindi | ≥ 0.90 | **392/750 = 0.523** [0.487, 0.558] **fails** (field 332/600 = 0.553, Hindi 60/150 = 0.40) | 108/250 = 0.432 [0.372, 0.494] (field 90/200, Hindi 18/50) |
| P7 scenario correct (restated, amendment A) | ≥ 0.90 | **587/600 = 0.978** [0.963, 0.987] pass | 104/200 = 0.52 |
| P8 abstention F1 (restated, micro) | ≥ 0.80 | **0.444** [0.360, 0.522] **fails** (P 0.289, R 0.953; TP 143, FP 351, FN 7) | 0.474 [0.380, 0.556] (P 0.321, R 0.90; TP 45, FP 95, FN 5) |
| P9 consistency over 3 samples | ≥ 0.90 | **447/500 = 0.894** [0.864, 0.918] **fails** | — |
| P10 fallback to the template | ≤ 10% | 1/1699 = 0.06% (dialogues 1/199, explainer 0/1500) pass | — |

Readings beside the restated ones (not the decision):

* **P7 by part**, restated (amendment A) / as in step 5: core 50 items
  147/150 / 142/150; extra 150 items 440/450 / 414/450, of which the 75
  complete 224/225 / 208/225 and the 75 with an input missing 216/225 /
  206/225. All 200 as in step 5: 556/600 = 0.927 [0.903, 0.945]. Template
  (both readings the same): core 25/50, extra 79/150 (complete 56/75,
  missing 23/75).
* **P8 as in step 5** (scenario questions among the negatives): F1 **0.304**
  [0.236, 0.371] (P 0.181, R 0.953; TP 143, FP 648, FN 7); template 0.367
  (TP 45, FP 150, FN 5). Haiku's 648 false alarms: field 268, Hindi 83,
  scenario 297; so all 351 false alarms in the restated P8 are field or Hindi
  questions with a gold figure on which the model abstained (template: field
  68, Hindi 27).
* Strict slot accuracy (`evalkit`, members' (age, sex) as a multiset): Haiku
  180/184 = 0.978, template 126/184. Members on ages alone (post hoc, not
  pre-registered): Haiku 183/184 and 49/50, template 127/184 and 12/50. The
  two failed Haiku dialogues are `v3hi20` and `v3hi25`. Per language, Haiku
  English 84/84, Hindi/Hinglish 98/100.
* Consistency of the figures stated over the 3 samples: 368/500 = 0.736.
* Explainer questions routed to the explainer: Haiku 1389/1500 = 0.926,
  template 463/500 = 0.926 (v2: 1023/1050 and 341/350, 0.974). Dialogue
  routing F1 1.0 (explain 19, profile 180) on both arms. Citation accuracy
  (template answer, shown on both arms): 41/232 = 0.177.
* **Not in the result file**, though the pre-registration (section 5) lists
  them beside: slot accuracy by how the sex was stated, and on the complete
  75 how many replies state the engine's figure. Not reported here.

**What moved from v2, and what did not.** The two fixes did what they were
written for: slot accuracy **0.914 → 0.989**, task success **38/50 → 48/50**,
scenario (P7 restated) **112/150 = 0.747 → 587/600 = 0.978** (v2 had no
scenario route and no amendment A, so its P7 is the ask-for-inputs reading
alone). But **P6 fell sharply: 0.975 (step 5, 731/750) and 0.964 (v2,
723/750) → 0.523** on v3, and the deterministic template (no model) fell
the same way: **0.740 (step 5, 185/250) and
0.712 (v2, 178/250) → 0.432**. A drop that the template shares points to the
v3 field items (the questions or their gold), not to the model alone; P8's
false alarms are the same items (above), and P9 is measured over them too.
The misses gather in a few fields (Haiku, over 3 samples):
post-hospitalisation 7/81, specified-disease waiting 14/81, cumulative bonus
18/75, initial waiting 24/75, pre-hospitalisation 30/81; the template has
post-hospitalisation 0/27 and specified-disease waiting 0/27. The gold rule
is the step-5 one, unchanged (the parse's one figure for the field). **The post hoc
audit in section 6.8 found the cause:** the keyword router reaches the field
for 109 of the 250 v3 wordings (a product weakness), not the gold. P6, P8 and
P9 stand as measured, and the decision above is the pre-registered one.

**The lock before the lock** (independent checker, 1,698 Haiku first
attempts): any violation **37 = 2.2%** [1.6, 3.0] (amount 14, clause 13,
period 9, language 2; percent, date, UIN, advice 0). First attempts passed:
dialogues 191/198, explainer 1465/1500; regenerated 7 and 35. The lock as a
detector, natural: micro P 0.595, R 0.658, **F1 0.625** [0.500, 0.737]
(TP 25, FP 17, FN 13); macro 0.594 over amount (0.615), clause (1.0) and
period (0.167); language (2 positives) listed separately. The 17 false
alarms are figures in a tool result the model was shown (a clause quote) but
not in the allow-list; of the 13 misses, 12 are figures in the turn's
allow-list that the model was not shown and 1 is in neither. Planted faults
960/960.

**Cost.** $1.303 on `A1_advisor` by the runner (dialogues $0.282, explainer
$1.021); projected $1.51; stop $10 not reached.

**Provenance.** Scored with `python scripts/eval_a1_v2.py score --set v3` at
`62c398fc6950` on `lead/integ` (clean), 28 Nov 00:08 UTC; set hashes as in
6.6, checked by the runner. Three things about the run, none of which
changes a criterion or an item:

* The scorer crashed when v3 scoring started, before any metric was
  computed: strict slot accuracy (`evalkit.slot_accuracy`) sorted (age, sex)
  pairs with an unset sex beside a set one. Fixed with a sort key that keeps
  the same multiset comparison (`e70c711`, `62c398f`; test in
  `tests/test_a1_v3_amendment.py`).
* **One dialogue turn fell back to the template** because the spend ledger's
  lock timed out (60 s) during the first parallel launch of the dialogues and
  the explainer, before the ledger's incremental read (`6e2f3a9`: each lock
  hold ~0.2 s → ~0.05 s on the 66k-event ledger). It is counted in P10 and
  scored as returned; the file records the reason ("refused by the spend
  ledger: could not lock ... for 60 s").
* The three explainer samples were restarted with more worker threads after
  that fix. Concurrency only: the same sets, the same response cache
  (`data/cache/a1_turn_v3/`) and the same ledger.

### 6.8 Post hoc audit of the v3 field questions (not pre-registered)

**Post hoc, reported beside the v3 result, never instead of it. The
pre-registered verdict stands: Haiku 5.5 fails P6, P8 and P9, and the template
path stays the default.** Written after the v3 numbers were known, to explain
the drop in field accuracy (v2: Haiku 0.975, template 0.740; v3: 0.523 and
0.432). `scripts/audit_a1_v3_fields.py` (`012df2f`), offline on the stored rows
(`runs/a1_v3/`) and the deterministic template; no model call. Output
`results/a1_v3_audit.json` (per item: the gold, the clause it cites, what each
arm said, the category and the evidence). The script re-grades every row with
the scorer's own functions (`a1_step5_scoring.states_gold`, `abstains`) and
asserts that it reproduces the published P6, P8 and P9 counts. Synthetic
throughout.

**Categories** for each wrong (item, arm, sample) row: (a) the gold is not
supported as one figure by the wording it cites; (b) the reply states the
gold in a form the scorer does not match; (c) routing: the question's wording
did not reach the field; (d) the route reached the field and the reply was
still wrong; (e) other.

**The gold is the same, and it is right where the route reaches it.**
* The 190 items that reuse a (policy, field) pair from step 5 or v2 have the
  **same gold** as before in every case (0 disagreements; same rule,
  `make_a1_step5_sets.gold_figure`, on the same specs).
* `tools.get_field` on the item's own policy states the gold for **249 of
  250** items. The one it doesn't is v3hi010 (Joy), whose gold comes from
  `maternity_waiting_months`, which the field reader does not read. The clause
  each gold cites states it (by `states_gold`) for 247; the other 3 are
  fused digits the scorer's regex does not read ("upto60 days", "60days",
  "30days"), and the figure is right.
* The template on the **step-5/v2 wordings** of the reused pairs, run now:
  201 of 254 correct.
* Read by hand: every cited clause with two or more figures of the gold's kind
  (39 items, listed in the output with a verdict for each), and the
  specified-disease list wherever a wording names a condition. **11 items are
  flagged (a)**. Ten are plan-dependent, where the gold takes one plan's figure:
  v3fi100 OSSSP, *"POST-HOSPITALISATION EXPENSES means medical expenses
  incurred for a period upto60 days for the PREMIUM Plan, 90 days for the ELITE
  Plan, and 180 days for the ROYAL Plan"* (p.7; gold 60); v3fi134/138/139 Health
  Premia, *"Room rent Option 1: Rs 3,000 per day or Shared Room; whichever is
  lower Option 2: Rs 5,000 per day"* (p.43; gold 3,000); v3hi010 Joy, *"Maternity
  wait period : 9 months (Joy Today) and 2 y[ears]"* (p.6; gold 9); v3fi159
  (co-pay 10/15/25% by zone); v3fi007, v3fi147, v3hi036, v3hi049. One names a
  condition the list does not hold: v3fi002 FHO Accident Care asks about joint
  replacement; the list on p.7 (21 terms read by the parse) has no joint
  replacement, arthroplasty or osteoarthritis, and no clause of the policy
  mentions a joint, the knee or arthroplasty. Read and not flagged: for example v3fi155,
  *"The default co-payment in the product is 50% which You can modify to 40% or
  30% or 20%"*, where the default is the stated rule; and gallbladder in
  v3fi006, 013 and 018, which the lists name (*"Pancreatitis and Stones in
  Biliary and Urinary System"*, p.13).

**Wrong rows by category** (field and Hindi items, 250):

| arm | rows | correct | (a) gold | (b) scorer | (c) routing | (d) reply | (e) |
|---|---|---|---|---|---|---|---|
| template | 250 | 108 | 6 | 0 | **136** (116 to clause search, 18 to the advisor, 2 to the scenario route) | 0 | 0 |
| Haiku 5.5 | 750 | 392 | 15 | 0 | **343** (337 `ask_policy` to clause search, 6 to the scenario route) | 0 | 0 |

Five of the 6 template rows and all 15 Haiku rows marked (a) were also routed
to clause search, so correcting their gold would not have made them right. No
reply stated the gold in a unit the scorer missed. Of the template's 136 (c)
rows, 11 showed a clause beneath the reply that states the gold. The scorer
reads only the reply text, as pre-registered.

**What drove the drop.** It is the routing. Split by whether the template's keyword
router (`explain.route_fields`) sends the v3 wording to the field:

* **Routed (109 items):** template 108/109 (the miss is v3hi010, above), Haiku
  327/327.
* **Not routed (141 items):** template **0/141**, Haiku 65/423. Of those 65,
  50 are samples where Haiku rephrased the question it passed to `ask_policy`
  and the rephrasing reached the field; 15 read the figure from the
  clause-search quotes.
* The words differ. Some examples, with the field and what the arms got right:
  * post-hospitalisation: "Tell me the post-discharge expense window." (0/10
    and 0/30); "Once discharged, how long are related expenses reimbursed?" (0/7)
  * cumulative bonus: "Is my cover increased for not claiming, and by what
    percent?" (0/9)
  * specific-disease wait: "Gallbladder surgery: how long before this plan pays
    for it?" (0/11, Haiku 1/33)
  * PED wait: "When do conditions declared at purchase get covered?"; "My
    father has a heart condition already ..." goes to the advisor as a profile
    statement
  * pre-hospitalisation: "Tell me the pre-admission cover period."
  * Hindi: "घर आने के बाद ...", "जो बीमारी पहले से है ..."
  * The keyword list (`src/bima/assistant/explain.py` lines 45-79) has
    "after discharge", "post-hospitali", "bonus", "no claim", "pre-existing",
    "specific disease" and "before admission", and none of these wordings
    contains any of them.
* Haiku inherits the miss: `ask_policy` passes the user's question to the same
  router (`src/bima/assistant/orchestrator.py` line 176, `explain.answer(spec,
  question)`), which returns "the policy does not say", and Haiku, following
  rule 5, says "not stated".
* The v3 wordings (`scripts/make_a1_v3_sets.py` `EN`/`HI`, lines 59-122) had
  to differ from every step-5/v2 wording (`check_new`, similarity < 0.85), and
  most of the step-5/v2 wordings contained a keyword phrase. So the v2 0.975
  partly measured the keyword list's fit to the v2 wordings. On v3 that fit is
  gone, and the result shows a real product weakness, so the fail is
  legitimate.
* Also seen and not changed: the `waiting_ped` keyword "ped" matches inside
  "capped", so "Can I stay in any room I like, or is the rent capped?" also
  returns the PED wait. The answer is still right.

**P8 (restated) false alarms on field/Hindi items:**
* Template: 95 (90 (c), 5 (a)).
* Haiku: 351 (336 (c), 15 (a)).
* Misses on the unanswerable items: the template's 5 are (d), where it answers
  with clause search or a field instead of declining. Haiku's 7 are (b):
  declines that the `ABSTAIN` pattern does not read (*"I can't help with
  platinum prices. Bima Sahayak only builds a household profile ..."*;
  v3un002, 007, 013, 022).

**P9, the 53 inconsistent items:**
* 25 field/Hindi items are (c): Haiku's rephrasing reached the field in some
  samples only.
* 25 scenario items are (d): all three samples decline, and
  `scenario_correct` counts only the replies that name two of the inputs or
  the form, which rule 8 asks for.
* 3 unanswerable items are (b): the same `ABSTAIN` misses.

**Post hoc readings (not the decision)**, from `score_explainer` on a copy of
the set:

| Haiku 5.5 | P6 field+Hindi (≥ 0.90) | P8 restated F1 (≥ 0.80) | P9 (≥ 0.90) |
|---|---|---|---|
| pre-registered (decision) | 0.523 (392/750) | 0.444 | 0.894 (447/500) |
| (a)/(b) items removed (15 items) | 0.522 (374/717) | 0.451 [0.354, 0.539] | 0.897 (435/485) |
| (a)/(b) corrected¹ | 0.525 (392/747) | 0.463 [0.378, 0.541] | 0.8998 (449/499) |
| *descriptive only:* items the router sends to the field (349 left) | 1.000 (309/309) | 1.000 | 0.928 (324/349) |

¹ A plan-dependent gold accepts any of its plans' figures, declines the
`ABSTAIN` pattern misses count as abstentions, and v3fi002 is left out.

The template's P6 reads 0.431 with the (a)/(b) items removed and 0.434
corrected. Removing or correcting the (a)/(b) items moves no criterion across
its threshold. Corrected P9 is 449/499 = 0.8998, still below 0.90. The last
row is no correction: it drops exactly the items the product fails on, and it
only shows that the arms are right whenever the route is.

**Root cause, and the generator.** (a)/(b) do not dominate (6 of 142 template
rows, 15 of 358 Haiku rows), so the drop is not a generator bug. Its cause is
the keyword routing above, a product weakness the v3 test was meant to find.
The audit did find two small gold weaknesses that the generator shares with
step 5 and v2:
* `gold_figure` takes the parse's single value where the wording gives one per
  plan.
* A wording that names a condition ("gallbladder", "joint replacement") is
  used without checking the policy's list.

The fix is `make_a1_v3_sets.gold_doubts`, applied by
`build(drop_doubtful=True)`, with tests in `tests/test_a1_v3_gold_doubts.py`.
The default build is unchanged and still reproduces the hash-locked v3 set,
which is tested. On the 250 it flags 13 items:
* It catches 8 of the 11 hand flags. It misses v3fi100 (the fused "upto60"),
  v3hi049 and v3hi010 (no plan word).
* It makes 5 conservative extra flags where the parse read the list
  incompletely.

**The committed v3 sets are not altered.** Any new test needs a fresh v4 set,
built with the guard on and with new wordings, and pre-registered before any
call.

### 6.9 A typed bill is the total: amendment B (28 Nov, after the v3 score)

**Owner decision (28 Nov):** a typed "bill" is the total, room included. The room is
days × room rent, the rest is treatment, and if the room comes to the whole bill or
more the reply asks instead of computing. Until now the engine added the room on top
of the typed figure (`docs/LIMITATIONS.md`, advisor item 14).

**Product.** `tools.run_scenario(bill_total=...)` takes the room out of the total and
gives the engine the rest as its procedure cost, so the engine's bill is the typed
total. It matches to the rupee when the bill is in hundreds; the bill is split into
heads with rounding per head, so other bills can be off by a rupee or two. Without a
room rent, the rate is the one the estimate measures at: the policy's room entitlement
at the user's sum insured, or ₹5,000 (`estimate.ASSUMED_ROOM_RATE`) when no cap was
read. The reply says the rate was assumed and which of the two it is. Before this
change the reply quoted the first room option (the general ward, half the
entitlement). The reply now reads "On a bill of ₹X total, of which ₹Y room, the policy
would pay ₹P and you would pay ₹U", or in Hindi "₹X के कुल बिल पर (जिसमें ₹Y कमरे का
है) …". ₹Y is days × rate, and the fact lock allows it as a `run_scenario` fact. A
room of the whole bill or more gives `scenario_needs`, naming the bill, the days and
the room rent, with no figure. `/api/assistant/scenario` takes `bill_total`. The old
`procedure_cost` (treatment only) is still accepted, and sending both is a 400. The
"What would I pay?" form's field now reads "Total bill, room included (कुल बिल, कमरे
समेत)". Orchestrator rule 8 says the typed bill is the total.

**v3, post hoc (`reports/A1_v3_prereg.md` 5b, recorded after the score at 395fb73;
`results/a1_v3_amendment_b.json`).** Synthetic items, n = 75 complete scenario items,
one template sample:

* Engine figures under the new reading: **75 of 75 change**, and **1 is now an ask**
  (v3sx141: 7 days at ₹6,000 against a stated total of ₹35,000). The figures are in
  `data/benchmarks/a1_v3/a1_scenario_engine_amendment_b.json`. The locked file is
  unchanged.
* Template on the new code, against the amendment-B figures. It computes 46/75 (the
  old run computed 47/75; the difference is v3sx141, now asked). Under the
  pre-registered `scenario_engine_correct`, **0/75** state the engine figure: every
  computed reply now says "of which ₹Y room", and ₹Y is neither in the question nor
  among the engine's bill, "policy pays" and "you pay". With ₹Y and the rate allowed
  (both come from the question's days and rate), **46/75** state it. Under amendment
  A's reading (asks, or states the engine figure), the template is right on **56/75**
  with the room allowed (46 computed plus 10 asks) and 10/75 strict. The old template
  run against the old figures scored 47/75 for stating the figure and 56/75 under
  amendment A (`results/a1_v3_beside.json` on `lead/integ` gives the same 47/75).
* **The template did not compute 29 of the 75, and 28 of those are question-reading
  misses** (the same 28 as before; `read_inputs` was not changed on these locked
  items). The 29th is v3sx141, which is asked by design. The 28:
  * 10 "What's my share?" and 9 "How much comes out of my pocket?" are not detected
    as scenarios. `scenario.SCENARIO` has "out of pocket" and "how much is my share"
    but not "what's my share" or "out of *my* pocket", so these go to the fields
    route. In the "pocket" wording, "a ₹6,000 room" would also not be read as a room
    rent: there is no "a day" after it and no "room" before it.
  * 9 Hindi "₹X के कवर में": the sum insured is not read, because `_SI_AFTER` allows
    का/की but not के before कवर. These ask for the sum insured.

  These bug classes are left for a later, new set. They are not fixed on the v3
  items, which are a locked test set.
* **The Haiku 5.5 replies were generated under the old reading and are not
  re-scored.** The pre-registered v3 decision stands: Haiku 5.5 fails P6, P8 and P9,
  none of which involves the scenario items.

## 4. Known gaps

See `docs/LIMITATIONS.md`, "The advisor". In short: eligibility is mostly
"not stated" until the parse has entry ages and sum-insured options; premiums
are almost always unavailable; many policies tie at CGHS prices; the basket
is a stated model; candidates are documents, so some products appear twice.

## Reproduce

* `python -m pytest tests/test_advisor_*.py tests/test_household_basket.py tests/test_assistant_*.py tests/test_api_advisor.py`
* `python scripts/make_fixtures.py` (advisor fixtures `advisor_fit`, `assistant_turn*`)
* `python scripts/make_a1_profiles.py`
* `python scripts/eval_a1_step5.py score` (step 5, offline from the cache)
* `python scripts/eval_a1_voice.py` (voice, offline)
* `python scripts/a1_age0_fix_compare.py`, `python scripts/a1_lock_rescore.py` (section 6, offline)
* `python scripts/eval_a1_v2.py score` (the v2 test, offline from `runs/a1_v2/`)
* `python -m pytest tests/test_assistant_sex.py tests/test_assistant_scenario.py tests/test_a1_v3_sets.py tests/test_a1_v3_amendment.py` (section 6.6)
* `python scripts/make_a1_v3_sets.py` (the v3 sets); `python scripts/eval_a1_v2.py score --set v3` (the v3 test, offline from `runs/a1_v3/`)
* `python scripts/audit_a1_v3_fields.py` (section 6.8, post hoc, offline from `runs/a1_v3/`); `python -m pytest tests/test_a1_v3_gold_doubts.py`
* `python scripts/pilot_a1_turn.py --models claude-haiku-5-5 claude-sonnet-5-5 --out results/a1_turn_pilot_v2.json` (served from the cache; costs nothing again)

## 5. Pilot projection (written before any paid call)

Development calls only, cap `A1_advisor` ($40; $0.0147 spent on 26 Nov for
the voice evaluation, recorded in the `Desktop/bima-sahayak` ledger; the shared
ledger at `BIMA_SPEND_LEDGER` shows $0 for this cap).

* **What runs:** `scripts/pilot_a1_turn.py`: 3 synthetic dialogues, 9 turns,
  on `claude-haiku-5-5` (effort low), and the same 9 on `claude-sonnet-5-5`.
* **Per call:** system prompt and tools about 1,300 tokens, the profile about
  600, a fit-summary tool result about 3,500; so about 5,000 input tokens and
  at most 800 output (thinking included) per call; at most 4 calls a turn
  (tool rounds plus one regeneration).
* **Projection:** Haiku 5.5 ($0.10 / $0.50 per M): about $0.001 a call, $0.004
  a turn, **$0.04** for 9 turns. Sonnet 5.5 ($2 / $10 per M): about $0.018 a
  call, $0.07 a turn, **$0.65** for 9 turns. Total about **$0.70**. The script
  stops at $1.00 spent; the ledger refuses any call beyond the cap.

**Actual:** $0.2437 over 52 calls on `A1_advisor` (run 1 $0.15, the fixes'
reruns and run 2 the rest); well under the $0.70 projected and the $1 stop.
