# RAW: examiner finding A2 (health awards and the engine)

*Superseded in part, 28 Nov 2026, by `OWNER_NOTE_HANDCHECKS.md`:* the owner decided (28 Nov, `OWNER_ANSWERS_28NOV.md` §1) that the 80-award classification is reported as single-annotator; the second-reader item below is closed, not open.

Agent RAW, branch `lead/rawards` (worktree `Desktop\bima-lead-rawards`, from `e6e86f6`). No paid call, no model as
checker, no GPU. Full report: `reports/A2_awards_engine_check.md`.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| A2 | RUN + CHANGE | Pre-specified design committed before reading; seeded sample of 80 health awards (30 corpus-wide, 50 deduction-mention, the last 30 drawn by the design's extension rule); every award read and classified with verbatim quotes checked by script; engine run on every reconstructible award; paper text added to Sections 3, 7.2, 8 and 9 | `reports/review/A2_design.md` (`6797435`), `results/a2_award_sample.json` (`b917c9a`, `40236ae`), `data/manual/a2_awards/extraction.json`, `results/a2_awards_engine_check.json` (`bafc32f`), `reports/A2_awards_engine_check.md` | done |
| Viva Q2 | DEFEND (with new evidence) | Answer below: 11 of 80 reconstructible; engine = insurer 5 of 11, = Ombudsman 5 of 11 | `results/a2_awards_engine_check.json` | done |

## Paper edits

**A2 · report page 10, section 3**

OLD: The experiments in this report mainly measure the first, give limited evidence about the second, and none about the third.

NEW: The experiments in this report mainly measure the first and give limited evidence about the second. The only evidence on the third is a small check against real Ombudsman awards (Section 7.2), which few awards permit.

**A2 · report page 18, section 7.2 (new paragraph at the end of the section)**

OLD: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.

NEW: Low effort did not switch thinking off for Opus 5.5 or Haiku 5.5, so exact inference settings must be reported with any such comparison.

Because these reference answers come from the engine, we also ran it on real health Ombudsman awards. A seeded random sample of 80 awards, drawn under a pre-specified analysis plan committed before any award was read, was read by hand: 30 from all 3,254 health awards and 50 from the 581 whose text mentions a deduction. Only 11 stated enough to recompute the disputed deduction: 1 of the 30 corpus-wide awards (3.3% [0.6, 16.7]) and 10 of the 50 deduction awards (20.0% [11.2, 33.0]). Of the rest, 17 turned on a question of fact or medical judgement, 19 gave amounts without the rule, rates or bill heads, 13 rested on a rule the engine does not encode, chiefly reasonable and customary charges, 10 were procedural, settled or closed, 8 were corpus records that merge several awards, and 2 allowed only a waiting-period check. On the 11, the engine agreed within Rs 1 with the insurer's figure in 5 (45.5% [21.3, 72.0]) and with the Ombudsman's figure in 5 (45.5% [21.3, 72.0]); the insurer and the Ombudsman agreed in 4. The disagreements came from inputs the awards do not state, Ombudsman discretion such as ex gratia payments, engine rules that differ from the clause as applied, a later policy version in the library, and gaps in the non-payable item matcher. No award states a policy UIN, and 67 of the 80 concern public-sector Mediclaim versions that are not in the library. The awards therefore cannot serve as a reference set for the engine.

**A2 · report page 21, section 8**

OLD: The synthetic reference comes from the same rule framework as the engine, so we test implementation agreement and not agreement with an insurer; the 40-claim hand check is only a small step away from that circularity.

NEW: The synthetic reference comes from the same rule framework as the engine, so we test implementation agreement and not agreement with an insurer; the 40-claim hand check is only a small step away from that circularity. Real awards do not remove it: in a sample of 80 health awards only 11 allowed the disputed deduction to be recomputed, and on those the engine matched the insurer in 5 and the Ombudsman in 5 (Section 7.2).

(If the agent owning A1/A3 rewrites the first sentence, append the second sentence to its version.)

**A2 · report page 21, section 9, item 1**

OLD: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available.

NEW: 1. The claims are synthetic, come from one generator, and are scored against an engine-defined reference rather than real insurer decisions. No real policy schedule or hospital bill was available. Ombudsman awards do not fill this gap: in a sample of 80 health awards, 11 stated enough to recompute one disputed deduction, none stated a policy UIN, and 67 concerned public-sector Mediclaim versions not in the library.

## New evidence

| Path | Provenance | Cost USD |
|---|---|---|
| `results/a2_award_sample.json` | `scripts/a2_draw_award_sample.py`, seed 20261128 (S1), 20261129 (S2), 20261130 (S3); commit `67974352892b` for S1/S2, re-run with `--extend` at `b917c9a`, committed as `40236ae` (S1/S2 IDs unchanged); inputs awards.jsonl `ec1a909cc828aad9`, awards_recent.jsonl `a305f9ac4b954fda` | 0 |
| `results/a2_awards_engine_check.json` | `scripts/a2_awards_engine_check.py`, seed 20261128, commit `8ef35161bb65` (worktree dirty only from untracked files not touched by this run); inputs awards.jsonl `ec1a909cc828aad9`, awards_recent.jsonl `a305f9ac4b954fda`, sample `cbc0ca0765c48c3f`, reading `b948566b18544fe0`, FHO spec `4fb61cd017c6b668` | 0 |
| `data/manual/a2_awards/extraction.json` | read by agent RAW, 28 Nov 2026; 384 quotes, 0 not found in the award text | 0 |

Numbers (Wilson 95%):
- Reconstructible (class a or b): S1 1/30, 3.3% [0.6, 16.7]; S2+S3 10/50, 20.0% [11.2, 33.0]; all 11/80, 13.8% [7.9, 23.0]. With the two gate checks, S1 3/30, 10.0% [3.5, 25.6].
- Engine vs insurer, money runs: 5/11, 45.5% [21.3, 72.0]. Engine vs Ombudsman: 5/11, 45.5% [21.3, 72.0]. Insurer vs Ombudsman: 4/11, 36.4% [15.2, 64.6]. Gates: engine vs insurer 0/2, vs Ombudsman 1/2.
- ICICI Lombard item list (8 items): engine vs insurer 2/8, vs Ombudsman 5/8; the 3 Ombudsman misses are matcher vocabulary (MRD, N-95 mask, Respirometer), Rs 1,390.
- Corpus side finding: 8/80 sampled records merge several awards (S1 3/30, 10.0% [3.5, 25.6]); one record holds 104 awards.

## Viva answers

**(2) Why weren't the health awards used to test the engine?** After the review we did use them, under a design committed before any award was read (`reports/review/A2_design.md`). Of 80 randomly sampled health awards, only 11 state enough to recompute the disputed deduction: 1 of 30 drawn from all 3,254 health awards and 10 of 50 drawn from awards that mention a deduction. The rest are digests that give the claimed and paid amounts and a clause number but not the rule or the bill heads (19), disputes of fact or medical judgement (17), or rules the engine does not encode, mainly reasonable and customary charges (13). No award states a UIN, and 67 of 80 concern 2005 to 2014 public-sector Mediclaim versions that are not in the library. On the 11, the engine matched the insurer within Rs 1 in 5 and the Ombudsman in 5; the gaps came from missing inputs, Ombudsman discretion (ex gratia, a tariff ceiling), rules the engine lacks (onset-date waiting periods, treatment-scoped caps, waiting periods on an enhanced SI) and three non-payable matcher misses (`results/a2_awards_engine_check.json`).

**(1) What independent standard was the engine checked against? (A2 part only)** The only external standard we have tried is the Ombudsman award record, and it is a weak one: 11 of 80 sampled awards can be recomputed, and on those the engine agrees with the insurer or the Ombudsman about half the time, for reasons we can name in each case. Where the engine agrees, it is usually applying one stated cap or percentage to stated figures, so even that agreement tests arithmetic rather than policy reading. We therefore describe the engine as checked against the stated rules, not against an independent assessor.

## Terminology

| Old | New | Reason |
|---|---|---|
| (none) | "recompute the disputed deduction" | used for the award check instead of "reconstruct"; no existing term changed |

## Records

HEADLINE_NUMBERS (new row, section with K0/B6 award rows):
`| A2-awards | **Engine on real health Ombudsman awards (examiner A2, 28 Nov):** seeded sample of 80 (30 corpus-wide, 50 deduction-mention). Reconstructible 11/80 (corpus-wide 1/30, 3.3% [0.6, 16.7]; deduction-mention 10/50, 20.0% [11.2, 33.0]). On the 11: engine = insurer 5/11 (45.5% [21.3, 72.0]), engine = Ombudsman 5/11 (45.5% [21.3, 72.0]), insurer = Ombudsman 4/11. 0/80 state a UIN; 67/80 public-sector Mediclaim | Wilson | 80 awards / 11 runs | current | results/a2_awards_engine_check.json; reports/A2_awards_engine_check.md | python scripts/a2_awards_engine_check.py |`

PAPER_FACTS (award section):
`A2 (28 Nov): of 80 sampled health awards, 11 allow the disputed deduction to be recomputed (1/30 corpus-wide, 10/50 deduction-mention). Engine agrees within Rs 1 with the insurer 5/11 and the Ombudsman 5/11. Classes: fact/medical 17, amounts without rule 19, rule not in engine 13, procedural/settled/closed 10, merged records 8, gate only 2. No UIN in any award. Source: results/a2_awards_engine_check.json.`

LIMITATIONS (new item, after the synthetic-claims item):
`Real Ombudsman awards cannot serve as a reference set for the engine: 11 of 80 sampled health awards state enough to recompute one deduction; none states a UIN; most concern 2005 to 2014 public-sector Mediclaim versions not in the library; and Ombudsman figures include discretion (ex gratia, tariff ceilings). Engine agreement on the 11: insurer 5, Ombudsman 5 (reports/A2_awards_engine_check.md).`

LIMITATIONS (corpus):
`8 of 80 sampled health award records merge several awards (one holds 104), so the K0 health count (3,254) counts records, not awards. Re-segmentation not done.`

TASKS (follow-ups found by A2; none done here):
- Non-payable matcher vocabulary: "MRD charges" (List I "Medical records"), "N-95 mask" ("Mask"), "Respirometer" ("Spirometre"), "Food charges" (List I "Food charges other than patient's diet provided by hospital", or boarding inside the room charge as the Forum read it) are not matched. Any change must be versioned: the B7 bill generator samples from this table.
- Engine rules the awards show missing: waiting period on an enhanced sum insured; initial waiting period tested on onset date; sub-limits scoped by treatment (surgery versus chemotherapy); reasonable-and-customary limits (out of scope by design, say so).
- Corpus: re-segment multi-award records in the GIC Mediclaim books (8/80 in the sample).

REPORT_FOR_REVIEW (one line):
`A2 (RAW): engine run on 80 sampled real health awards under a committed design; 11 recomputable; engine = insurer 5/11, = Ombudsman 5/11; paper text for Sections 3, 7.2, 8 and 9 in reports/review/RAW.md.`

## Blocked

Nothing blocks A2. Options for the owner, by how much they strengthen the viva:
1. A second reader for the 80-award classification (Amey, about 1 hour with `data/manual/a2_awards/extraction.json` and the award texts), to give a kappa on the classes rather than one reader's reading.
2. Older public-sector wordings (New India Mediclaim 2007, United India Individual Health/Gold, National Parivar Mediclaim, Oriental Happy Family Floater 2015) if the owner can supply PDFs: the 11 runs used award-stated terms except one, and library specs of the right version would test policy reading too.
3. A decision on the matcher vocabulary fix (TASKS above), since it touches the bill generator's table.
