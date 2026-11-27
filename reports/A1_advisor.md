# A1 advisor: steps 2 and 3, and the number-word fix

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
  scratch script, `reports/A1_voice.md` not rewritten):** on the 30 clips ×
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
  109. Before the facts were merged, 0 profiles had an eligible policy.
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

## 3. What is still to evaluate (step 5, not run)

* 100 synthetic profiles against an independent script that reimplements
  ADVISOR.md sections 1-7 (the profiles are committed; `evalkit.shortlist` is
  what it must match exactly).
* 50 scripted dialogues (25 English, 25 Hindi/Hinglish) for slot accuracy
  (`evalkit.slot_accuracy`), offline parser and each model.
* The 350 explainer questions × 3 samples.
* The lock's violation rate before the lock, per fault type: the reply now
  keeps the first attempt's violations (`reply.model_violations`).
* **Detections are scored as P/R/F1 from counts** with a 1,000-resample
  bootstrap interval, micro and macro (classes with 5+ positives; the rest
  listed apart), per the owner's rule of 27 Nov: `evalkit.lock_detection`
  (per fault type; a caught violation that was not planted is a false alarm),
  `evalkit.eligibility_detection` ("not eligible" as the positive, unit =
  profile, "unconfirmed" counted beside it) and `evalkit.routing_detection`
  (intent per class, unit = dialogue). Tested on hand-made counts. The pilot
  gives only anecdote here: in the run between the two fixes the lock raised
  2 violations on model replies and both were false alarms (precision 0/2;
  recall not measurable, nothing was planted); after the fixes, 0 raised on
  18 replies.
* Two orchestrator models (Haiku 5.5, Sonnet 5.5), shipping the cheapest that
  passes. A pre-registration is needed before those paid runs. Projection from
  the pilot: 50 dialogues × about 4 turns × $0.016 = about $3.20 on Sonnet 5.5,
  $0.15 on Haiku 5.5, before regenerations.
* The language check's thresholds (40% Devanagari for Hindi, at most 20% for
  English) and the advice phrase list are first guesses, set on the pilot;
  step 5 should report their false-alarm rate.

## 4. Known gaps

See `docs/LIMITATIONS.md`, "The advisor". In short: eligibility is mostly
"not stated" until the parse has entry ages and sum-insured options; premiums
are almost always unavailable; many policies tie at CGHS prices; the basket
is a stated model; candidates are documents, so some products appear twice.

## Reproduce

* `python -m pytest tests/test_advisor_*.py tests/test_household_basket.py tests/test_assistant_*.py tests/test_api_advisor.py`
* `python scripts/make_fixtures.py` (advisor fixtures `advisor_fit`, `assistant_turn*`)
* `python scripts/make_a1_profiles.py`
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
