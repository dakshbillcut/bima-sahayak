"""Generate `web/API_CONTRACT.md` from the live router and the fixtures.

Written rather than hand-maintained because a hand-written contract drifts from
the code within a week, and a contract that lies is worse than none.

    python scripts/make_api_contract.py

Every description lives in `DESCRIPTIONS` below. Edit it there, never in the
generated file: `tests/test_api_contract.py` fails when the committed contract
differs from what this script writes, or when a route has no section.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bima.api.router import API_VERSION, ROUTES  # noqa: E402

OUT = ROOT / "web" / "API_CONTRACT.md"
FIXTURES = ROOT / "web" / "fixtures"

# The L6 library note, shared by every route that lists policies.
_L6_LIBRARY = (
    "Since 27 Nov 2026 (owner decision L6) the 8 parsed specs that are not "
    "hospitalisation products (4 personal accident, 3 out-patient only, 1 "
    "drone policy) are not returned, and every row carries `product_line` "
    "(`hospitalisation` | `add_on` | `narrow_hospitalisation` | "
    "`package_optional_health` | `unclassified`), `rider` (true for the 8 "
    "add-ons) and `product_line_label`, the words to show next to the name. "
    "Source: `results/spec_product_lines.json` via `bima.library`.")

DESCRIPTIONS = {
    ("POST", "/api/voice"): (
        "A1. Speech to text through Sarvam (`saaras:v4`, `mode=transcribe`). "
        "Send `{audio_base64, language?, mime?}`: `language` is a code from "
        "`/api/languages` (default `unknown`, Sarvam detects it); `mime` is "
        "the recorder's type (`audio/webm`, `audio/ogg`, `audio/mp4`, ...). "
        "Keep clips under 30 s and 10 MB.\n\n"
        "Returns `{available, text, language, reason}`. With no key, offline, "
        "or any Sarvam failure, `available` is false and `reason` says why: "
        "show it and keep the text box. It never errors, except `400` for "
        "missing or invalid base64. No fixture: the answer depends on the "
        "key (`tests/test_api_voice.py` covers it against a fake Sarvam).\n\n"
        "Every call is charged to the shared spend ledger (`BIMA_SPEND_LEDGER`, "
        "task `A1_advisor`) before it is sent, at the 30-second REST maximum; "
        "with no ledger set, or no headroom under the cap, no call is made and "
        "`reason` says so (`tests/test_voice_ledger.py`)."),
    ("POST", "/api/voice/speak"): (
        "A1. Text to speech through Sarvam (`bulbul:v4-flash`) for reading an "
        "answer aloud. Send `{text, language}` (`en`, `hi` or a BCP-47 code). "
        "Text over 2,500 characters is cut at a sentence end, and "
        "`truncated` says so.\n\n"
        "Returns `{available, audio_base64, mime, language, chars, truncated, "
        "reason}`. `audio_base64` is a WAV (`mime: audio/wav`). When "
        "`available` is false, show `reason`; the text answer stays on screen. "
        "`400` when `text` is empty. No fixture, for the same reason as "
        "`/api/voice`. Charged to the shared ledger like `/api/voice`, at the "
        "characters sent."),
    ("GET", "/api/health"): (
        "What the backend can do right now, and why it cannot do the rest. The "
        "UI calls this once on load to decide which banners and buttons to "
        "show.\n\nEvery disabled capability carries a `reason`. "
        "`BIMA_MODE=online` with no keys resolves to `offline` rather than "
        "failing on the first call."),
    ("GET", "/api/scenarios"): (
        "The prepared demo cases, read from `prototype/scenarios.json`. Each "
        "carries a complete `policy` and `claim` ready to POST to "
        "`/api/adjudicate`."),
    ("POST", "/api/mypolicy/library"): (
        "A2. Find a parsed policy by UIN, insurer or product name. Send "
        "`{query, limit?}`. Substring match on every word, no fuzzy matching: "
        "picking the wrong product silently is worse than finding nothing. "
        "`results[].doc_id` is what the other `/api/mypolicy` routes take."
        "\n\n" + _L6_LIBRARY),
    ("POST", "/api/mypolicy/schedule"): (
        "A2. Read a policy schedule, renewal notice or e-card. Send `{text}` "
        "(pages separated by a form feed) or `{pdf_base64}`.\n\n"
        "Each `fields[]` row carries the `page` and the `quote` (the line it "
        "was read from) so the user can check it. A field read twice with two "
        "different values is listed under `conflicts` and is **not used** "
        "until the user says which is right.\n\n"
        "`stored` is always `false`: uploads are read in memory and dropped."),
    ("POST", "/api/mypolicy/wording"): (
        "A2. Parse the user's own policy wording PDF in memory, for a policy "
        "that is not in the library. Send `{pdf_base64, insurer?}`. Returns "
        "`{available: true, spec, fields_found, notes}`; send `spec` back as "
        "`policy.spec` to the estimate. Returns `{available: false, reason}` "
        "when the `pymupdf` package is not installed or the document is not a "
        "health indemnity wording. No fixture: the shape depends on that "
        "package being present."),
    ("POST", "/api/mypolicy/hospital-estimate"): (
        "A2. Read a hospital's written estimate into line items. Send `{text}` "
        "or `{pdf_base64}`.\n\n"
        "`reconciliation.status` is `ok`, `mismatch` or `no_total`. A mismatch "
        "is reported with its size and never repaired. `needs_confirmation` is "
        "always `true`: show the lines for the user to check and edit, then "
        "send the confirmed lines as `admission.lines` to the estimate."),
    ("POST", "/api/mypolicy/estimate"): (
        "A2. The pre-hospitalisation estimate on the user's own policy.\n\n"
        "**Request.** `policy: {doc_id}` (from the library) or `{spec}`; "
        "optional `schedule_text` or `schedule_pdf_base64`; optional "
        "`personal` with anything the user typed (`sum_insured`, "
        "`cumulative_bonus`, `deductible`, `co_pay_pct`, `room_limit_per_day`, "
        "`claims_paid_this_year`, `continuous_since`, `policy_start`, "
        "`declared_conditions`, `maternity_benefit`), which overrides the "
        "schedule reading; and `admission`: `date` (required), "
        "`procedure_name`, `procedure_cost` *or* confirmed `lines`, `days`, "
        "`city_tier`, `room_rates: [{label, rate}]`, `network`, `member_age`, "
        "`for_declared_condition`, `is_accident`. A procedure picked from "
        "`/api/procedures` is sent as `procedure_source`, `procedure_code` and "
        "`procedure_name` exactly as that search returned them; the server "
        "looks the published rate up itself (`400` if there is no such row), "
        "uses `procedure_cost` if the user changed it, and says so.\n\n"
        "**Response.** `fields[]`: every personal field with its "
        "`source_label` (\"from your schedule, page 1\", \"you told us\", "
        "\"not provided\"). `options[]`: one per room, with `policy_pays`, "
        "`you_pay`, `steps[]` (each with `clause_id` and `page`) and the "
        "`gate` interval. `flags[]`: dated where a waiting period is involved. "
        "`sum_insured`: what is left before and after. `assumptions[]`: one "
        "row per field that was not given, with the value assumed, a labelled "
        "illustration, and the estimate computed both ways "
        "(`you_pay_assumed`, `you_pay_alternative`, `moves_by`). "
        "`still_to_ask[]`: the questions to put to the user. "
        "`admission.bill_source` says where the bill came from, in words; "
        "`admission.procedure` is the picked schedule row (`source`, `year`, "
        "`schedule_cost`, `cost_used`, `edited`, `tier_multiplier`) or null.\n\n"
        "The frontend must not hide `assumptions`: a personal estimate with a "
        "silent assumption is the thing this endpoint exists to prevent."),
    ("POST", "/api/mypolicy/preauth"): (
        "A2. The W2 pre-authorisation pack on the user's own policy. Same "
        "request as `/api/mypolicy/estimate` plus `patient` and "
        "`admission.room_rate_per_day` (required) and `admission.room_type`. "
        "Same response shape as `/api/preauth`, with `personal_fields`, "
        "`sum_insured`, `gate`, `procedure` and `bill_source` added. The "
        "expected amount comes from the personalised estimate, so the two "
        "screens cannot disagree. The pack screen uses this by default once "
        "\"My policy\" has been used in the session (its request is handed "
        "over in memory), and keeps `/api/preauth` for a typed-in policy."),
    ("POST", "/api/claim/bill"): (
        "A4. Read the final hospital bill into line items. Send `{text}`, or "
        "`{file_base64}` holding a PDF or an image, and optionally `local_only: "
        "true`.\n\n"
        "`reading.method` says how it was read: `text`, `pdf_text`, `vision` or "
        "`ocr`. `reading.reader` says who turned it into lines: `text_rules`, "
        "`pdf_text_rules`, `vision_flashlite` or `ocr_rules`. **A photo or a "
        "scanned PDF goes to Gemini 2.5 Flash-Lite by default** (B7's "
        "recommended reader: payable exact 471 of 600 synthetic readings, about "
        "US$0.00029 a bill, median 2.6 s); then `reading.sent_outside` is "
        "`true`, `reading.model` names the model, `reading.cost_usd` is what "
        "the call cost and `reading.measured` carries B7's figures. It falls "
        "back to OCR + rules (`ocr_rules`) in offline mode, without an "
        "OpenRouter key, with `BIMA_BILL_READER=ocr`, when the request says "
        "`local_only: true`, or when the call fails or the reply is unusable; "
        "`reading.fallback_reason` says which. Typed text, PDF text layers and "
        "settlement letters never go to a model. Without the OCR engine as "
        "well, the response is a `400` that says so, with the fallback reason, "
        "and asks for text. `reconciliation.status` is `ok`, `mismatch` (with "
        "the difference) or `no_total`; a mismatch is never repaired.\n\n"
        "The response is a **draft** (`confirmed: false`). Show the lines for "
        "the user to check against the paper bill and edit; nothing is computed "
        "on them until they are sent back with `confirmed: true`. Bill reading "
        "has been measured on synthetic bills only, and `check` says so."),
    ("POST", "/api/claim/settlement"): (
        "A4. Read the insurer's settlement letter or deduction sheet. Send "
        "`{text}` or `{file_base64}`. Returns `claimed`, `paid`, "
        "`total_deducted` and `deductions[]`, each with the `category` worked "
        "out from the insurer's words, plus `reconciliation` of the letter's "
        "own figures against each other. A rejection sets `repudiated` and "
        "`repudiation_text`. `claim_number` is the insurer's claim number read "
        "deterministically from a labelled line (`status`: `found`, "
        "`ambiguous` with `candidates[]`, or `not_found`; never guessed). Send "
        "it back confirmed, or a string the user typed, as "
        "`settlement.claim_number`; the appeal letter uses it in place of the "
        "`[claim number]` blank. Also a draft: `confirmed: false`."),
    ("POST", "/api/claim/audit"): (
        "A4. What the policy should pay on the confirmed bill, and which of "
        "the insurer's deductions hold.\n\n"
        "**Request.** `policy`, `schedule_text` and `personal` exactly as for "
        "`/api/mypolicy/estimate`; `bill`: `{lines, confirmed: true, "
        "admission_date, discharge_date, diagnosis, room_rate_per_day?, "
        "room_days?, icu_rate_per_day?, icu_days?, member_age?, "
        "for_declared_condition?, is_accident?}`; "
        "optional `settlement`: the object `/api/claim/settlement` returned, "
        "edited as needed, with `confirmed: true`. A bill or settlement not "
        "marked confirmed is a `400`. A deduction's `category` in the request "
        "is ignored and worked out again from its words.\n\n"
        "**Response.** `bill.lines[]`: each line with `deducted`, "
        "`payable_before_claim_level` and `reasons[]` (label, amount, "
        "`clause_id`, `page`), holding only deductions that belong to that "
        "line. `claim_level[]`: deductions that belong to no line (sub-limit, "
        "sum insured, deductible, co-pay); do not spread these across lines. "
        "`policy_should_pay`, `you_bear`, the `gate` interval, dated `flags`, "
        "`notes`, `assumptions` (each priced both ways). `bill.stay` is "
        "`ward`, `icu`, `mixed` or `none`, with `icu_rate_per_day` and "
        "`icu_days` (read from the ICU lines' quantity and rate, or as sent) "
        "and `icu_checked`: only an ICU-only stay is checked against "
        "`eligible_icu_per_day`; a mixed stay's ICU charges are paid as billed "
        "and a note says why.\n\n"
        "`comparison` is `null` without a settlement. With one: `items[]`, "
        "each with a `verdict` of `consistent`, `not_supported` or `unclear`, "
        "the `supported_amount` and `unsupported_amount`, `why`, the clause, "
        "and for `unclear` the `needs_document`; `amount_you_may_be_owed` "
        "with its `owed_range`; `letter_reconciliation`; and `repudiation` "
        "when the insurer rejected the whole claim. `not_supported_total` "
        "need not equal `amount_you_may_be_owed`, and `explanation` says "
        "why.\n\n"
        "`regulatory_notes[]` quotes the regulator with the document, date, "
        "URL and its present status. `disputed_items[]` is the input for the "
        "appeal writer; `offer_appeal` is true when there is any."),
    ("POST", "/api/appeal/eligibility"): (
        "V2. Can this complaint go to the Insurance Ombudsman yet, and on what "
        "rule. Deterministic, free, no engine run. Send `ground`, "
        "`policy_capacity`, `disputed_amount`, `filing_on`, "
        "`representation_sent`, `insurer_reply` (`none` / `rejected` / "
        "`partial`), `reply_received`, `elsewhere`.\n\n"
        "`status` is one of `eligible`, `eligible_capped` (above the "
        "Ombudsman's limit), `representation_first` (write to the insurer "
        "first), `not_yet` (with `open_from`), `out_of_time` (with "
        "`filing_deadline`) or `barred`. Every finding names its rule of the "
        "Insurance Ombudsman Rules, 2017; `source_of_rules` has the URL and "
        "retrieval date."),
    ("POST", "/api/appeal/letter"): (
        "V2/A5. The fact sheet, the eligibility result and one drafted letter "
        "(`kind`: `grievance` to the insurer, or `ombudsman`). Either the V2 "
        "request (`policy`, `claim`, `insurer_paid`, dates) or the A4 claim "
        "request (see `/api/claim/appeal`). The engine computes the payable; a "
        "caller cannot post one.\n\n"
        "`fact_sheet.deductions_supported[]` are the engine's own deductions, "
        "which the letter concedes; `deductions_disputed[]` are the insurer's "
        "deductions the policy does not support. `letter.source` is `template` "
        "unless `use_model: true`, the server runs with `BIMA_MODE=online` and "
        "an Anthropic key is set: then the live letter client "
        "(`bima.appeal.live`, the pre-registered cheapest passing model, "
        "ledgered under `A4A5_claims`) drafts it, and any failure falls back to "
        "the template (`template_after_failure`); `letter.model` names the "
        "model. `violations_before` / `violations_after` are the fact lock's "
        "and the argument check's findings (kinds include `copay_unexplained`, "
        "`engine_as_insurer`, `engine_named`) on the model's first draft and on "
        "the letter returned (`violations_after` is always empty).\n\n"
        "`model_estimates` (A5): **model estimates, never a decision**, "
        "computed after the letter from the fact sheet and never used by it (no "
        "rupee figure or fact changes with them). `past_awards` (observed "
        "shares of health awards decided for the policyholder on the grounds "
        "read from the disputed deductions, Wilson intervals); `win_chance` "
        "(the B2 outcome model's calibrated `p_allowed`, the `inputs` it was "
        "given, `sensitivity[]` (the same model with one non-merits input "
        "changed), `measured` and `caveats`; `available: false` with a `reason` "
        "when the model is not on the machine); on the claim path, "
        "`precedent_readings` (the A3 entailment model's reading of each "
        "offered precedent on the dispute's grounds, precomputed in "
        "`data/precedents/entailment.json`, with `in_training_data` per award)."),
    ("POST", "/api/appeal/export"): (
        "A5. The letter as a file: the `/api/appeal/letter` request (either "
        "shape) plus `format` (`docx` or `pdf`). The server drafts again from "
        "the engine; it never accepts letter text on trust, except "
        "`edited_text`, the user's own edit, which is exported as written and "
        "re-checked: its fact-lock findings come back in `violations`.\n\n"
        "Returns `filename`, `mime`, `content_base64`, `bytes`. The PDF embeds "
        "Noto Sans and Noto Sans Devanagari (OFL 1.1) and shapes Hindi with "
        "HarfBuzz, so the rupee sign and Devanagari print as written; "
        "`pdf_font` says which font was used (`null` for a .docx). Without "
        "`uharfbuzz` it falls back to built-in Courier (rupee sign as `Rs`, no "
        "Devanagari), and `unsupported_characters[]` and `note` say when to use "
        "the Word file instead. Not stored."),
    ("POST", "/api/claim/appeal"): (
        "A5. The appeal letter straight from the claim understander: the "
        "`/api/claim/audit` request (with a confirmed `settlement`) plus "
        "`kind` and the complaint dates (`settlement_date`, "
        "`representation_sent`, `insurer_reply`, `reply_received`, "
        "`filing_on`). Same response as `/api/appeal/letter`. The payable is "
        "the engine's on the user's policy, the amount paid is the "
        "settlement's, and the disputed deductions are exactly the audit's "
        "`not_supported` items, so nothing is typed twice.\n\n"
        "`400` when there is no settlement, or when nothing in it is "
        "disputed."),
    ("POST", "/api/ulip/parse"): (
        "A7. Read a benefit illustration: `{text}` or `{pdf_base64}` (a PDF with a "
        "text layer; needs PyMuPDF). Reads IRDAI's Annexure 1 Part A (linked) and "
        "Annexure 6 (non-linked non-par); anything else goes to the form.\n\n"
        "Returns `{layout, illustration, unread[], warnings[], confirmed: false, "
        "stored: false, privacy, next}`. `illustration` is null when nothing could be "
        "read; each row keeps `line` and `page`. `illustration.source.synthetic` is "
        "true for the demo's synthetic text: show that it is not a real policy. "
        "`400` for no text or bad base64."),
    ("POST", "/api/ulip/analyse"): (
        "A7. The true-cost check: `{illustration, confirmed, assumptions}`. A parsed "
        "illustration (`source.kind == \"parsed\"`) needs `confirmed: true`; a "
        "typed-in one (`manual`) does not. `assumptions`: `term_premium` (the user's "
        "quote; none is assumed), `term_cover`, `term_years`, `expense_ratio_pct` "
        "(assumed 1), `income`, the judgement thresholds, and `told_guaranteed`, "
        "`told_deposit`, `sold_at_bank` (null = not answered).\n\n"
        "Returns `scenarios[]` (one per 4%, 8% or guaranteed: `irr_pct`, "
        "`maturity_value`, `printed_net_yield_pct`, `net_yield_gap_pp`, "
        "`surrender[]`, `charges`, `alternatives[]` with `break_even_term_premium` "
        "and, with a term premium, `final_value`, `difference`, "
        "`alternative_irr_pct`, `death_benefits[]`), `flags[]` (each with `status` "
        "raised / clear / not_checked, `basis[]`, `rules[]` quoted with page, `w5` "
        "award evidence, `threshold` labelled judgement), `assumptions[]` (value, "
        "default, kind, basis), `product` (UIN, IRDAI list, LifeSpec) and "
        "`disclaimer`, which must stay on screen. Money is numeric."),
    ("POST", "/api/ulip/products"): (
        "A7. `{query, limit?}`: savings, pension and linked products whose policy "
        "document LifeSpec read, with IRDAI's status. Not a ranking."),
    ("POST", "/api/ulip/example"): (
        "A7. The demo's synthetic illustrations (`ulip_text`, `endowment`, "
        "`endowment_text`) with `synthetic_note`. Not real policies."),
    ("POST", "/api/portfolio/read"): (
        "A6 My policies. Read one uploaded document in memory (the replacement for "
        "an account-aggregator or ABHA pull; nothing is fetched from any account "
        "and nothing is stored): `{text}` or `{pdf_base64}`, `kind` `health`, "
        "`life` or `auto` (default; `400` when it cannot tell). Returns `fields[]` "
        "(`field`, `value`, `page`, `quote`, `conflict`), `conflicts{}` (a field "
        "read with two values is not used until the user picks), `notes[]`, "
        "`stored: false`, `privacy`. Health adds `library_matches[]` (parsed "
        "policies whose UIN is on the page); life adds `plan_type` (`value`, "
        "`from`: the UIN letter or the plan name, `listed`: IRDAI's list)."),
    ("POST", "/api/portfolio/check"): (
        "A6 My policies. The household and its policies as the user confirmed "
        "them: `{today?, household: {members[] (age, name?, sex?, relation?, "
        "annual_income?, dependant?), price_level?, room_rate?, plans_child?, "
        "life_multiple?}, health[] ({id?, policy: {doc_id} | {spec} | {typed: "
        "{sum_insured, ...}}, schedule_text?, personal?, covers[], floater?, kind?, "
        "premium?, premium_frequency?}), life[] ({id?, schedule_text?, "
        "life_assured?, sum_assured?, premium?, premium_frequency?, start?, end?, "
        "next_due?, plan_type?, ...})}`. What the user typed wins over the "
        "schedule.\n\n"
        "Returns `policies[]` (in the order added; never ranked), `renewals[]` "
        "(by date, with `days_left`, `within_window` (30 days, a display choice), "
        "`grace_days` and the grace-period rule quoted), `premiums` (as stated, "
        "`per_year_known` only where the frequency is known), `overlaps[]` (two "
        "indemnity policies on one member, with the para 18(a) rule quoted), "
        "`gaps[]` (`no_health_cover`, `claim_not_paid`, `waiting_period`, "
        "`no_life_cover`, `dependants_without_life_cover`), `underinsurance` "
        "(`claims[]` per member and basket claim: `bill`, each policy's `pays` "
        "alone with its engine `steps` and `grounds`, and `pays_low`/`pays_high`, "
        "`you_pay_low`/`you_pay_high`, equal when one policy covers; "
        "`members[]` with the NSS-weighted expected shortfall a year; "
        "`floaters[]` drawn down in one year; `waiting_periods[]` and "
        "`waiting_claims[]` still running; `totals`), `sensitivity[]` (at 1x, 2x, "
        "3x when no price level is given), `life_cover` (sum assured in years of "
        "income; `target` and `shortfall` only against the user's own "
        "`life_multiple`, with `multiple_note`), `assumptions[]`, `method`, "
        "`synthetic_note` and `notice` (the not-a-licensed-adviser notice: keep it "
        "on screen). Money is numeric."),
    ("POST", "/api/portfolio/example"): (
        "A6. The synthetic demo household: `request` (ready for "
        "`/api/portfolio/check`), `documents` (the two synthetic schedules as "
        "text) and `synthetic_note`. Invented people and schedules."),
    ("POST", "/api/terms"): (
        "A3. Terms to watch for one policy: `{\"policy\": {\"doc_id\"}}` (or `uin`, "
        "or a whole `spec` for an uploaded wording). Three parts (definitions in "
        "`docs/TERM_FLAGS.md`).\n\n"
        "`market.flags[]`: terms worse than at least 75% of the parsed in-patient "
        "policies that state the same term, each with `worse_than`, `n`, "
        "`worse_than_pct` (floored), `reason`, `page` and `quote`; "
        "`market.not_stated[]` names terms the wording does not state. "
        "`wording.flags{}`: the B6 model's clause flags by kind, `flagged[]` "
        "(at or above the threshold) and `possible[]`, each with page, heading, "
        "text and probability. Thresholds come from two people's labels by "
        "cross-validation: a kind is `provisional: false`, with a `threshold` and its "
        "out-of-fold `precision` (and 95% intervals), only where the interval supports "
        "the precision target; every other kind is `provisional: true`, has no threshold "
        "and lists clauses only as `possible[]`. `wording.available` is false for an "
        "uploaded wording. "
        "`evidence.grounds{}`: Ombudsman health complaints mentioning each ground "
        "and the share won by the policyholder with a 95% interval, and award "
        "excerpts with names removed. Show `disclaimer`."),
    ("POST", "/api/assistant/ask"): (
        "A1. A question about one policy: `{\"policy\": {\"doc_id\" | \"uin\" | \"spec\"}, "
        "\"question\", \"lang\"?: \"en\" | \"hi\" | \"auto\", \"today\"?}`. `answer.text` is the "
        "reply; "
        "every figure in it is in `answer.facts` and came from a tool in this turn "
        "(`answer.lock.passed`). `answer.citations[]` are clauses whose quoted words the "
        "document contains (document, `section`, `page`, `quote`); IRDAI definitions cite "
        "the circular with its `url`. `answer.clauses[]` are search results shown beneath. "
        "`answer.abstained` true means the policy says nothing we could find. "
        "`answer.route` is `fields`, `define`, `search`, `scenario` or `scenario_needs`. "
        "A typed \"what would I pay\" question that gives the bill, the days and the sum "
        "insured runs the engine as `/api/assistant/scenario` does with `bill_total` (the "
        "typed bill is the total, room included; `scenario`, dated by "
        "`today`, default the clock): `result` is that route's `result`, null on every "
        "other route. Otherwise (`scenario_needs`) the reply names all four inputs and "
        "points to the \"What would I pay?\" form, and `answer.needs[]` lists the ones "
        "the question did not give. "
        "`answer.source` is `template` offline. Show `disclaimer`."),
    ("POST", "/api/assistant/scenario"): (
        "A1. What the policy would pay on a bill, at the user's own sum insured: "
        "`policy` plus `bill_total`, `sum_insured` (required: the wording does not "
        "state it), `days`, optional `room_rate` and `today` (the admission date, "
        "default the clock). `bill_total` is the expected total bill, room included "
        "(owner decision, 28 Nov 2026): the room is `days` x `room_rate` (without one, "
        "the policy's room entitlement, else an assumed rate, named in the answer), the "
        "rest is treatment, and the engine's bill is the total; `result.bill_split` "
        "gives `bill_total`, `days`, `room_rate`, `room_rate_assumed`, `room_basis`, "
        "`room_total` and `treatment`. A room of the whole bill or more is not computed: "
        "`answer.route` is `scenario_needs`, `answer.needs` names the bill, the days and "
        "the room rent, and `result` is null. The older `procedure_cost` (treatment "
        "only, the room added on top, with an optional `city_tier`) is still accepted in "
        "place of `bill_total`; sending both is a 400. `result` is the "
        "`/api/mypolicy/estimate` response (engine steps with clauses, gate interval); "
        "`answer` is as in `/api/assistant/ask`."),
    ("POST", "/api/claim/pack"): (
        "A4. The reimbursement claim pack. Same request as `/api/claim/audit` "
        "plus `who` (`policyholder`, `patient`, `hospital`, and optional "
        "`pre_hospitalisation` / `post_hospitalisation` amounts), "
        "`documents_held` (names from the checklist) and `today`.\n\n"
        "`form[]` is IRDAI's Claim Form Part A, field by field: `value` and "
        "`source` where known, `blank: true` and why where not. Nothing is "
        "guessed, and bank details are never filled. `source` names the "
        "circular, its date, URL, retrieval date and `cautions`; show the "
        "cautions. `checklist[]` starts with the form's own thirteen items. "
        "`cover_letter` is a template (no model writes it), with its own "
        "`cover_letter_source`."),
    ("POST", "/api/adjudicate"): (
        "Run the deterministic engine and the verification gate on one claim.\n"
        "\nSend `candidate` to check a settlement the engine did not produce — "
        "this is what the gate slider does. Omit it and the gate checks the "
        "engine's own answer, which must always pass.\n\n"
        "**Errors.** `400` with `kind: \"bad_request\"` and the offending field "
        "named, for anything the caller can fix. `500` only for a genuine "
        "server fault. The endpoint never raises."),
    ("POST", "/api/advisor/fit"): (
        'A1 step 2. The fit report for a needs profile: `{"profile": {...}, '
        '"today"?: "YYYY-MM-DD"}`. Each profile slot is a bare value (counts as '
        'typed by the user) or `{"value", "source": "user"|"chat"|"assumed", '
        '"note"?}`; `assumed` with `value: null` means skipped (the stated '
        "default is used). Slots: `members` (`[{age, sex?, relation?, "
        "age_days?}]`; `age_days` for a baby, checked against an entry age in "
        "days), "
        "`sum_insured` (both required), `sector`, `city` (recorded only), "
        "`price_level` (multiple of CGHS), `room_rate`, `plans_child`, "
        "`planned_delivery`, `requires_restoration`, `criterion` "
        "(`lowest_out_of_pocket` default, `lowest_premium`, "
        "`lowest_expected_out_of_pocket`), `start_date`, `premiums` (`{doc_id: "
        "rupees}`, the user's quotes), `current_policy` (`{doc_id, "
        "continuous_months?, sum_insured?, renewal_date?}`), `pre_existing`.\n\n"
        "`ready: false` with `missing[]` when members or the sum insured are "
        "absent. Otherwise `policies[]` are the listed candidates (no condition "
        "\"not met\") in the criterion's order, ties by product name (case-insensitive) "
        "(`tradeoff.tied_on_criterion`); `not_eligible[]` are apart, with the "
        "reason. Each policy: `eligibility.status` (`eligible` only when every "
        "condition is `met`; `unconfirmed` when one is `not_stated`), "
        "`claims[]` (engine result per basket claim, `steps[]` with `clause_id` "
        "and `page`), `total_you_pay`, `expected_you_pay_per_year`, `premium` "
        '(`known: false` and `source: "premium not available"` unless quoted or '
        "printed), `terms_to_watch[]` (A3 market flags, worst three), "
        '`ped_waiting_period`, `scorecard` (W1, `order: "not ranked"`), '
        "`porting` (W4, null without `current_policy`), `tradeoff` (against the "
        "next policy; null on the last). `basket` has the claims priced from "
        "CGHS 2020 Delhi/NCR NABH rates with `citation` (file, page, serial); "
        "`sensitivity.variants[]` gives the order at the price levels and room "
        "rates not given. Show `notice` (or `notice_hi`) always. "
        "`profile_table[]` is every slot with its source, for the editable "
        "profile. Not fixtured in full: the fixture keeps 8 rows of each list."),
    ("POST", "/api/assistant/turn"): (
        'A1 step 3. One conversation turn: `{"message", "profile"?, "asking"?, '
        '"lang"?: "en"|"hi"|"auto", "policy"?: {"doc_id"|"uin"}, "use_model"?: '
        'bool, "model"?: "claude-haiku-5-5"|"claude-sonnet-5-5", "history"?: '
        '[{"role", "text"}], "today"?}`. The server keeps no state: send back '
        "`profile` (edited or not) and `asking` (the previous response's "
        "`next_question`).\n\n"
        "`reply.text` is the reply, in `reply.lang`; `reply.lock.passed` is "
        "always true for the text returned (amounts, dates, periods, "
        "percentages, clauses and UINs from this turn's tools, the message or "
        'the profile; no "best policy" or "I recommend"). `reply.source` is '
        "`template` offline, or `model`; `reply.fell_back` true means a model "
        "reply failed the lock twice (`model_violations[]`) or no model was "
        "reachable (`fallback_reason`). `understood[]` says what was read from "
        "the message (marked `chat` in the profile, shown so the user can "
        "correct it). `intent` is `profile` or `explain`; `fit` is the fit "
        "summary (first five, counts, basket, sensitivity) once the profile is "
        "complete, else null; `answer` is the `/api/assistant/ask` answer for "
        "an explainer question, else null. `missing[]`, `next_question`, "
        "`profile_table[]`, `notice` as in `/api/advisor/fit`."),
    ("POST", "/api/policies"): (
        "V1. " + _L6_LIBRARY
        + " `/api/policy` returns 400 for a hidden doc_id."),
    ("GET", "/api/policies/summary"): (
        "V1. `summary` is computed on the 110 standalone hospitalisation "
        "products (`population`, `n_parsed` = 130 and `product_lines` say so)."),
    ("POST", "/api/porting/policies"): "W4. " + _L6_LIBRARY,
    ("GET", "/api/languages"): (
        "A1. The voice languages: `languages[]` (codes for `/api/voice`) and "
        "`available` (false with no Sarvam key or offline; the screen then "
        "keeps the text box only)."),
    ("POST", "/api/entailment"): (
        "R2/A3. Does an award's text support a hypothesis about the denial "
        "ground: `{premise, hypothesis}`, both required (`400` otherwise). "
        "Returns `{available, value, confidence, reason, model_id}`; "
        "`available: false` with a `reason`, never a guess, when the model is "
        "not on the machine. No fixture: model-backed "
        "(`tests/test_api_models.py`)."),
    ("POST", "/api/outcome"): (
        "B2. How often the ombudsman allowed complaints like this one: "
        "`{facts, ...}` (`facts` required). A base rate from award metadata "
        "and the grounds in the text, not a forecast about one policy: "
        "`p_allowed` (calibrated), `p_allowed_uncalibrated`, `grounds[]` and "
        "`note` say so. `available: false` with a `reason` without the model. "
        "No fixture: model-backed (`tests/test_api_models.py`)."),
    ("POST", "/api/precedents"): (
        "W5. Real award ids from the corpus ranked by BM25: `{query, k?}` "
        "(`k` 1 to 25, default 5). `value[]` are award rows with `score`; "
        "`indexed_awards` and `note` say nothing is generated. `available: "
        "false` with a `reason` without the index. No fixture: model-backed "
        "(`tests/test_api_models.py`)."),
    ("POST", "/api/procedures"): (
        "V0. Search the published CGHS and PMJAY schedules: `{query, "
        "limit?}` (default 20). No fuzzy matching: a near miss here becomes a "
        "wrong cost estimate."),
    ("POST", "/api/estimate"): (
        "V0. What a typed-in policy pays and what you pay for each room "
        "choice: `policy` (`sum_insured` required, `room_cap_pct`, ...), "
        "`procedure_cost` (positive), `procedure_name`, `procedure_source`, "
        "`days` (1 to 60, default 4), `city_tier`, `admission_date`, "
        "`is_pre_existing`. Returns `options[]`, `best_for_you`, "
        "`upgrade_cost`, `assumptions` and `disclaimer`. For the user's own "
        "parsed policy use `/api/mypolicy/estimate`."),
    ("POST", "/api/preauth"): (
        "W2. The pre-authorisation pack for a planned admission on a "
        "typed-in policy: `policy`, `patient`, `admission`, `procedure_cost` "
        "and the procedure fields. Returns `fields[]` with `blank_count` and "
        "`filled_count`, `flags[]`, `checklist[]`, `expected` and `source`."),
    ("POST", "/api/policy"): (
        "V1. One scored policy from the demo library: `{doc_id}` (required). "
        "`400` for a doc_id that is not in the scored set or is hidden under "
        "L6. No fixture (exempt in `tests/test_api_contract.py`)."),
    ("POST", "/api/scorecard"): (
        "W1. The insurer scorecard from `results/w1_scorecard.json`: "
        "`{sector?}` filters by sector (`400` for an unknown one; `503` when "
        "the file has not been built). `insurers[]` in alphabetical order "
        "(`order` says there is no ranking), with `warning`, `rules`, "
        "`sources_available` and `corpus`."),
    ("POST", "/api/porting"): (
        "W4. Porting from one parsed policy to another: `current_spec`, "
        "`target_spec`, `continuous_months`, `old_sum_insured`, "
        "`new_sum_insured`, `renewal_date`, `today?`. Returns the porting "
        "`window` (from either policy's own clause, with page and quote, or a "
        "status saying neither states one), `credits_transferable`, "
        "`waiting_periods_on_new_policy[]` (served and remaining months, with "
        "the clause), `increase_restarts_waits`, `checklist`, `scores`, "
        "`basket` and `not_shown` (no recommendation, ranking or prices). "
        "No fixture (`tests/test_api_porting.py` covers it)."),
}

TYPE_NOTES = """
## Types

Money is always a **number**, never a preformatted string. Formatting is the
UI's job (`inr()` in `src/lib/api.ts`); computing is the engine's. A response
that contained `"₹1,48,275"` would force the frontend to parse money, and a
parser is a place for the UI to disagree with the audit trail.

`clause_id` may be `null` only where the engine genuinely has no citation. Every
deduction step in practice carries one, and `tests/test_api_adjudicate.py`
asserts it.

`gate.p_lo` and `gate.p_hi` are `null` when too little of the policy resolved
for the gate to bound the payable. That is reported rather than hidden: a gate
with no bound has proved nothing, and the UI must say so.
"""


def shape(value, indent: int = 0) -> str:
    pad = "  " * indent
    if isinstance(value, dict):
        rows = []
        for k, v in value.items():
            if isinstance(v, (dict, list)) and v:
                rows.append(f"{pad}  {k}:")
                rows.append(shape(v, indent + 2))
            else:
                rows.append(f"{pad}  {k}: {kind(v)}")
        return "\n".join(rows)
    if isinstance(value, list):
        return (shape(value[0], indent) + f"\n{pad}  ... (list)"
                if value else f"{pad}  (empty list)")
    return f"{pad}{kind(value)}"


def kind(v) -> str:
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "number"
    if v is None:
        return "null"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "list"
    if isinstance(v, dict):
        return "object"
    return "unknown"


def render() -> str:
    """The contract text, exactly as written to `web/API_CONTRACT.md`."""
    lines = [
        "# API contract",
        "",
        f"**Version {API_VERSION}.** Generated by `scripts/make_api_contract.py` "
        "from the live router and the recorded fixtures. Do not edit by hand: "
        "regenerate it, so it cannot drift from the code.",
        "",
        "Base URL is the server's own origin; the demo serves the frontend and "
        "the API from one port, so paths are relative and there is no CORS.",
        "",
        TYPE_NOTES.strip(),
        "",
        "---",
        "",
    ]

    for (method, path) in sorted(ROUTES, key=lambda r: r[1]):
        lines += [f"## `{method} {path}`", ""]
        desc = DESCRIPTIONS.get((method, path), "")
        if desc:
            lines += [desc, ""]

        if path == "/api/adjudicate":
            lines += [
                "### Request", "", "```json",
                json.dumps({
                    "policy": {
                        "sum_insured": 500000, "room_cap_pct": 1,
                        "copay_pct": 10, "deductible": 0,
                        "proportionate": True, "exclude_pharmacy": True,
                        "exclude_consumables": True, "exclude_implant": True},
                    "claim": {
                        "admission_date": "2024-06-10",
                        "discharge_date": "2024-06-14",
                        "diagnosis": "Acute appendicitis",
                        "is_pre_existing": False, "is_icu": False,
                        "room_occupied": "Deluxe Room",
                        "room_charged_per_day": 10000,
                        "lines": [{"description": "Surgeon fees",
                                   "head": "doctor", "amount": 65000}]},
                    "candidate": None,
                }, indent=2),
                "```", "",
                "`head` must be one of: `room`, `doctor`, `ot`, `investigation`, "
                "`nursing`, `pharmacy`, `implant`, `consumables`, `other`, "
                "`icu`, `procedure`, `ambulance`. An unknown head is a `400`, "
                "not silently remapped — remapping would change the "
                "proportionate-deduction exemption and move the settlement.",
                "",
                "`non_payable` is **not** accepted from the caller. It is "
                "resolved from the IRDAI Annexure I table using the description "
                "text, so a caller cannot declare an excluded item payable.",
                "",
                "`claim.differential_billing` (optional): does the hospital "
                "charge more for associated services in a higher room "
                "category? `yes`, `no` or `unknown` (the default; any other "
                "value is a `400`). `unknown` keeps the proportionate "
                "deduction and adds a warning with the amount at stake; `no` "
                "applies no proportionate deduction (the room-rent excess is "
                "still deducted).",
                "",
            ]

        fixture_name = {"/api/health": "health", "/api/scenarios": "scenarios",
                        "/api/adjudicate": "adjudicate_room_upgrade"}.get(path)
        fx = FIXTURES / f"{fixture_name}.json" if fixture_name else None
        if fx and fx.exists():
            body = json.loads(fx.read_text(encoding="utf-8"))
            lines += ["### Response", "", "```", shape(body), "```", "",
                      f"A full recorded example is in "
                      f"[`fixtures/{fixture_name}.json`](fixtures/{fixture_name}.json).",
                      ""]
        lines += ["---", ""]

    lines += [
        "## Keeping this honest",
        "",
        "`tests/test_api_contract.py` compares every live response against its "
        "fixture's shape and fails on a field that appears, vanishes or changes "
        "type. So:",
        "",
        "- a backend change that breaks the UI fails the test;",
        "- a stale fixture that the UI was built against also fails it.",
        "",
        "After a deliberate change: `python scripts/make_fixtures.py`, then "
        "`python scripts/make_api_contract.py`, then **read the diff** before "
        "committing. Regenerating without reading is how a contract test stops "
        "testing anything.",
        "",
    ]

    return "\n".join(lines)


def main() -> None:
    # Bytes, not write_text: on Windows write_text writes CRLF and the whole
    # file becomes a diff against the LF copy in git.
    OUT.write_bytes(render().encode("utf-8"))
    print(f"-> {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes, "
          f"{len(ROUTES)} endpoints)")


if __name__ == "__main__":
    main()
