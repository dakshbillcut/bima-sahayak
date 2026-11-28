# Demo script

**Before you start:** set `BIMA_MODE=offline` in `.env` (or have no `.env` at
all). Run the demo offline even if the wifi works. Nothing on this script needs
the internet except the optional voice beat, and a dropped connection
mid-sentence is the only thing that can go wrong.

```
python scripts/doctor.py        # should end "The demo will run."
python prototype/app.py         # opens http://127.0.0.1:8000
```

Every figure below is what should appear on screen, and every step names the
test that pins it. If a figure differs, that test is failing too and the
engine (or the data) changed. Every bill, schedule, letter, household and
illustration in this script is **synthetic or invented**; the policies are real
parsed wordings.

## Running order

| Part | Steps | Time |
|---|---|---|
| The engine everything rests on | 0 to 5 ("After the bill") | 7 min |
| **The five capabilities, end to end** | | |
| 1. The advisor chatbot, with voice | A1 · Find a policy, A1 · Ask about a policy | 3 min |
| 2. The dicey-terms model | A3 · Terms to watch | 1 min |
| 3. The personal pre-hospital estimate | A2 · My policy, W2 · pre-authorisation, A2b · procedure picker | 3½ min |
| 4. The claim understander | A4 · My claim, A4b · ICU bill | 3½ min |
| 5. The appeal writer | A5 · Appeal | 2 min |
| The other screens | A6 · My policies, A7 · ULIP, V1 · Policy scores, W1 · Insurer scorecard, W4 · Porting, V0 · Before admission | 8 min |
| The prepared question | 6 | ½ min |

About 30 minutes in full. For an 8-minute slot do 0, 1, 4, A4 (to the four
figures) and 6.

Run the whole check before a demo (about a minute; the render checks need
`cd web && npm run build` first and Chrome):

```
python -m pytest tests/test_demo_smoke.py tests/test_demo_screens.py tests/test_demo_mypolicy.py tests/test_demo_product.py tests/test_demo_claim.py tests/test_demo_appeal.py tests/test_demo_portfolio.py tests/test_demo_ulip.py -q
```

---

# The engine everything rests on

## 0 · The opening line (30 seconds)

> A family is handed a hospital bill for ₹2,61,000. They have a ₹5,00,000
> policy. They expect to get most of it back. They get ₹1,48,275 — and the
> single biggest reason is a clause almost nobody has heard of.

Point at the banner: **Offline mode**. Say it plainly:

> Nothing here is calling a language model. Every rupee comes from deterministic
> code with the clause that authorised it.

**Pinned by** `tests/test_demo_smoke.py::test_server_starts_offline_with_no_keys`,
`::test_demo_script_figures_are_what_the_demo_returns` (HEADLINE E2).

---

## 1 · The room upgrade (2 minutes) — the heart of the demo

Already selected on load (**After the bill**, the default screen, or `#claim`).
Point at the four figures across the top:

| | |
|---|---|
| Billed | **₹2,61,000** |
| Deducted | **₹1,12,725** |
| Payable | **₹1,48,275** |
| Recovered | **57%** |

Now the waterfall. Walk down it, and land on the third row:

| Step | Amount | Clause |
|---|---|---|
| Non-payable items | −₹4,500 | IRDAI Annexure I |
| Room rent excess | −₹20,000 | CIS.5 |
| **Proportionate deduction** | **−₹71,750** | **4.3** |
| Co-pay (10%) | −₹16,475 | CIS.6 |

> The family took a room one category above what the policy allows. They were
> charged ₹10,000 a night against an entitlement of ₹5,000. They expect to argue
> about that ₹20,000 of extra room rent.
>
> **The room charge is not the problem. ₹71,750 is.** Because the room was above
> entitlement, clause 4.3 re-prices *every other line of the bill* — the
> surgeon, the theatre, the scans, the nursing — in the ratio of eligible rent
> to charged rent. Half. That is three and a half times the charge they thought
> they were arguing about.

Point at the clause chip `4.3` beside it:

> And it says which clause did it. That is the difference between an accusation
> and an explanation.

**Pinned by** `tests/test_demo_smoke.py::test_demo_script_figures_are_what_the_demo_returns` (the `room_upgrade` case),
`::test_step_1_the_proportionate_deduction_is_the_largest_and_dwarfs_the_room`,
and on the rendered page `::test_the_figures_reach_the_rendered_page`.

---

## 2 · The counterfactual (1 minute)

Click **Same bill, eligible room**.

| | |
|---|---|
| Billed | **₹2,41,000** |
| Payable | **₹2,12,850** |

> Identical treatment. Identical surgeon. The only difference is the room. The
> gap between these two screens is the entire argument for this product: that
> number was knowable *before* admission, and nobody told them.

Optionally go back to scenario 1 and set **Room cap** to `0.5`:

> Halve the entitlement and the proportionate deduction grows. You can see the
> clause working.

**Pinned by** `tests/test_demo_smoke.py::test_demo_script_figures_are_what_the_demo_returns` (the `within_entitlement` case).
The room-cap change is qualitative (no figure is read aloud).

---

## 3 · Repudiation (45 seconds)

Click **Pre-existing, inside the waiting period**.

> Nothing payable. Admitted 26 months in, against a 36-month waiting period for
> pre-existing conditions. The screen does not just say "rejected" — it names
> the ground and the clause, which is what a complaint to the ombudsman has to
> contain.

**Pinned by** `tests/test_demo_smoke.py::test_step_3_repudiation_names_its_ground`.

---

## 4 · The verification gate (2 minutes) — the strongest result

Back to **The room upgrade**. Scroll to the gate.

> This is the part I would defend in a viva. Independently of the engine, this
> proves bounds on what the payable *must* be, from the policy and the bill
> alone. It makes no model calls. It would run on a calculator.

**Drag the slider down to about −50%.** It turns red and lists the violation.

> A settlement of about ₹74,000 is caught immediately — it is below the least
> the policy can pay even with every deduction at its maximum.
>
> The earlier version of this gate only enforced upper bounds. A settlement that
> was too *low* satisfied every check it made: it caught **0 of 704**
> under-payments in our test. The two-sided version catches **704 of 704**, at
> no extra cost, with zero false alarms across 560 claims on seven seeds.

**Now drag it to +10%.** It stays green.

> And here is what it cannot do. The proven window on this claim is 24.7% of the
> bill wide, so a settlement 10% above the engine's answer is genuinely inside
> it and the gate cannot rule it out. The screen prints that width rather than
> showing a tick.
>
> A gate that proves "between zero and the bill" has proved nothing. We report
> the width so you can see when that is happening.

Return the slider to 100%.

**Pinned by** `tests/test_demo_smoke.py::test_step_4_the_gate_passes_the_engines_own_answer`,
`::test_step_4_dragging_the_slider_down_is_caught`,
`::test_step_4_plus_ten_percent_is_not_caught_and_the_width_explains_why`
(HEADLINE E3); 0 / 704 → 704 / 704 is HEADLINE G1 (`reports/03_verification.md`,
`tests/test_api_adjudicate.py`).

---

## 5 · The audit trail and the bill (1 minute)

Scroll to **Audit trail**:

> That is exactly what the engine returns. Not a rendering of it — the text
> itself. It is what a claimant would attach to a complaint.

Scroll to **The bill**. Point at the IRDAI status column:

> Gloves, admission charges, telephone, attendant, documentation — marked not
> payable against the IRDAI Annexure I list, matched from the description text.
> The caller cannot declare an item payable; the table decides.

Edit a line amount and watch everything recompute.

**Pinned by** `tests/test_demo_smoke.py::test_step_5_audit_trail_is_present_and_reconciles`,
`::test_step_5_the_non_payable_items_the_script_names_are_marked`.

---

# The five capabilities, end to end

## A1 · Find a policy: the advisor (2 minutes)

*Capability 1: the advisor chatbot, with voice.*

Open **Find a policy**. The notice at the top stays on screen: this compares
policies on your answers; it is not a recommendation by a licensed adviser,
and there is no commission. Type (or, with voice on, **Speak**):

`I am 38, my wife is 36 and we plan a baby. 5 lakh cover, hospital prices about 2x, room 6000 a day`

> The profile fills in under the chat: two members, ₹5,00,000, a room at
> ₹6,000 a day, twice the CGHS rate, a planned child. Each value says "from
> what you said: check it", and every one can be edited. The reply: 45 of the
> 110 standalone hospitalisation policies are listed and 65 are left out (64
> exclude maternity or make its waiting period too long; 1 does not offer a
> ₹5 lakh sum insured), and the household's basket of 4 likely claims (two
> hernia repairs, a normal and a caesarean delivery, priced from the CGHS 2020
> list) comes to bills of ₹2,04,614. The first policies tie at ₹0 out of
> pocket and are in name order, which the reply says.

Point at **1 of them meets every condition**: for the other 44, entry ages or
sum-insured options are not stated in the policies as we parsed them, so they
say "confirm on the insurer's page". Nothing unchecked is called eligible.

Change **Order by** to *Lowest premium* and click **Update the report**: the
same 45 policies, and every premium reads "not available", because no
insurer's printed premium table for these products is on file and the advisor
never invents one. Open a policy's details: each claim's deductions with their
clauses, the terms to watch, the porting dates from the current policy and
the insurer's scorecard, not ranked.

Offline, every reply is a template from the tools; with a model switched on,
the model only phrases the tools' results and the same check refuses any
figure they did not produce.

**Pinned by** `tests/test_demo_smoke.py::test_step_a1_advisor_reply_is_what_the_script_reads`
(the reply's figures, offline, `today` 2026-11-27) and the `advisor_fit` /
`assistant_turn*` contract tests; render check `::test_every_other_screen_renders_from_its_deep_link[advisor]`.
Evidence: `reports/A1_advisor.md` §2.

---

## A1 · Ask about a policy (1 minute)

Open **Ask about a policy** and click **Use the worked example** (Care Heart).
Click **What is the room rent limit?**

> "Room rent is covered up to 1% of the sum insured per day. Room category:
> Single Private Room." Under it is the clause: page 10 of the wording, in the
> policy's own words. Every figure in the answer came from the policy's parsed
> fields, and a check refuses any figure that did not.

Click **प्रतीक्षा अवधि कितनी है?**

> The same tools, answered in Hindi: 30 days initial and 24 months for
> pre-existing diseases. The two waiting periods we could not read are said to be
> unread, not absent, and the clauses that mention them are shown.

Click **Does it cover space travel?**

> When nothing in the policy matches, it says the policy does not say. It
> does not guess.

Under **What would I pay?**, leave ₹2,32,000 (the total bill, room included),
₹5,00,000, 4 days, ₹8,000 a day, and click **Work it out**:

> On a bill of ₹2,32,000 total, of which ₹32,000 room, the policy would pay
> ₹2,20,000 and you would pay ₹12,000: the engine's figure, with every
> deduction and its clause. The bill is the total: the room (4 days at ₹8,000)
> comes out of it and the rest is treatment. The sum insured is asked for,
> because a wording never states yours.

**Voice (only with `BIMA_MODE=online`, `SARVAM_API_KEY` and `BIMA_SPEND_LEDGER`
set; otherwise skip it).** Click **Speak**, say "मेरी पॉलिसी में रूम रेंट की
लिमिट कितनी है?", then click **Stop**.

> The words heard appear in the box, so you can see what the system understood,
> and they are answered like typed text. Speech goes to Sarvam through our
> server, and the key never reaches the browser. On 30 recorded questions from
> several speakers, the transcript led to the same answer as the typed question
> on **28 of 30** (Wilson 95% 0.79 to 0.98; English 14/15, Hindi 14/15), now
> that spelled-out numbers are read as digits; the two misses are mishearings
> (`reports/A1_voice.md`, HEADLINE N-A1 voice rows). A Whisper model adapted on
> synthetic speech of common questions reached 27 of 30 and is not shipped
> (`reports/A1_voice_adapt.md`).

Click **Listen** under the answer: it is read aloud in the answer's language.
With voice off, both buttons explain why and the text box works as before.

**Pinned by** `tests/test_demo_screens.py::test_a1_ask_the_three_questions`,
`::test_a1_ask_what_would_i_pay`; voice: `tests/test_api_voice.py` (fake Sarvam),
`tests/test_voice_ledger.py` (every call charged to the ledger first). The voice
figure is a measurement, not a test (`scripts/eval_a1_voice.py`).

---

## A3 · Terms to watch (1 minute)

*Capability 2: the dicey-terms model.*

Open **Terms to watch**, click **Use the worked example** (Star Net Plus).

> Three things. First, terms worse than most of the 110 standalone hospitalisation policies we
> have that state the same term: for this policy, none is in the worst
> quarter, and it says so rather than inventing a warning. Second, clauses a
> trained model thinks can be read against you. Two of us labelled 300
> clauses by hand, and on those labels no kind of flag reaches the precision
> we set, so every one is shown only as "possible", never as a finding.
> Third, what happens when
> such terms reach the Ombudsman: how often the policyholder won (on policy
> exclusions, 305 of 629 decided complaints), with an award excerpt that has
> the names removed.

Do not read a count from the model panel aloud: every wording flag is shown
as possible and none is supported (`reports/B6_dicey_terms.md`, HEADLINE
N-B6-8, N-B6-12).

**Pinned by** `tests/test_demo_screens.py::test_a3_star_net_plus_market_and_evidence`
(market comparison, evidence, every model flag provisional); `tests/test_api_terms.py`,
`tests/test_terms_market.py`. Evidence: `docs/TERM_FLAGS.md`, `reports/B6_dicey_terms.md`;
HEADLINE N-B6-3, N-B6-8, N-B6-12, N-C4-1.

---

## A2 · My policy: the estimate on your own policy (2 minutes)

*Capability 3: the personal pre-hospital estimate.*

Open **My policy** and click **Load the worked example**. Say what it is:

> An invented schedule and an invented hospital estimate, on a real policy
> wording from our library. Nothing is uploaded anywhere and nothing is saved.

Click **Show what was read**. Point at the page column:

> Sum insured ₹7,50,000, bonus ₹75,000, room limit ₹7,500 a day. Each value
> shows the page and the line it was read from, so you can check it.

Click **Read the lines**, then **These lines are right — use them**:

> The hospital's estimate adds up to its printed total of ₹1,49,000. If it did
> not, the screen would say by how much and stop. You confirm the lines before
> anything is calculated.

Click **Estimate on my policy**. Read the table:

> At your entitlement the bill is ₹1,53,500 and the policy pays ₹1,36,530. You
> pay ₹16,970: ₹1,800 of gloves the regulator's list disallows, and a 10% co-pay
> of ₹15,170 that is on your schedule.

Click the **One category up** row:

> Same operation, a room at ₹15,000 a day. The bill is ₹1,76,000 and the policy
> still pays ₹1,36,530. You pay ₹39,470, because ₹22,500 of room rent is above
> your limit. Each deduction names the clause or the schedule page.

Point at the waiting-period flag dated 15 April 2024:

> Every waiting period is checked against your own dates. You have been
> covered since 15 March 2024, so the 30-day wait for any illness was served
> on 15 April 2024, and the two-year wait for listed diseases, which includes
> hernia, on 15 March 2026. This admission is after both, so it is covered.
> Had you joined a year later, the same screen would say it is not.

Point at **What we assumed**: it says *Nothing*. Then clear the schedule box and
estimate again:

> Now it lists every value it had to assume and what each would change. It
> never fills one in quietly.

Cover left this year: ₹8,25,000 before, ₹6,88,470 after.

**Pinned by** `tests/test_demo_mypolicy.py` (every figure in this section;
`::test_every_figure_in_the_demo_script_section_is_one_of_these`), render check
`tests/test_demo_smoke.py::test_the_lead_product_screens_render_from_their_deep_links` (`mypolicy`).
Evidence: `reports/A2_personal_estimate.md` (30 / 30 synthetic users exact; HEADLINE E6).

## W2 · The pre-authorisation pack, on your policy (1 minute)

Straight after the A2 estimate above (hospital estimate confirmed), open
**Pre-authorisation pack**. It opens on **On my policy** and says it is using
the policy, schedule and admission from **My policy**. Enter **Room rate
offered** `12000`, **Room type** `Deluxe room`, **Name** `Rohan Mehta`, and
click **Build the pack on my policy**:

> The first flag: the room is ₹4,500 a day above your entitlement. On your own
> policy the bill is ₹1,67,000 and the policy should pay ₹1,36,530, so you pay
> ₹30,470: ₹13,500 of room excess, ₹1,800 of gloves and your 10% co-pay. Part C
> of the regulator's cashless form is filled from your policy, and everything
> else is left blank for the hospital. **Type the policy's terms** is still
> there for a policy that is not in the library.

**Pinned by** `tests/test_demo_product.py::test_the_pack_on_my_policy_figures`,
render check `tests/test_demo_smoke.py::test_the_lead_product_screens_render_from_their_deep_links` (`preauth`).
Evidence: `reports/LEAD_product.md` §1.

## A2b · No hospital estimate yet: pick the procedure (30 seconds)

Back on **My policy**, click **Load the worked example** again and do not
read the hospital's estimate. Under **Or a procedure from the published schedules** type `hernia`
and **Search**; pick **Femoral Hernia Repair**, ₹18,285, CGHS rate list (NABH)
2020. Leave the city at **Tier 1 city** and click **Estimate on my policy**:

> No quote from the hospital, so the cost is the government schedule's rate:
> ₹18,285, and the line above the table says which schedule and which year.
> At your entitlement the bill is ₹40,784 and the policy pays ₹36,705.60. The
> city multiplier is our assumption and the screen says so; hospitals are not
> bound by these rates, so change the cost if yours quoted more.

**Pinned by** `tests/test_demo_product.py::test_the_picked_procedure_figures`.
Evidence: `reports/LEAD_product.md` §2.

---

## A4 · My claim: from the bill to what you may be owed (3 minutes)

*Capability 4: the claim understander.*

Open **My claim** and click **Load the worked example**. Say what it is:

> An invented hospital bill and an invented insurer's letter, on a real policy
> wording, with a sum insured of ₹5,00,000. Nothing is saved.

Click **Read the bill**. Point at the green note and the editable table:

> Six lines, and they add up to the printed total of ₹1,68,500. If they did
> not, it would say by how much. These lines are a draft. I check them against
> the paper, correct anything, and only then press this.

Click **I have checked these lines against the bill**, then **Read the letter**
and **I have checked these against the letter**, then **Check my claim**.

Read the four figures across the top:

> The bill is ₹1,68,500. The policy should pay ₹1,40,000. The insurer paid
> ₹1,18,260. So ₹21,740 may be owed.

Point at the deductions table, row by row:

> Gloves, ₹500: consistent, they are on the regulator's non-payable list. Room
> rent, ₹10,000: consistent, the room was ₹12,500 a day against a limit of
> ₹10,000. The proportionate deduction is where it goes wrong: the policy
> supports ₹18,000 and the insurer took ₹23,600, so ₹5,600 is not supported.
> And a co-payment of ₹13,140, when neither the schedule nor the wording has a
> co-pay at all.

Point at the **unclear** row:

> "Reasonable and customary", ₹3,000. We do not call that wrong. It turns on
> the hospital's tariff, which we have not seen, and the screen names the
> document that would settle it.

Scroll to **Your bill, line by line** and point at the lab line:

> The lab charges are not scaled. This policy's own definition of associated
> medical expenses leaves out pharmacy, implants and diagnostics, as the
> regulator's 2020 norm asks, and the deduction row lists the heads it spared.

Click **Prepare my claim pack**:

> The regulator's own claim form, Part A, filled from what is known and left
> blank where it is not. It never guesses a policy number, and it never asks
> for bank details. A checklist, and a cover letter. No language model wrote
> any of it.

**Pinned by** `tests/test_demo_claim.py` (every figure in this section;
`::test_every_figure_in_the_demo_script_section_is_one_of_these`), render check
`tests/test_demo_smoke.py::test_the_lead_product_screens_render_from_their_deep_links` (`myclaim`).
Evidence: `reports/A4_claim_understander.md` (HEADLINE E5, E5-F1, N-A4-IMG).

## A4b · An ICU-only bill (30 seconds)

Click **Load the ICU example**, then **Read the bill**, **I have checked these
lines against the bill** and **Check my claim** (no insurer letter):

> Three days in ICU at ₹15,000 a day, read from the bill's own line. This
> policy limits ICU to 2% of the sum insured, ₹10,000 a day, so ₹15,000 of the
> ICU charge is above the limit: the bill is ₹94,300 and the policy should pay
> ₹79,300. A stay with both ward and ICU days is still checked on the ward days
> only, and the screen says why: no regulation we hold says how the two combine.

**Pinned by** `tests/test_demo_product.py::test_the_icu_bill_figures`.

## A5 · Appeal: from the claim to the Ombudsman (2 minutes)

*Capability 5: the appeal writer.*

Stay on **My claim** after **Check my claim**. In the red note ("2 deduction(s)
are not supported"), click **Write the appeal letter**.

> Nothing is typed again. The policy pays ₹1,40,000 on these terms; the insurer
> paid ₹1,18,260; the shortfall is ₹21,740. Two deductions are disputed: ₹5,600
> of the proportionate deduction, and a 10% co-pay this policy does not have.
> The ones the policy does support are conceded, not disputed.

Point at the line under "The facts in the letter":

> The claim number, CL/2026/118822, was read from the insurer's letter, and
> you confirmed it on the claim screen. If a letter has none, this says "not
> found" and gives you a box to type it; it is never made up.

Point at the right-hand panel:

> The Ombudsman's rules say: write to the insurer first. So step 1 is the
> letter to the grievance cell.

Click **2 · Insurance Ombudsman**. Enter **10/09/2026** as the date you wrote,
**They rejected it**, reply dated **25/09/2026**, then **Check and draft**:

> Now it says you can go to the Ombudsman, and file by 25 September 2027.
> Every rule is listed, met or not, with the source.

Click **Download as Word**:

> The same letter as a file. Every rupee, date and rule in it is checked
> against the fact sheet; if you edit it and add a figure that is not there,
> the download says so. When we let three AI models draft 450 of these, every
> letter that went out passed that check. But read by hand, 14 of 30 still had
> a wrong argument or a wrong fact the check could not see, so we added
> checks for the two faults that kept recurring, and the demo letter here is
> the template, not a model's.

At the end of the letter box, type a line in Hindi, for example
**कृपया इस शिकायत का उत्तर 15 दिनों में दें।**, then click **Download as PDF**
and open the file:

> The rupee sign and Hindi print in the PDF as typed: the fonts travel inside
> the file. The line under the buttons says which font was used.

Scroll down to **Model estimates: not a decision**:

> Three things the models say, kept apart from the letter; nothing in the
> letter changes with them. Past awards on room-rent proportionate deduction:
> 4 of 6 decided for the policyholder, a 30% to 90% range because six is
> few. The outcome model's estimate is 32%, and right below it, how fragile
> that is: tell it the year is 2026 and it says 26%; write the same words
> out eight times and it says 48%. That is why it is an estimate and not a
> decision. Under each offered Ombudsman decision, the entailment model says
> whether that award deals with your ground: here it reads all three as not
> about proportionate deduction, so they are not comparable, and it marks
> that it was trained on them.

**Pinned by** `tests/test_demo_appeal.py` (the three figures, the claim number,
the Hindi line in the PDF, the model estimates, the entailment readings);
`tests/test_demo_screens.py::test_a5_ombudsman_step_eligible_and_its_last_day`
(eligible, last day 25 September 2027); render check
`tests/test_demo_smoke.py::test_every_other_screen_renders_from_its_deep_link[appeal]`.
Evidence: `reports/A5_appeal.md` (HEADLINE N-A5-FL, N-A5-CN, N-A5-WIN, N-A5-ENT,
N-A5L-1, N-C7-1, N-C7-2, N-C7-3).

---

# The other screens

## A6 · My policies: the family's cover on one page (2 minutes)

Open **My policies**. Click **Load the synthetic example household**, then
**Check my policies**. Say first:

> The family, both schedules, the employer cover and the endowment are
> invented. The health policy's rules are a real wording from the library:
> Star Health Assure. Nothing is fetched from any account aggregator or ABHA:
> the user uploads or pastes their own schedules, and nothing is stored.

Point at **Gaps**:

> Suresh, 68, is on no policy. And the hernia cover for Rohan and Anita is
> still in its 24-month waiting period under the Star policy, until
> 15 March 2027 (clause Excl02).

Point at **Health: what you would pay**, at 1× the CGHS rate with an
₹8,000 room:

| | |
|---|---|
| Basket of likely claims, each once | **₹4,30,645** |
| You would pay | **₹1,87,373 to ₹2,26,373** |
| Of which Suresh, with no cover | ₹1,87,373 |
| Rohan | ₹0 to ₹21,000 |

> Why a range? Rohan has two policies. The IRDAI circular says you claim
> under one and that insurer settles the balance with the other "as per the
> policy conditions". It does not say how, so we show the least and the most
> you would get back. His hernia: a ₹42,974 bill; the Star policy alone
> leaves the ₹9,000 room excess (₹8,000 against its ₹5,000 limit, 3 days),
> and the employer cover could pay that balance.

Scroll to the table under it: at 2× and 3× the CGHS rate the household would
pay up to ₹3,49,745 and ₹4,73,120.

Point at **Life cover**. Say:

> The 8 is what this family typed: how many years of income they want
> covered. We set no default and cite no rule, because none is on file.
> Rohan's ₹1 crore term plan is 5.56 years of his income, ₹44,00,000 short of
> 8; Anita's endowment is 0.56 years.

Then **Renewals**: the term premium is due in **17 days** and the employer
cover ends in **22** (counted from the example's own date, 28 November 2026).
**Premiums**: ₹82,310 a year where known; the employer cover's premium is "not
stated", not guessed. End on the notice at the bottom: it is not a
recommendation by a licensed adviser and ranks nothing.

**Pinned by** `tests/test_demo_portfolio.py` (every figure),
`tests/test_demo_smoke.py::test_step_a6_my_policies_figures_through_the_server`,
`::test_the_my_policies_screen_renders_from_its_deep_link`. Evidence:
`reports/A6_my_policies.md` (HEADLINE N-A6-1, N-A6-2).

---

## A7 · ULIP and endowment true cost (2 minutes)

Open **ULIP / endowment true cost**. Click **Load the synthetic example**, then
**Read it**. Say first:

> This illustration is synthetic: we built it in IRDAI's prescribed layout,
> because no real filled-in illustration was available to us. The screen says
> so in a yellow band.

Tick **I have checked these figures**. Type **800000** as yearly income and
answer **yes** to "Were you told the returns were guaranteed?". Click **Work
out the true cost**.

| At 8% gross | |
|---|---|
| Paid in | **₹10,00,000** |
| Back at maturity (fund, year 15) | **₹18,11,875** |
| Your real return (IRR) | **5.70%** |
| Net yield printed on the illustration | 5.82% |

> IRDAI requires the net yield only at 8%, and by its own definition it leaves
> out mortality charges. Over the money actually paid and received, the return
> is 5.70%. At 4% it is 1.77%.

Point at **Term cover plus an index fund**:

> With no term quote typed in, it does not invent one. It says a term plan for
> ₹10,00,000 of cover would have to cost more than **₹9,729** a year for this
> policy to come out ahead at 8%, with a 1% fund expense ratio we state as an
> assumption.

Then the **Red flags**: **premium is 12.5% of income** (raised against a 10%
threshold labelled as judgement, with the IRDAI affordability clauses quoted
by page), and **told returns were guaranteed** (raised: the illustration shows
4% and 8% assumed rates; Schedule B clause 5 and the mis-selling definition
are quoted, and the award evidence is shown: the phrase appears 2.48 times as
often in mis-selling complaints as in other life complaints). **Life cover
against the regulatory minimum** says "not checked": the regulation that sets
it is not among the documents we hold.

Optional: type **10000** as the term premium and click again. The alternative
ends at **₹18,04,596**, ₹7,279 short of the policy (a typed example, not a
quote).

**Pinned by** `tests/test_demo_ulip.py` (every figure, IRRs checked against
Excel), render check `tests/test_demo_smoke.py::test_the_ulip_screen_renders_from_its_deep_link`.
Evidence: `reports/A7_ulip.md` (Evaluation table).

---

## V1 · Policy scores (1 minute)

Open **Policy scores**. Read the figures across the top, then sort by
**coverage**:

> Two scores, never merged: how clearly the wording is written, and how much
> it pays on the same standard set of claims. Of the 110 standalone
> hospitalisation policies, 78 never state the room-rent rule, so 32 get a
> coverage score and the other 78 get none, not a zero. And read the score
> cautiously: 32 policies share only 11 distinct scores.

Find **Care Plus** (Care Health, `CHIHLIP22047V012122`): coverage **71.6**.

> Until 16 November this read 80.0. The policy excludes maternity (IRDAI code
> Excl18), and the score now applies each policy's own exclusions, so the
> standard maternity claim pays nothing here.

The list shows 122 rows: the 110, plus add-ons labelled **rider** and three
narrow in-patient products and one package (owner decision L6); the eight
non-hospitalisation specs are not shown.

**Pinned by** `tests/test_demo_screens.py::test_v1_policy_scores_on_the_110`
(HEADLINE V1-7c); render check `tests/test_demo_smoke.py::test_every_other_screen_renders_from_its_deep_link[policies]`.
Evidence: `reports/L6_library_restated.md` §2, `reports/V1_exclusions_amendment.md`.

---

## W1 · Insurer scorecard (1 minute)

Open **Insurer scorecard**. It opens on the seven standalone health insurers,
alphabetical. Point at the band: only disputed claims reach the Ombudsman, so
this shows how disputes end, not how often claims are denied.

Point at **Aditya Birla Health**:

> From the insurer's own published return (NL-37, FY2024-25 year to date):
> 4.1% of health claims repudiated, 96,675 of 23,80,796, with the page and the
> link. Ombudsman awards for the complainant: 63.1%, 239 of 379.

Scroll to **Star Health**:

> 63.5% of its Ombudsman health awards went to the complainant, 2,029 of
> 3,195 (CIO annual report, page 57). In our own award corpus, 41 of 52
> decided health awards went to the policyholder. There is no repudiation
> figure: Star's site refused our crawler (robots.txt answered HTTP 403 on
> 27 November) and the October figures are held back for the owner to
> download by hand, so we show nothing rather than a number from elsewhere.

Point at **Not available**: claim rejection reasons are not collected
insurer-wise by IRDAI (Lok Sabha unstarred question 1146, 24 July 2026), and
the screen cites the answer.

**Pinned by** `tests/test_demo_screens.py::test_w1_the_screen_opens_on_seven_standalone_health_insurers`,
`::test_w1_star_health_figures`, `::test_w1_aditya_birla_health_repudiation`;
`tests/test_api_scorecard.py`. Evidence: `reports/W1_scorecard.md` (HEADLINE
W1-1b, W1-2b, W1-3).

---

## W4 · Switching and porting (1 minute)

Open **Switching and porting**. It opens on **Care Heart** (the policy you
hold) and **Care Plus** (the one you are considering), 30 months of cover,
₹5,00,000 on both, renewal 31 December 2026.

> When to apply: the policy's own clause, page 25, says at least 30 and not
> more than 60 days before renewal, so the window is 1 November to 1 December
> 2026. On the new policy the 36-month pre-existing-disease wait (Excl01,
> page 17) has 30 months served and 6 left. The 24-month list and the 30-day
> wait are served. Raise the sum insured and the wait starts again on the
> increase: the clause on page 17 says so.

Point at the disclaimer: this compares wording and coverage; it does not
recommend a policy, rank, or show prices.

**Pinned by** `tests/test_demo_screens.py::test_w4_porting_care_heart_to_care_plus`
(with `today` pinned; the screen's "days until it closes" moves with the
date, so it is not read aloud); `tests/test_api_porting.py`. Evidence:
`reports/W4_porting.md` (HEADLINE W4-1b, W4-2).

---

## V0 · Before admission: a typed-in policy (1 minute)

Open **Before admission**. It opens on a ₹1,50,000 procedure, 4 nights, a
₹5,00,000 policy with a 1% room cap (₹5,000 a day) and a 10% co-pay:

> At your entitlement the bill is ₹1,70,000 and you pay ₹17,000, the co-pay.
> One category up, a ₹10,000 room: the bill is ₹1,90,000 and you pay
> ₹78,175. Taking that room costs you ₹61,175 extra, not ₹20,000 of extra room
> rent, because the proportionate deduction under clause 4.3 takes ₹45,750
> from the rest of the bill. The same clause as step 1, before admission.

**Pinned by** `tests/test_demo_screens.py::test_v0_before_admission_figures`,
render check `tests/test_demo_smoke.py::test_every_other_screen_renders_from_its_deep_link[estimate]`.
Evidence: `reports/V0_pre_admission_estimate.md`.

---

## 6 · The prepared question (30 seconds)

**"What if the language model gets it wrong?"**

> It cannot, on anything that matters, because no language model produces any
> number you have seen. The settlement, the deductions, the eligibility and the
> interval are deterministic code. A model's only job here is to phrase an
> explanation, and the demo is running with that switched off entirely.
>
> And when a model *does* propose a settlement — which is the experiment behind
> this — the gate checks it. That is where 0 of 704 became 704 of 704.

---

## If something goes wrong

| | |
|---|---|
| Page will not load | Check the terminal is still running. Restart: `python prototype/app.py` |
| Port busy | `python prototype/app.py 8080`, then open `127.0.0.1:8080` |
| Figures look wrong | `python scripts/doctor.py` — it checks the demo claim end to end |
| Browser shows a stale page | Ctrl+Shift+R |
| Voice buttons say voice is off | Expected offline. Online it needs `SARVAM_API_KEY` and `BIMA_SPEND_LEDGER` in `.env` |

**Fallback:** if the server will not start at all, `web/fixtures/` holds the
recorded responses and `prototype/index.html` opens as a single file. You lose
interactivity, not the figures.
