# A5: the appeal writer, finished

Plan: `AGENT_A_PROMPT_NOV.md` A5; owner's instructions of 16 Nov, section 3.1.
Design of the evaluation: `reports/A5_design.md` (fixed before any paid call,
two dated amendments). Code: `src/bima/appeal/` (`export.py` new; `factsheet.py`,
`letters.py`, `factlock.py` changed), `src/bima/api/appeal.py`,
`web/src/features/appeal/`. Tests: `tests/test_appeal_*.py`,
`tests/test_api_claim_appeal.py`.

Everything evaluated here is **synthetic**: the bills, the people and the
insurers' settlement letters. The policies are real wordings as parsed.

## 1. What a user can now do

1. **My claim → Appeal, typed once.** On "My claim", when the audit finds a
   deduction the policy does not support, **Write the appeal letter** hands the
   confirmed request to the Appeal screen (in memory; nothing stored).
   `POST /api/claim/appeal` builds the fact sheet from that audit: the amount
   payable is the engine's on the user's own policy, the amount paid is the
   settlement letter's, and the disputed deductions are exactly A4's
   `not_supported` items.
2. **Step 1, the insurer; step 2, the Ombudsman,** in the order rule 14(3)(a)
   requires. Step 2 asks for the date the user wrote, the reply, and its date.
   The eligibility result is shown in plain words ("You can take this to the
   Insurance Ombudsman now", "First write to your insurer's grievance cell")
   with every rule, met or not, and its source and retrieval date.
3. **Letter, facts and eligibility side by side.** The letter is editable;
   the fact sheet shows billed, payable, paid, shortfall, the disputed
   deductions (with A4's reason for each) and the conceded ones.
4. **Word and PDF.** `POST /api/appeal/export`. Both written with the standard
   library (the demo installs one package and runs offline; `python-docx` and
   `fpdf2` were the candidates, rejected for that reason, recorded in
   `export.py`). The PDF uses built-in Courier: no ₹ (printed "Rs") and no
   Devanagari; the response says when to use the Word file. An edited letter
   is exported as written and re-checked by the fact lock; its findings come
   back with the file.
5. **Precedents, offered and never inserted.** See section 3.

Checked in a browser against the live offline server: the worked example goes
bill → confirm → letter → confirm → audit → **Write the appeal letter** →
Appeal; step 2 with a rejection dated 25 Sep 2026 reports "eligible, file by
2027-09-25".

## 2. Defects found and fixed on the way

| Defect | Effect | Fix |
|---|---|---|
| The fact sheet stored the **engine's own** deductions as "disputed" | Both letters disputed exactly what the policy allows, in a letter whose payable already took them off | Engine deductions are `deductions_supported` (conceded); `deductions_disputed` holds the insurer's unsupported ones (`8d79aa6`) |
| The V2 demo request sent `room_rate_charged`; the API reads `room_charged_per_day` | The demo letter showed no deduction, payable = gross | Field corrected; the demo letter now shows Rs 48,000 room excess and Rs 53,333.28 proportionate (`3866478`) |
| The regeneration prompt did not include the fact sheet | Each call is single-turn: the model was asked to correct figures against a sheet it could not see | Sheet, eligibility and the closing line are sent again (`3b34e10`) |
| Fact lock: "the clause **that** ..." read as clause "that" | Model prose failed the lock; V2 characterised it on templates only, which never write that | A clause id needs a digit or an underscore (`9b5ecaa`) |
| The sheet's own note printed a figure not on the allow-list | A model repeating the sheet failed | The figure is allowed, labelled (`9b5ecaa`) |
| On the claim path **the template failed its own lock** ("no clause allowing ...") | Invisible: templates are never re-checked when served | Fixed by the clause rule; a test checks template text; all 100 claim-path templates checked: 0 fail (`9b5ecaa`) |
| The claim path's letter said "claim bill" | The internal id leaked | "[claim number]" blank (`cc5aed2`) |

V2's characterisation of the lock was re-run after the lock changed and is
unchanged: **0 false positives on 214 template letters**; recall per injected
fault unchanged (transposed amount 104/107, shifted date 104/107, every other
type 100%).

## 3. Precedents: how they are retrieved (plan step 3)

**Retrieved** by the offline BM25 index over the 1,356 health awards
(`models/bm25`, Track B's B1 artefact), queried with the disputed deductions'
labels and reasons and the diagnosis; top 25 hits; **kept only if decided for
the policyholder (`outcome == "allowed"`) and carrying a case number**; at
most three offered. **Not** B1's dense retriever: it is not among the offline
models, and the demo must run without a GPU.

**Offered, not cited.** B1 measured BM25's relevance on this corpus as weak
(nDCG@10 about 0.35), and on the worked example the top suggestions are
exclusion and waiting-period awards for a proportionate-deduction dispute. A
letter citing an unread award as "comparable" could mislead the person sending
it. So the Appeal screen lists them with their grounds, centre, year and
source page, and the letter cites only those the user ticks
(`precedent_suggestions` in the response; `precedents` in the request). An
award without a real case number is never cited (the fact sheet drops it and
says so).

Award text is not shown on this screen. Where award text is shown (the A3
"Terms to watch" view), it is redacted, names removed (owner's decision).
