# B3 / C3: engine v. two people working by hand

40 synthetic test claims (kit seed 20261114). Agreement = within Rs 1 of the engine. Synthetic bills only.

Provenance (owner's statement, 26 Nov 2026, lead prompt L2): "Amey (co-author) did his C3 and C4 annotations himself, while logged in to my (Daksh's) claude.ai account. There is no issue with this. All annotation, mine and Amey's, was done manually and then uploaded through a script." Source: the record page "Bima Sahayak Hand Checks" (artifact 4pT9833wD9sJ1ZycruZdGJ) exports in `tools/handcalc/`; see `tools/AMEY_EXPORT_NOTE.md`.

| Checker | Answered | Agree with engine (frozen key), all | Wilson 95% | Without the 4 ambulance-rule claims | Wilson 95% | Minutes |
|---|---|---|---|---|---|---|
| Daksh | 40 | 40 / 40 | [0.9124, 1.0] | 36 / 36 | [0.9036, 1.0] | not recorded |
| Amey | 40 | 40 / 40 | [0.9124, 1.0] | 36 / 36 | [0.9036, 1.0] | not recorded |

The two agree with each other (within Rs 1) on **40 of 40** (Wilson 95% [0.9124, 1.0]); on repudiated or not, 40 of 40.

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

Both figures agree with the engine on these; a note records a reading the sheet left to judgement. Listed for the two people to confirm together.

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
