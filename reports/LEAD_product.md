# Product follow-ups (lead/product, 27-28 Nov 2026)

Branch `lead/product`, from `lead/integ` at `4aca1ab`. Lead prompt sections
2.6 ("along the way") and 2.3. Every bill, schedule, letter and person below is
**synthetic or invented**; the policies are real parsed wordings. No paid call
was made (spend: $0). Numbers are measured by the commands given; nothing here
was checked by a person.

## 1. The pre-authorisation pack on the user's own policy

`/api/mypolicy/preauth` existed (A2) but the pack screen posted only the
typed-in policy to `/api/preauth`. Now the screen has two tabs:

- **On my policy** (the default once "My policy" has been used in the
  session). "My policy" hands its last estimate request to the pack screen in
  memory (`web/src/lib/handoff.ts`, gone on reload, nothing stored): policy,
  schedule, the details the user gave and the admission, including confirmed
  hospital-estimate lines or a picked procedure. The user adds the room rate
  offered, the room type and the patient's name and card id. Without a
  hand-over the tab offers library search, a schedule box, a cost and a worked
  example.
- **Type the policy's terms**: the original W2 path, unchanged.

Figures (DEMO_SCRIPT "W2 · The pre-authorisation pack, on your policy";
`tests/test_demo_product.py`): the A2 worked example with a Deluxe room at
₹12,000 a day for 3 nights: bill ₹1,67,000, policy pays ₹1,36,530, you pay
₹30,470 (gloves ₹1,800, room excess ₹13,500, co-pay ₹15,170); first flag "above
your entitlement by Rs 4,500 per day". The response now also carries
`procedure` and `bill_source`.

## 2. The procedure picker on "My policy" (V0 / A2)

What the records said: A2's report section 7 and REPORT_FOR_REVIEW (A2, "Not
done") list "Procedure picker from the 2,814-procedure list on this screen ...
wiring it in is a small frontend change". TASKS and PROGRESS have no other line
on it.

Built as more than a frontend change, because the browser should not be the
source of a schedule rate:

- `bima.api.estimate.find_procedure(source, code, name)`: the schedule row,
  matched exactly on all three. `/api/mypolicy/estimate` (and `/preauth`) take
  `procedure_source`, `procedure_code`, `procedure_name` as `/api/procedures`
  returned them; the server looks the published rate up (400 if no such row),
  uses `procedure_cost` if the user changed it and says so, then applies the
  city tier (an assumption, labelled) and the bill shape.
- `admission.bill_source` now says what the bill came from in every case. It
  used to call a typed cost "a published schedule rate", which was wrong for a
  typed cost. `admission.procedure` holds the row (`source`, `year`,
  `schedule_cost`, `cost_used`, `edited`, `tier_multiplier`).
- Screen: a search under "Or a procedure from the published schedules", the
  picked row with its schedule and year, and a city-tier select (the A2 screen
  had none and always sent tier 1).
- Tests: `tests/test_mypolicy_procedure.py` (7), including a known-answer test
  of the metro multiplier through the bill shape on every room option.

Figure (DEMO_SCRIPT "A2b"): Femoral Hernia Repair, CGHS rate list (NABH) 2020,
₹18,285, tier 1, 3 nights, the demo schedule: at your entitlement bill ₹40,784,
policy pays ₹36,705.60, you pay ₹4,078.40.

Also fixed: the screen's worked-example schedule still had first inception
15/03/2025 after the demo moved to 15/03/2024 (8453681), so the live screen and
DEMO_SCRIPT disagreed. `tests/test_web_worked_example.py` now checks every line.

## 3. ICU charges in the claim audit

Before: the bill path never set `icu_days`, so ICU lines were paid as billed
(LIMITATIONS, claims list, item 6). Now (`bima.claims.audit.stay_facts`):

- ICU rate and days come from the ICU lines' printed quantity x rate (the same
  rule as ward lines: one rate, or the highest of several with a note), or from
  `bill.icu_rate_per_day` / `bill.icu_days` typed by the user. An ICU total is
  never divided by days: an ICU line can hold more than the bed.
- **ICU-only stay**: goes through the engine's existing ICU branch
  (`tests/test_engine_icu.py`): the ICU limit replaces the room limit, the ICU
  excess sits on the ICU lines, and where the policy has a proportionate clause
  the associated charges scale by the ICU ratio, as the standard product's
  clause does ("the actual rate per day of Room Rent/ICU/ICCU charges",
  IRDAI/HLT/REG/CIR/193/07/2020, Annexure 1, clause 4.1, Note 2, p. 121; checked
  on the PDF in `data/manual/irdai/regulations/`). The note on screen states the
  amount at stake under the June 2020 norm (151/06/2020, listed as superseded),
  which did not permit a proportionate deduction for ICU charges. The engine is
  unchanged.
- **Mixed ward + ICU stay**: no rule invented. Ward days are checked as before;
  the ICU charges are paid as billed with a note naming the ICU limit and why
  (no primary-source rule, `docs/REGULATORY_FINDINGS.md` section 6).
- No ICU limit in the policy: paid as billed, said; the ward limit is never
  applied to ICU days.
- Response: `bill.stay` (`ward|icu|mixed|none`), `icu_rate_per_day`,
  `icu_days`, `icu_checked`, `eligible_icu_per_day`. Claim screen: ICU rate and
  days inputs, a "Load the ICU example" button, and the ICU line above the bill.
- Tests: `tests/test_claim_audit_icu.py` (10 known-answer cases, hand-worked in
  the docstring), the existing mixed-stay test unchanged and passing.

Figures: ICU-only, 3 days at ₹15,000 on a 2% (₹10,000) ICU limit with a 10%
co-pay and a proportionate clause: ₹1,35,000 → ₹90,000.02 (was ₹1,21,500).
Demo (Special Care Gold, no proportionate clause, no co-pay): ₹94,300 →
₹79,300 (`web/fixtures/claim_audit_icu.json`).

**A4 text evaluation re-run** (`python scripts/eval_a4_claims.py`, 200 cases):
**nothing moved because of the ICU change** (0 of 200 rows differ; the
generator's bills have no ICU lines, so this path is not measured by A4).
One row moved because of the co-pay fix (section 4): C181 (Care Supreme), true
and product payable both ₹89,253 → ₹99,170, one fewer correct deduction (test
`correct_deductions_called_not_supported.n` 436 → 435); every rate unchanged
(test: pays exact 1.0, wrongful recall 0.9915 [0.9532, 0.9985] n 117,
precision 1.0, owed exact 1.0). Saved as `results/a4_claims_eval_text_27nov.json`.
`results/a4_claims_eval.json` is left as it was: it is an `--images` run from
`7847a63` on the A4 branch, and a text run at `lead/integ` already differs
from it on 200 rows (n of wrongful items 123 → 117 on test, etc.) because of
the streams merged since; that drift is not from this branch.

## 4. The three suspected co-pay misreads (four specs)

| Spec | Wording, page, quote | Verdict | After |
|---|---|---|---|
| Care Supreme `0ee0258712855b18` (the file is the **Customer Information Sheet**, not a wording) | p. 6: "If the Insured Person takes medical treatment, without first consulting the independent Medical Practitioners empanelled by the Company ( other than due to Emergency), then the Insured Person will have to pay a co-payment of 10% on each and every hospitalization claim." p. 12: "Specified Co-payment percentage (as opted) applicable on each claim." | **Misread**: conditional; the "If" opens the sentence ~200 characters before "co-payment", outside the old 120-character window | absent, reason quotes the sentence |
| Aspire `ecb9091c62ef48f5` | p. 11: "Note: You will have to bear additional co-payment IF treatment is taken in a higher room category than the eligible room category" followed by a table: Shared → Single 10%, Shared → Deluxe/Suite 25%, Single → Deluxe/Suite 15% | **Misread**: additional, only for a higher room category; "additional" is in the sentence leading to the table, not within 40 characters | absent, "increase or additional co-payment" |
| Aspire `e970f2d6593535b5` | p. 14: the same note and table | **Misread**, same | absent, same |
| Senior First `cb42f5537482f39d` | p. 9: "The default co-payment in the product is 50% which You can modify to 40% or 30% or 20% at inception of the first policy." | **Not a misread**: a co-pay on every claim, 50% unless lowered at inception; the user's schedule overrides it in A2/A4 | unchanged, a test pins it |

Fix (`bima.parsing.wording_spec._sentence_lead`): the increment and condition
checks also read the sentence that leads to the percentage, from its start (a
full stop, colon, semicolon, ? or ! followed by space), clipped to the page and
400 characters. Three tests (`tests/test_wording_spec.py`), one per case.

**Diff of all 130 specs** (re-parse before and after, field by field): before
the fix the re-parse reproduced the committed specs exactly; after it, **only
`co_pay` changed, in exactly these 3 specs**. Engine effect on the standard
basket (`results/spec_change_copay_27nov.json`, 200 claims seed 11): 3 specs,
600 claim outcomes changed (every claim on those specs: the 10% co-pay is
gone), mean payable +11.1% on each; no repudiation changed. V1 scores
unchanged (none of the three has a room rule). A3 market flags unchanged (18 of
123; co-pay is stated by 27 rather than 30 of the 123). A2 30 users unchanged
(identical apart from provenance).

## 5. Voice spend in the shared ledger

- Found: `Desktop/bima-sahayak/results/spend.jsonl` (the main checkout, a clone
  at the time with no `BIMA_SPEND_LEDGER`) holds **72 events = 36 calls,
  $0.019659, task `A1_advisor`**: 30 `saaras:v4` STT calls of the A1 voice eval
  (25 Nov, "A1 voice eval STT daksh_*"), 4 `saaras:v4` and 2 `bulbul:v4-flash`
  "A1 voice live check" calls. None of the 72 ids, and no `saaras` event at all,
  was in the shared ledger (`Minor Project_DakshAmey/results/spend.jsonl`).
- Moved with a new ledger API, `Ledger.import_events(source, note)`: appends
  each event unchanged (ids kept) plus `imported_from`, `import_note`,
  `imported_utc`, under the ledger's lock; skips any event already there; refuses
  an id that is there with different fields. Run once by
  `scripts/import_clone_spend.py --apply` (commit `3beedf9`):
  **72 imported, 0 already present, $0.019659 settled, $0 open**;
  `A1_advisor` settled $0.2437 → $0.2634. A second dry run finds 0 to import.
  The clone's file was only read (sha256 unchanged, recorded in
  `results/spend_import_a1_voice.json`). **Do not add the clone's file to any
  total again**: its 72 lines are now in the shared ledger.
- From now on: `bima.llm.budget.shared_ledger()` returns the ledger at
  `BIMA_SPEND_LEDGER` (environment or `.env`) and **refuses** when it is unset,
  instead of falling back to the checkout's own file.
  `scripts/voice_sarvam_transcribe.py` uses it. The app's own voice endpoints
  (`/api/voice`, `/api/voice/speak`) **charged no ledger at all** before; they
  now reserve and settle on `A1_advisor` (STT at the 30-second REST maximum,
  Rs 0.49/min; read-aloud at the characters sent, Rs 2/1,000; Rs 80/USD, all as
  documented on 26 Nov), and make no call without a ledger or headroom.
  `tests/conftest.py` gives every test a private ledger so no test can write to
  the shared one. Laptop setup and `.env.example` say voice needs
  `BIMA_SPEND_LEDGER`.

## 6. Records changed

`web/API_CONTRACT.md` (picker fields, ICU fields, voice ledger), fixtures
`mypolicy_estimate_procedure` and `claim_audit_icu` (new, under the contract
test) and the re-recorded A2/A4 fixtures, three DEMO_SCRIPT steps (W2 on my
policy, A2b, A4b) with their figures pinned in `tests/test_demo_product.py`,
deep-link smoke tests for the three screens, LIMITATIONS (claims item 6
superseded in place), REGULATORY_FINDINGS section 6, PARKING_LOT 12-14,
HEADLINE V1-1c and V1-5c (V1-1b, V1-5b kept, superseded), the L6 report's
section 4 note.

**Smoke-test hang (A8).** Headless Chrome's `--dump-dom` was read through
`subprocess.run(capture_output=True, timeout=120)`. On Windows Chrome's crashpad
handler inherits that stdout pipe and keeps it open after Chrome exits, so the
call never returned: the suite sat on the first render test. The DOM now goes to
a file with a hard 120 s kill (`_dump_dom` in `tests/test_demo_smoke.py`); the
assertions are unchanged. On this loaded machine the first Chrome launch of a
run sometimes still takes more than 120 s and is then skipped with that reason
instead of hanging. `tests/test_demo_smoke.py` on its own: 16 passed, 1 skipped.

**Checks at `8b2e833`:** full suite 2,524 run before the last fix (2,490 passed,
34 skipped, 3 failed: two demo-figure guards that counted the new steps inside
the A2 and A4 sections, and my own pre-auth deep-link test expecting the wrong
tab; all three fixed in `8b2e833` and re-run green with the smoke file); ruff
clean; `verify_silent_bugs.py` 23 verified, 0 not, suite green after restore.

