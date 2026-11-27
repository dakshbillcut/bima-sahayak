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
    "eligible", for p014 and p027. **A product bug, not fixed here** (the fix
    changes the fit report and its fixtures; see the final report).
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
