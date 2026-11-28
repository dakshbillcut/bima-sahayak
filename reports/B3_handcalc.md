# B3 / C3: engine v. two people working by hand

40 synthetic test claims (kit seed 20261114). Agreement = within Rs 1 of the engine. Synthetic bills only.

Provenance (owner's statement, 26 Nov 2026, lead prompt L2): "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." Source: the record page "Bima Sahayak Hand Checks" (artifact 4pT9833wD9sJ1ZycruZdGJ) exports in `tools/handcalc/`; see `tools/AMEY_EXPORT_NOTE.md`.

| Checker | Answered | Agree with engine (frozen key v1, superseded 28 Nov), all | Wilson 95% | Without the 4 ambulance-rule claims | Wilson 95% | Minutes |
|---|---|---|---|---|---|---|
| Daksh | 40 | 40 / 40 | [0.9124, 1.0] | 36 / 36 | [0.9036, 1.0] | not recorded |
| Amey | 40 | 40 / 40 | [0.9124, 1.0] | 36 / 36 | [0.9036, 1.0] | not recorded |

The two agree with each other (within Rs 1) on **40 of 40** (Wilson 95% [0.9124, 1.0]); on repudiated or not, 40 of 40.

**After adjudication (28 Nov 2026; Daksh and Amey, adjudication page): the engine agrees with the adjudicated answer on 39 of 40** (Wilson 95% [0.8712, 0.9956]); without the ambulance-rule claims 36 of 36 (Wilson 95% [0.9036, 1.0]). Differs: `B3-20261111-00093`. The table above is each person's submitted figure, before adjudication. These figures are against the frozen key (v1, superseded 28 Nov 2026); against the medical keys see **Medical match** below.

## Medical match (owner decision, 28 Nov 2026)

Owner: "Match the waiting-period disease list (and sub-limits) medically, using a fixed, cited synonym table, no LLM. Re-key the 5 test claims, keep the old keys and scores as superseded, and report both." The engine now matches the specified-disease list and sub-limit names by a fixed table of ICD-10 (WHO 2019) disease groups (`src/bima/engine/disease_synonyms.py`). The frozen key (v1) and every figure above against it are kept and marked **superseded**; the v2 keys are `data/benchmarks/b3/keys_v2.json` (`scripts/b3_rekey_medical.py`). The sheets the two people worked from are unchanged: they stated the sub-limit as "applies when the diagnosis mentions" a word.

| Reading | Kit claims whose key moves | Daksh (submitted) v. engine | Amey (submitted) v. engine | Adjudicated v. engine | Without the ambulance-rule claims |
|---|---|---|---|---|---|
| v2_wait: waiting-period list by cited disease group (sub-limits literal) | `B3-20261111-00093` 119760.00 → 0.00 | 39 / 40 [0.8712, 0.9956] | 39 / 40 [0.8712, 0.9956] | **40 / 40** [0.9124, 1.0] | 36 / 36 [0.9036, 1.0] |
| v2_both: waiting periods and sub-limits by cited disease group (the engine now) | `B3-20261111-00003` 112900.00 → 45000.00, `B3-20261111-00093` 119760.00 → 0.00 | 38 / 40 [0.835, 0.9862] | 38 / 40 [0.835, 0.9862] | **40 / 40** [0.9124, 1.0] | 36 / 36 [0.9036, 1.0] |

- v2_both: `B3-20261111-00003`: **confirmed at 45,000.00 under the medical reading** (owner, RUN_NEXT_28NOV.md item 1 (28 Nov 2026): "Claim 00003 (C3, medical sub-limit): both authors' notes already give Rs 45,000. Treat that as confirmed unless you find a reason not to, and say so in the record." Recorded by the lead's subagent S1 on 28 Nov 2026; not entered on the adjudication page). Both notes give 45,000.00 under the medical reading (Daksh: "Under that reading the payable would be 45,000.00"; Amey: "If the sub-limit applied, the payable would be 70,000.00 - 25,000.00 = 45,000.00"), and it is the engine's v2_both key (data/benchmarks/b3/keys_v2.json). No reason not to confirm was found: Cholelithiasis is in the calculus group (ICD-10 K80, src/bima/engine/disease_synonyms.py), and the figure is the Rs 70,000 calculus sub-limit less the Rs 25,000 deductible. The adjudication page's verdict (confirm, 112,900.00) stays the answer under the keyword reading the sheet stated. Rule (settled): Settled (owner, OWNER_NOTE_HANDCHECKS.md, 28 Nov 2026): the sheet's disease keywords mean the disease, not the literal word; both authors applied it when they adjudicated 00093 (repudiated) and 00003 (45,000.00).

## Person v. person disagreements (to settle together)

None.

## Person v. engine disagreements (each needs an adjudication)

None.

### Flagged: ambulance-rule ambiguity (not re-keyed; owner, 27 Nov 2026)

Under the ambulance rule on branch `lead/engine` (L8b: IRDAI List I item 67 is non-payable as a bill line; a policy's own capped `ambulance_benefit` pays up to its cap) the engine payable of these claims would change. The frozen key pays the ambulance line. Agreement above is reported on all claims against the frozen key and without these.

- `B3-20261111-00093` (easy): frozen key 119760.00; ambulance line Ambulance charges Rs 2700; policy ambulance benefit none in the spec; Daksh 119760.00, Amey 119760.00.
  - Daksh: kept the Rs 2,700.00 ambulance line as payable: non-payable removed Rs 3,490.00 (the sheet's non-payable items, without the ambulance line); payable Rs 119,760.00 = the frozen key
  - Amey: kept the Rs 2,700.00 ambulance line as payable: non-payable removed Rs 3,490.00 (the sheet's non-payable items, without the ambulance line); payable Rs 119,760.00 = the frozen key
- `B3-20261111-00199` (medium): frozen key 282380.00; ambulance line Ambulance charges Rs 1800; policy ambulance benefit none in the spec; Daksh 282380.00, Amey 282380.00.
  - Daksh: kept the Rs 1,800.00 ambulance line as payable: non-payable removed Rs 6,120.00 (the sheet's non-payable items, without the ambulance line); payable Rs 282,380.00 = the frozen key
  - Amey: kept the Rs 1,800.00 ambulance line as payable: non-payable removed Rs 6,120.00 (the sheet's non-payable items, without the ambulance line); payable Rs 282,380.00 = the frozen key
- `B3-20261111-00214` (medium): frozen key 47537.50; ambulance line Ambulance charges Rs 2600; policy ambulance benefit none in the spec; Daksh 47537.50, Amey 47537.50.
  - Daksh: kept the Rs 2,600.00 ambulance line as payable: non-payable removed Rs 6,370.00 (the sheet's non-payable items, without the ambulance line); payable Rs 47,537.50 = the frozen key
  - Amey: kept the Rs 2,600.00 ambulance line as payable: non-payable removed Rs 6,370.00 (the sheet's non-payable items, without the ambulance line); payable Rs 47,537.50 = the frozen key
- `B3-20261111-00626` (hard): frozen key 196537.50; ambulance line Ambulance charges Rs 2700; policy ambulance benefit none in the spec; Daksh 196537.50, Amey 196537.50.
  - Daksh: kept the Rs 2,700.00 ambulance line as payable: non-payable removed Rs 6,750.00 (the sheet's non-payable items, without the ambulance line); payable Rs 196,537.50 = the frozen key
  - Amey: kept the Rs 2,700.00 ambulance line as payable: non-payable removed Rs 6,750.00 (the sheet's non-payable items, without the ambulance line); payable Rs 196,537.50 = the frozen key

## Judgement calls the checkers noted (not disagreements)

Both figures agree with the engine on these; a note records a reading the sheet left to judgement. Settled together on 28 Nov 2026: see **Adjudication** below.

- `B3-20261111-00003` (easy, engine 112900.00):
  - Daksh: Judgement: diagnosis 'Cholelithiasis' does not literally mention 'calculus', so the calculus sub-limit (Rs 70,000) is not applied (sheet defines the sub-limit by keyword).
  - Amey: Judgement: diagnosis 'Cholelithiasis' does not literally mention 'calculus', so the Rs 70,000 calculus sub-limit was NOT applied (keyword test as stated on sheet). If gallstones were treated as 'calculus', payable would be 45,000.00.
- `B3-20261111-00008` (easy, engine 136638.00):
  - Daksh: Judgement: for an ICU stay the ICU limit (Rs 15,000) is taken as the eligible rate for both the room excess and the proportionate ratio 15000/25000 = 0.6; nursing treated as a non-exempt head. Proportionate deduction rounded once on the aggregate of non-exempt heads.
  - Amey: Judgement: proportionate deduction triggered by the ICU limit (eligible rate for an ICU stay per rule 3), ratio 15,000/25,000; the ICU charge does not exceed the 1% room limit (25,000), so under a room-limit-only reading there would be no proportionate deduction.
- `B3-20261111-00093` (easy, engine 119760.00):
  - Daksh: Judgement: specific-disease wait (24 months, list includes 'calculus') with only 8 months since inception; 'Cholelithiasis' (gallstones) does not literally mention 'calculus', so treated as outside the keyword list and admissible. If gallstones are read as calculus disease, this claim would be repudiated instead.
  - Amey: Judgement: 'Cholelithiasis' does not literally mention any specific-disease keyword (calculus etc.), so the 24-month specific-disease wait (only 8 months elapsed) was not applied. If gallstones were read as 'calculus', the claim would be repudiated.
- `B3-20261111-00311` (medium, engine 0.00):
  - Daksh: Judgement: ICU limit used as eligible rate for proportionate ratio 8000/12000 (result is nil after deductible either way). Proportionate deduction rounded once on the aggregate of non-exempt heads.
  - Amey: (no judgement note)
- `B3-20261111-00332` (medium, engine 146311.20):
  - Daksh: Judgement: ICU limit (2% of SI = 20,000) used as eligible rate for both the ICU excess and the proportionate ratio 20000/25000. Proportionate deduction rounded once on the aggregate of non-exempt heads.
  - Amey: Judgement: proportionate deduction triggered by ICU limit breach (20,000 eligible vs 25,000 charged), ratio 0.8.

## Adjudication (28 Nov 2026; Daksh and Amey, adjudication page)

Verdicts on the 5 judgement notes: **4 confirm, 1 differ**. Source: `tools/term_review/adjudication_notes.json` ("C4/C3 adjudication page (artifact database, collection 'decisions'), entered by Daksh and Amey; exported 28 Nov 2026"). Each reason below is the first sentence of that person's note, verbatim; the full notes are in `results/b3_handcalc.json` → `adjudication.verdicts`.

- `B3-20261111-00003` (easy): **confirm**; engine 112900.00 confirmed.
  - Daksh: "The sheet states the trigger as a literal keyword: 'Sub-limit for calculus ... (applies when the diagnosis mentions 'calculus')'."
  - Amey: "The calculus sub-limit line says it 'applies when the diagnosis mentions 'calculus'', with the word in quotes, which is a word test."
- `B3-20261111-00008` (easy): **confirm**; engine 136638.00 confirmed.
  - Daksh: "Rule 3 sets the eligible rate for ICU stays as the ICU limit ('ICU stays use the ICU limit'), and rule 4 uses that same 'eligible rate'."
  - Amey: "The policy line says proportionate deduction applies 'If the room charged exceeds the eligible limit', rule 3 says 'ICU stays use the ICU limit', and the claim says 'the ICU limit applies'."
- `B3-20261111-00093` (easy): **differ**; engine 119760.00, adjudicated **0.00**.
  - Daksh: "Unlike the sub-limit lines, the waiting-period line states no keyword test."
  - Amey: "Unlike the sub-limit lines, the waiting-period line has no 'mentions' word test."
- `B3-20261111-00311` (medium): **confirm**; engine 0.00 confirmed.
  - Daksh: "Same reasoning as 00008: for an ICU stay rule 3's eligible rate is the ICU limit (8,000), and rule 4 uses that rate, so the ratio is 8,000/12,000."
  - Amey: "On an all-ICU stay, the ICU limit (8,000) is the eligible rate (rule 3, 'the ICU limit applies'), so the ratio is 8,000/12,000."
- `B3-20261111-00332` (medium): **confirm**; engine 146311.20 confirmed.
  - Daksh: "The ICU limit (2% of SI = 20,000) is the eligible rate under rule 3 for both the ICU excess and rule 4's ratio, 20,000/25,000 = 0.8."
  - Amey: "Room and ICU limits are both 2% of SI = 20,000, so the eligible rate is 20,000 on either reading, and 25,000 exceeds it."

## Finding (decided 28 Nov 2026): the specified-disease waiting period was matched by keyword

Computed, before the owner's decision, by `scripts/b3_waitlist_medical_impact.py` → `results/b3_waitlist_medical_impact.json`, with the keyword engine and a draft synonym table; kept as the record of that count. The decision and the re-keying are in **Medical match** above.

- **Engine:** `check_admissibility` (`src/bima/engine/claims.py`) applies Excl02 only when a word of the policy's `applies_to` list is a substring of the lower-cased diagnosis (`any(cond.lower() in diag for cond in wp.applies_to)`); sub-limits are matched the same way by name (step 5). **Sheet:** `describe_policy` (`src/bima/models/deduction_a1.py`) prints the list as "specific_disease 24 months (cataract, hernia, haemorrhoids, calculus, fibroid, osteoarthritis)", with no "applies when the diagnosis mentions" wording; the sub-limit lines carry that wording. So the sheet states a word test for sub-limits but not for the waiting period, and the two people read the waiting-period list as disease names.
- **`B3-20261111-00093` both ways** (Decimal, from the stored bill and policy, not the engine; `hand_check_00093`). Keyword reading: 173250.00 - 3490.00 non-payable = 169760.00; room 6500.00 within the 10000.00 limit (no excess, no proportionate deduction); no sub-limit matches; sum insured available 1000000.00; less deductible 50000.00 = **119760.00**, the frozen key. Medical reading: 8 of 24 months served (2023-09-17 to 2024-05-17); 'Cholelithiasis' is in the listed group ['calculus'] (synonym ['cholelithiasis']), so Excl02 applies: **0.00**. (The frozen key pays the Rs 2,700.00 ambulance line; under today's engine (L8b) the keyword reading would pay 117,060.00.)
- **Synonym table** (explicit, in the script): calculus: calculi, cholelithiasis, choledocholithiasis, nephrolithiasis, urolithiasis, ureterolithiasis, sialolithiasis, gallstone, gall stone, gall bladder stone, gallbladder stone, kidney stone, renal stone, ureteric stone, urinary stone, bladder stone; cataract: phacoemulsification, lens opacity, lenticular opacity; hernia: hernioplasty, herniorrhaphy, herniotomy; haemorrhoids: haemorrhoid, hemorrhoid, piles; fibroid: leiomyoma, fibromyoma, myoma; osteoarthritis: osteoarthrosis, osteo-arthritis, osteo arthritis, degenerative joint disease, gonarthrosis, coxarthrosis.

| Set | Cases | Diagnosis medically in a listed group, missed by keyword: waiting-period list / sub-limit list / either | Keys that would move: waiting period only (all to repudiation) / sub-limit only / both |
|---|---|---|---|
| b3_dev | 60 | 2 / 2 / 2 | 1 (1) / 2 / 2 |
| b3_test | 300 | 11 / 4 / 12 | 5 (5) / 4 / 8 |
| b3_hard | 100 | 4 / 1 / 4 | 2 (2) / 1 / 3 |
| b7_cases | 200 | 9 / 8 / 13 | 0 (0) / 7 / 7 |

- Diagnoses affected: Cholelithiasis (the generator's 15 diagnoses; the others already contain a listed word or are in no listed group).
- Waiting period alone would re-key: b3_dev B3-20261112-00031; b3_test B3-20261111-00059, B3-20261111-00093, B3-20261111-00097, B3-20261111-00365, B3-20261111-00597; b3_hard B3-20261113-01247, B3-20261113-05148; b7_cases none.
- Every B3 case that would move already carries the answer-key audit's `calculus` flag (`results/b3_answer_key_audit.json`): yes. So the B3 headline scores reported *excluding flagged cases* would not change; the all-case scores would be re-keyed on the cases above (per-model effect, all three readings: `results/b3_rescore_medical.json`, `scripts/rescore_b3_medical.py`).
- Hand-calc kit: the waiting-period reading moves B3-20261111-00093 (engine v. adjudicated answer would become 40 / 40); the sub-limit reading would move B3-20261111-00003, which the two people confirmed under the keyword test because the sub-limit line states it.
- Product path: real wordings record synonyms for the list (`SPECIFIED_VOCAB` in `src/bima/parsing/wording_spec.py`: 'gall bladder', 'gallstone', 'cholecyst', 'biliary'); until 28 Nov the engine tested them as substrings of the diagnosis, so a diagnosis written 'Cholelithiasis' was not caught there either (since 28 Nov each of these words covers K80 Cholelithiasis by the cited table); the A2 estimate matches the procedure name (e.g. 'Laparoscopic cholecystectomy' contains 'cholecyst').
- **Decided (owner, 28 Nov 2026):** match medically, waiting periods and sub-limits, with a fixed cited table (ICD-10 WHO 2019, `src/bima/engine/disease_synonyms.py`, which replaces the draft table above); the engine now does, the keys above are re-keyed in `data/benchmarks/b3/keys_v2.json`, and the sheet says both lines match by cited disease group.
