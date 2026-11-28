# OWNER_AMISC: applying the owner's answers of 28 Nov (hand checks, API credit, front matter, A3 market, matcher, Care)

*Superseded in part, 28 Nov 2026, by `OWNER_NOTE_HANDCHECKS.md`:* no statement from Amey is needed or coming; the owner's statement L2 (26 Nov) is the final record (`docs/PERMISSIONS.md` §8), and `tools/AMEY_STATEMENT_DRAFT.md` is deleted. C3 and C4 are described as "both authors worked the items independently and by hand, then adjudicated their differences"; the only limitation kept is rule design (no limitation about a reader outside the project). The disease-words rule is settled. Report pages 1 to 6 and the LaTeX source are not needed. Every line below that lists these as open, pending or blocked is closed.

Agent AMISC, branch `lead/amisc` (worktree `Desktop\bima-lead-amisc`, from `b5de90f`). No paid API call, no GPU.
Inputs: `OWNER_ANSWERS_28NOV.md` §1, §2, §4 (title, Figure 1.1, AI statement, availability, references) and §5
items 2, 5, 6; `tools/AMEY_STATEMENT_DRAFT.md`; `reports/REPORT_REVIEW_RESPONSE.md` §2 and §6.
Not done here (other agents): keys_v3 and wording order (AV3), figures (AFIG), the June 2020 circular (AREG),
datasheet, Hugging Face card, robots.txt and the Ethics names (AHF).

**Number format.** The owner now wants Indian digit grouping in the paper text (2,61,000; Rs 1,48,275). Every NEW
text below uses it. Numbers under 1,00,000 read the same in both systems.

**Key sets.** Every B3 figure below is as committed today (v1 keyword match, v2_wait medical match). AV3 is
re-scoring on keys_v3; where AV3's text gives a different figure for the same sentence, AV3's figure wins and the
wording below stays.

## Response log

| ID | Action | What was done | Evidence | Status |
|---|---|---|---|---|
| A3 | DEFEND + CHANGE | Replaces RA's row. C3 (40 claims) and C4 (300 clauses) were done manually by the two authors, working independently, without a model, then adjudicated; no assessor outside the project, and none will be added (owner, §1). Engine authorship corrected: every commit to `src/bima/engine` is from Daksh's account (9 commits), but neither author wrote engine code by hand; the code was written by coding agents under the authors' direction. The authors set the rules the engine follows, so the manual check is independent of the engine's arithmetic and implementation, not of its rule design; kept as a limitation. Amey entered his answers from Daksh's claude.ai account (L2); his statement is pending (draft `tools/AMEY_STATEMENT_DRAFT.md`; where to record it: `docs/PERMISSIONS.md` §8). The one rule (a sheet's disease keywords mean the disease): both authors adjudicated 00093 as repudiated, and both judgement notes give Rs 45,000 for 00003 under it (their submitted figure for 00003, 1,12,900, followed the keyword test the sheet stated). P58, P84, P100 superseded below | `docs/PERMISSIONS.md` §8 (`66bd42f`, `684e12c`); `reports/B3_handcalc.md`; `git log -- src/bima/engine` | Done; Amey's statement pending |
| A1 | CHANGE | Wording of the manual check follows A3 ("manual, by the two authors working independently"); no other change | P58 below | Done |
| A2 | CHANGE | The 80-award classification is single-annotator, and the annotator was a coding agent (agent RAW: "fields are read by the agent", `reports/review/A2_design.md` l. 4-6; "read by agent RAW", `reports/review/RAW.md` evidence table). P63's "was read by hand" is not supported by the record and is replaced. No second reader (owner, §1, optional item 12 not done). Matcher vocabulary: the four unmatched terms are recorded as a limitation (owner, §5 item 5) | P63, P84 below | Done |
| C3 | RUN + CHANGE | `scripts/cost_latency_per_claim.py` re-run on the stored runs: every agreement, error and cost figure identical to the committed file; engine timing 0.089 ms per claim and 0.252 ms with parsing and gate (committed run: 0.082 and 0.247; shared machine). All B3 run records searched for per-call timings (11 row files, 0 rows with a time: Message Batches). The only per-call settlement timings stored anywhere are the 22 Oct pilot's (standard API, 3 throwaway claims, n = 3 per model and method): median 6.1 s (Haiku 4.5) to 10.8 s (Opus 5.5) per call. Paper: LLM latency on the test runs was not measured; the pilot is quoted with its caveats | `results/llm_latency_stored_runs.json` (`d4ee3b1`); `results/cost_latency_per_claim_rerun_amisc.json` (`d4ee3b1`) | Done (no timed sub-run: no API credit) |
| C4, O1a | RUN + CHANGE | `scripts/b3_review_grid.py` re-run on the stored runs: output identical to the committed `results/b3_review_grid.json` apart from the provenance block (not committed), self-checks pass (50-pair family 43 / 45 / 45). Fable 5.2 structured JSON is "not run (no API credit)" in Table 7.1, the 7.2 text and Table A.1 | P57, P59, P92 below | Done; structured arm not run (owner: no more paid calls) |
| I1 | CHANGE | Title fixed by the owner | P101 below | Done |
| I4 | RUN + CHANGE | Figure 1.1 restricted to figures with a page in a repository document. See "Figure 1.1 sources" under New evidence | P03 below | Done |
| I5, J-decl / J-ack | CHANGE | P97, P98 kept as old → new (pages 1 to 6 not supplied); P99 kept (private, on request) with the tag as "[TAG]"; AI-assistance statement added; P100 corrected for who wrote the code | P97 to P100, new P102 | Text done; owner applies to pages 1 to 6 |
| J-cite | RUN (look-up) + CHANGE | Author lists of [26] to [28] checked against the arXiv abstract pages (citation_author tags, fetched 28 Nov, 2-s gap): all three match the owner's lists exactly. Venues and years as the owner gives them | P91 below; fetch log under New evidence | Done |
| RN1-A3 / §6 lead item | RUN + CHANGE | Terms to watch and the advisor report now compare against the 110 standalone hospitalisation specs (owner, §5 item 2). Tests first (`ce73307`), code (`3f2704e`); fixtures regenerated offline (`terms.json` population 110); API contract unchanged. After merging `lead/integ` (`57895f2`; AREG's re-parse `8c82b1c`, wording-read spared heads), `scripts/a3_market_on_110.py`, the fixtures and the contract were re-run: all reproduce the merged files exactly (provenance only, not committed). Current: 18 of 110 policies flagged [0.106, 0.244], 26 flags (on the 123: 20, 29 flags [0.108, 0.238]); superseded: 16 of 110 [0.092, 0.223], 24 flags, and 18 of 123, 27 flags (before the re-parse). No flag moves on a shared spec; the worked example (Star Net Plus) still has none | `src/bima/terms/market.py` `population_files`; `results/a3_market_flags_110.json`; `docs/TERM_FLAGS.md` §1 amendment | Done |
| E2 | DEFEND | The 4 Care Health documents stay "unclassified" (owner, §5 item 6). P23 stays as written ("21 documents with no clear health or hospitalisation terms, 4 of them from a health insurer") | P23 unchanged | Done (by decision) |

## Paper edits

Each block names the P-block it supersedes or amends. OLD is the text of that P-block's NEW line (or the PDF, where
the block quotes the PDF). Indian digit grouping throughout.

**P58 (supersedes P58 NEW) · report page 17, Section 7.2, manual-verification sentence · A1, A3, X3**
OLD (PDF): In addition, 40 test claims were worked by hand without a model and the engine matched all 40 within Rs. 1 [91.2, 100.0], though with a single reader.
NEW: The two authors also verified 40 stratified test claims manually, working independently and without model assistance. They used the same sheets the models received, without the engine's answers, and then adjudicated their judgement notes together. No assessor outside the project took part. Their submitted figures agreed with each other on all 40 claims. Both read a waiting-period disease list as naming diseases: a diagnosis of cholelithiasis (gallstones) falls under "calculus". With this medical match the engine agreed within Rs 1 with the adjudicated answer on 40 of 40 claims [91.2, 100.0], whether or not sub-limits are also matched medically. With the keyword match it agreed on 39 of 40 [87.1, 99.6]; the difference is claim 00093. Neither author wrote engine code by hand. The code was written by coding agents under the authors' direction, but the authors set the rules the engine follows. The manual verification is therefore independent of the engine's arithmetic and implementation but not of its rule design, and it does not test whether those rules match insurer practice.
Note: supersedes RA's P58 NEW ("Both authors also computed ... Whether those rules match insurer practice is not tested."). Numbers from `results/b3_handcalc.json` (v2_wait, v2_both, v1); AV3 restates them if keys_v3 moves any of the 40.

**P63 (amends P63 NEW) · report page 18, end of Section 7.2, award paragraph · A2**
OLD (P63 NEW): A seeded random sample of 80 awards, drawn under a pre-specified analysis plan committed before any award was read, was read by hand: 30 from all 3,254 health awards and 50 from the 581 whose text mentions a deduction.
NEW: A seeded random sample of 80 awards was drawn under a pre-specified analysis plan committed before any award was read: 30 from all 3,254 health awards and 50 from the 581 whose text mentions a deduction. Each award was read and classified once, by a single annotator, a coding agent working under the authors' direction, which recorded a verbatim quote for every value; a script confirmed that every quote occurs in the award text. There was no second annotator, so no agreement figure exists for the classes.
OLD (P63 NEW): The disagreements came from inputs the awards do not state, Ombudsman discretion such as ex gratia payments, engine rules that differ from the clause as applied, a later policy version in the library, and gaps in the non-payable item matcher.
NEW: The disagreements came from inputs the awards do not state, Ombudsman discretion such as ex gratia payments, engine rules that differ from the clause as applied, a later policy version in the library, and gaps in the non-payable item matcher (Section 9, limitation 3).
Note: the record says the reading was done by agent RAW (`reports/review/A2_design.md` l. 4-6, `reports/review/RAW.md` evidence table, `data/manual/a2_awards/extraction.json`). If the owner or Amey re-reads the 80 awards, the sentence changes back to a human reader and a kappa can be added.

**P84 (amends P84) · report page 21, Limitations · A2, A3, X3, owner §5 item 5**
OLD (P84 NEW, item 3, last sentence): The engine has no input for a cover of List I items (a consumables or "claim shield" cover, offered in 24 of the 110 standalone products' texts), so with such a cover it under-pays by the value of those lines.
NEW: The engine has no input for a cover of List I items (a consumables or "claim shield" cover, offered in 24 of the 110 standalone products' texts), so with such a cover it under-pays by the value of those lines. Non-payable items are recognised from a fixed vocabulary: in the award sample four bill terms that correspond to IRDAI List I items were not matched ("MRD charges", "N-95 mask", "Respirometer" and "Food charges"), so the engine paid them. The vocabulary was not changed, because the synthetic bill generator draws from the same table.
OLD (P84 NEW, item 6): 6. Manual verification of the engine covers 40 claims, computed independently by the two authors and then adjudicated. The authors also designed the rules it checks, so it is not an independent check of the rules, and no assessor outside the project took part.
NEW: 6. Manual verification of the engine covers 40 claims, computed by the two authors working independently and then adjudicated; no assessor outside the project took part. Neither author wrote engine code by hand (the code was written by coding agents under the authors' direction), but the authors set the rules the engine follows, so the verification is independent of the engine's arithmetic and implementation and not of its rule design. The classification of the 80 sampled awards (Section 7.2) had a single annotator, a coding agent.
Note: "MRD charges", "N-95 mask" and "Respirometer" (Rs 1,390; List I "Medical records", "Mask", "Spirometre") are in `reports/A2_awards_engine_check.md` (award `6db76f579430a29c`); the fourth, "Food charges" (List I "Food charges other than patient's diet provided by hospital"; the award's bill head reads "Food", award `41bf1168506165bf`, Rs 5,000 paid by the engine), is in RAW's TASKS list (`reports/review/RAW.md`).

**P57 (amends P57 NEW) · report page 17, Section 7.2 · C4, O1a**
OLD (P57 NEW, last sentence): Fable 5.2 was not run with structured JSON (Appendix Table A.1).
NEW: Fable 5.2 was not run with structured JSON, because the API account had no credit left (Appendix Table A.1).

**P59 (amends P59 NEW) · report page 17, Table 7.1 · C4, O1a**
OLD (P59 NEW, table spec): (24 rows: 23 run, Fable 5.2 structured JSON "not run")
NEW (table spec): (24 rows: 23 run; the Fable 5.2 structured JSON row reads "not run (no API credit)" in both agreement columns and is empty elsewhere)
ADD (caption, after "Fable 5.2 chain-of-thought was run on 28 November 2026 with the same prompts and settings as the other arms."): Fable 5.2 with structured JSON was not run because the API account had no credit left.
Note: `scripts/b3_review_grid.py` writes the cell as "not run" (l. 248) and `reports/review/RP_tables.md` carries it; the label is changed in the paper only, so the script and AV3's re-score are not touched here.

**P62 (amends P62 NEW) · report page 18, Section 7.2, cost paragraph and Table 7.1b · C3, O1b**
OLD (P62 NEW, paragraph 1): Per-claim latency was not recorded for the language-model runs, because they were submitted through the asynchronous batch interface.
NEW: Language-model latency was not measured on the test runs, because they were submitted through the asynchronous batch interface, which reports no time per request. The only per-call timings we hold come from a pilot on 3 other synthetic claims through the standard interface (22 October 2026, 6 requests in parallel): a median of 6.1 s per call for Haiku 4.5, 6.8 s for Haiku 5.5, 7.6 s for Sonnet 5.5 and 10.8 s for Opus 5.5 (12 calls each, all four methods); Fable 5.2 was not in the pilot.
OLD (P62 NEW, table, every LLM row's last cell): not recorded
NEW: not measured
OLD (P62 NEW, caption, last sentence): Language-model latency was not recorded (batch interface).
NEW: Language-model latency was not measured on these runs (batch interface); pilot timings are in the text.
Note: medians from `results/llm_latency_stored_runs.json` → `pilot_22_oct.per_model.*.all_settlement_methods` (6.05, 6.75, 7.55, 10.8 s; Fable 5.1 9.95 s is left out because Fable 5.1 is not a Table 7.1 model). The engine times stay those of the committed `results/cost_latency_per_claim.json` (0.08 ms, 0.25 ms); a re-run gave 0.09 ms and 0.25 ms (`results/cost_latency_per_claim_rerun_amisc.json`), so "under 1 ms" in P01 and P88 holds either way.

**P92 (amends P92) · Appendix A, Table A.1 · O1a, H8**
OLD (P92 NEW): "Not run: Opus 4.5 and Fable 5.2 at low effort on B3 (refused by the pre-set spending cap, 12 Nov); Fable 5.2 structured JSON on B3 (API credit exhausted, 28 Nov)."
NEW: "Not run: Opus 4.5 and Fable 5.2 at low effort on B3 (refused by the pre-set spending cap, 12 Nov); Fable 5.2 structured JSON on B3: not run (no API credit; the account was out of credit on 28 Nov and was not topped up)."

**P03 (supersedes P03) · report page 7, Figure 1.1, the sentence before it, and reference [1] · I4, J-num**
OLD: Figure 1.1 summarises the scale of the issue in 2024-25, based on the IRDAI and Insurance Ombudsman annual reports [1, 2].
NEW: Figure 1.1 summarises health-insurance complaints to the Insurance Ombudsman in 2024-25, from the annual report of the Council for Insurance Ombudsmen [2].
OLD (figure, four boxes): 3.26 crore health claims handled | 8% rejected outright | 53,184 complaints to the Ombudsman | 71% complaints decided for the policyholder
NEW (figure): one box, "32,655 health-insurance complaints received by the Insurance Ombudsmen, 2024-25", as AFIG drew it (`docs/paper/end_sem/figures/fig_1_1_health_complaints.png`, values in `docs/paper/end_sem/figures/sources/fig_1_1_cio_2024_25.json`). Optional, if the owner wants more than one box: three more values from the same total row of Statement H2, p. 40, each printed there: 29,156 complaints disposed of; 6,129 awards for the complainant; 4,898 awards for the insurer.
OLD (caption): Figure 1.1: Health insurance claims and Ombudsman complaints in India, 2024-25.
NEW (caption): Figure 1.1: Health-insurance complaints to the Insurance Ombudsman in India, 2024-25 (Council for Insurance Ombudsmen, Annual Report 2024-25, Statement H2, p. 40). All lines of insurance together, 53,102 complaints were received (Statement L1G1H1, p. 34).
OLD (references): [1] Insurance Regulatory and Development Authority of India: Annual Report 2024-25.
NEW (references): delete [1]; it is cited only here. Renumber the later references (every citation number falls by one), or, if the source cannot be renumbered, keep the numbering and tell the lead, who will restate the new references [24] to [28] accordingly.
Note: what was kept and dropped, and why, is under "Figure 1.1 sources" (New evidence). The health figure (32,655, p. 40) is used, as the owner prefers, because the figure is about health insurance; 53,102 counts life and general insurance too and is given in the caption. Every value is printed in the total row of Statement H2 (none is computed). This replaces RJ's P03 ("32.6 million"): the box is dropped. Figure drawn by AFIG (`scripts/make_report_figures.py`); the lead passes these four values on.

**P91 (amends P91) · References [26] to [28] · J-cite**
OLD (P91 NEW): [26] Yao, S., Shinn, N., Razavi, P., Narasimhan, K.: τ-bench: A benchmark for tool-agent-user interaction in real-world domains. arXiv:2406.12045 (2024).
NEW: [26] Yao, S., Shinn, N., Razavi, P., Narasimhan, K.: τ-bench: A benchmark for tool-agent-user interaction in real-world domains. In: International Conference on Learning Representations (ICLR) (2025). arXiv:2406.12045.
OLD (P91 NEW): [27] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., Zhou, D.: Self-consistency improves chain of thought reasoning in language models. In: ICLR (2023).
NEW: [27] Wang, X., Wei, J., Schuurmans, D., Le, Q., Chi, E., Narang, S., Chowdhery, A., Zhou, D.: Self-consistency improves chain of thought reasoning in language models. In: International Conference on Learning Representations (ICLR) (2023). arXiv:2203.11171.
OLD (P91 NEW): [28] Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., Weston, J.: Chain-of-verification reduces hallucination in large language models. In: Findings of ACL (2024).
NEW: [28] Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., Weston, J.: Chain-of-verification reduces hallucination in large language models. In: Findings of the Association for Computational Linguistics: ACL 2024 (2024). ACL Anthology 2024.findings-acl.212; arXiv:2309.11495.
Note: author lists checked against arXiv (below); venues and years are the owner's (§4), not re-checked here. If the other references use the short form, "In: ICLR (2025)" and "In: Findings of ACL (2024)" are fine; the arXiv numbers stay.

**P97 (kept) · Declaration**
OLD (front matter, examiner's quotation): my ideas in my own words
NEW: our ideas in our own words (and "we", "our" for every "I", "my" in the declaration)

**P98 (kept) · Acknowledgement**
OLD: Regards, Daksh Chopra Amey Gautam
NEW: Daksh Chopra Amey Gautam
OLD: patience, understanding and steady support, which sustained us through every stage
NEW: support throughout the project
OLD: shape Bima Sahayak from an initial idea into a carefully evaluated research prototype
NEW: develop and evaluate Bima Sahayak

**P99 (amends P99) · Code and data availability**
OLD (P99 NEW): are in the GitHub repository https://github.com/dakshbillcut/bima-sahayak, which is private at the time of submission; access is available to the examiners on request.
NEW: are in the GitHub repository https://github.com/dakshbillcut/bima-sahayak, release tag [TAG], which is private at the time of submission; access is available to the examiners on request.
Note: the lead replaces [TAG] with the final tag after the merge. The Hugging Face revision (8f55e58) stays unless AHF updates the card; AHF's revision wins if it does.

**P100 (supersedes P100) · Author contributions**
OLD (P100 NEW): Daksh Chopra directed the project, wrote and ran the code and experiments, and made the manual verification of the pre-admission estimates (C2), the review of the policy-reading silver-standard set (C1) and the appeal-letter review (C7).
NEW: Daksh Chopra directed the project and ran the experiments. The code was written by coding agents under the authors' direction and reviewed by them; neither author wrote engine code by hand. Daksh Chopra also made the manual verification of the pre-admission estimates (C2), the review of the policy-reading silver-standard set (C1) and the appeal-letter review (C7).
The rest of P100 stays ("Daksh Chopra and Amey Gautam each computed the 40 reference claims by hand (C3) ... [Owner: add who wrote which report sections, and Amey Gautam's other contributions.]").

**P101 (supersedes P101) · Title · I1, J-term**
OLD (front matter, examiner's quotation): End-to-End Agentic AI ... for Bharat
NEW: Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims
Note: the owner's decision (§4): "Agentic" and "for Bharat" dropped. Change the title page, the running head if any, and the declaration and certificate pages where the title is quoted.

**P102 (new) · AI assistance statement · after the Acknowledgement (or beside P99) · I5**
NEW: AI assistance. The code and the experiments were built with Claude Code agents, directed and reviewed by the authors. The text of this report was drafted with AI assistance and checked by the authors. Labels or readings produced by language models in the evaluation are identified where they are reported.

## New evidence

| Result | Path | Provenance | Cost |
|---|---|---|---|
| B3 grid re-run (Table 7.1) | not committed: identical to `results/b3_review_grid.json` apart from `_provenance` | `scripts/b3_review_grid.py` at `b5de90f`, clean tree; runs copied from `runs/lead_medmatch_b3` (row sha256 match the committed digests, e.g. `main` 74485d066241, `others` d3d2b0da4691); self-checks `v1_cells_equal_b3_analysis`, published family 43 / 45 / 45, `v2_wait_counts_equal_b3_rescore_medical` all true | 0 |
| Cost and engine time re-run | `results/cost_latency_per_claim_rerun_amisc.json` | `scripts/cost_latency_per_claim.py` (10 repeats) at `b5de90f`; agreement, catastrophic, MAE and cost blocks identical to the committed file; engine 0.0892 ms (median of repeats; per-claim p95 0.121 ms), parse + engine + gate 0.252 ms | 0 |
| LLM timings in stored records | `results/llm_latency_stored_runs.json` | `scripts/llm_latency_stored_runs.py`, test `tests/test_llm_latency_stored_runs.py` (3 pass); inputs `results/pilot_claude_models.json` (git `4e6911c`, 22 Oct), `results/b3_review_fable52_llm_cot.json`, 11 B3 row files (hashed). B3 rows with a time: 0. Fable 5.2 CoT batch turnaround 130 s for 300 claims (queue plus model time for the batch, not latency). Pilot medians per call (all four methods, n = 12): Haiku 4.5 6.05 s (1.0 to 10.6), Haiku 5.5 6.75 s (3.4 to 9.4), Sonnet 5.5 7.55 s (3.7 to 9.4), Opus 5.5 10.8 s (4.5 to 13.4), Fable 5.1 9.95 s (3.3 to 13.2); direct answers 1.3 to 4.5 s, PAL 7.9 to 12.3 s | 0 |
| Wider timing search | scratchpad only (no file committed) | 1,806 JSON and JSONL files under `runs/` (both checkouts) and `results/` scanned for timing-named fields. Settlement-task hits: the pilot above; `results/model_ladder*.json` cell wall time (4 workers in parallel, so not per call); `runs/trackB_a1_scaled/*.rows.jsonl` `latency_ms` (every row equals the arm mean, so not per call). Other hits are B7 bill readers, encoders' training time, A1 assistant dialogues: not settlement | 0 |
| A3 market on the 110 | `results/a3_market_flags_110.json` (S1, `4f6f4ee`), now the screen's population | tests `ce73307`, code `3f2704e` | 0 |
| arXiv author lists | fetch log below | `curl` of the three abstract pages, 2-s gap, user agent without personal data; `citation_author` meta tags | 0 |
| Figure 1.1 sources | not committed (OCR text in the session scratchpad) | CIO Annual Report 2024-25 (`data/raw/cio_awards/annualreports__AnnualReport2024-2025.pdf`, sha256 d88e53dbca0e2a3d, scanned, no text layer): all 98 pages OCR'd locally (RapidOCR 1.4.4, installed in the scratchpad only, upright and rotated pages), plus a visual check of the preface (PDF p. 7), Statement L1G1H1 (p. 34) and Statement H2 (p. 40). Every other document on disk: text layer of 7,505 PDF and text files under the data checkout's `data/raw` and `data/manual`, the worktree's `data/manual`, `docs` and `reports`, and the main checkout's `docs`, searched for 3.26 crore, 32.6 million, 53,184, 71% beside favour/policyholder/complainant/award, and 8% beside reject/repudiat/denied/disallow. Results below | 0 |

Figure 1.1 sources, what was found:
- **53,184**: in no document on disk except the report itself and the review records. The CIO report gives
  53,102 complaints received, all lines (Statement L1G1H1, report p. 34; also the preface, PDF p. 7: "received a
  total of 53102 complaints out of which 48898 were disposed of") and 32,655 for health (Statement H2, p. 40).
  The health figure is used.
- **71%**: not in the CIO report (OCR of all 98 pages: no "71%"; the percentages printed are office-level shares,
  the preface's 81%, 44%, 38%, 76% and 72%, and the like) and in no other document on disk. Shares that can be
  computed from Statement H2 are not 71%: recommendations plus awards for the complainant over those plus awards
  for the insurer, (9,418 + 6,129) / 20,445 = 76.0%; awards for the complainant over all awards, 6,129 / 11,027
  = 55.6%. Dropped.
- **3.26 crore** (or 32.6 million): in no document on disk except the report and the review records. Dropped.
- **8% rejected**: no national figure on disk. The only "8%" beside a rejection word outside award texts are
  single insurers' public disclosures (ManipalCigna, 2024-25: 25,035 claims repudiated, 8%; New India, 2023-24, TPA-wise table:
  11,358, 8%), which are not a national health-claims figure; award texts use 8% as an interest rate. Dropped.
- OCR can misread a digit, so "not found" in the scanned CIO report rests on OCR plus the three pages read by eye.

arXiv fetch log (28 Nov 2026, UTC):
```
2026-11-28T15:30:29Z GET https://arxiv.org/abs/2406.12045 -> 200
2026-11-28T15:30:31Z GET https://arxiv.org/abs/2203.11171 -> 200
2026-11-28T15:30:34Z GET https://arxiv.org/abs/2309.11495 -> 200
```
- 2406.12045, "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains": Yao, Shunyu; Shinn, Noah; Razavi, Pedram; Narasimhan, Karthik (submitted 2024-06-17). Matches.
- 2203.11171, "Self-Consistency Improves Chain of Thought Reasoning in Language Models": Wang, Xuezhi; Wei, Jason; Schuurmans, Dale; Le, Quoc; Chi, Ed; Narang, Sharan; Chowdhery, Aakanksha; Zhou, Denny (2022-03-21). Matches.
- 2309.11495, "Chain-of-Verification Reduces Hallucination in Large Language Models": Dhuliawala, Shehzaad; Komeili, Mojtaba; Xu, Jing; Raileanu, Roberta; Li, Xian; Celikyilmaz, Asli; Weston, Jason (2023-09-20). Matches.

## Viva answers

**Who did the manual verification, and did they write engine code?** (replaces viva answer 7 in §4 and RA's (2)) Both
authors, each on his own, by hand and without a model; they then adjudicated together. Their submitted figures
agreed on all 40 claims (`reports/B3_handcalc.md`). Neither of us wrote engine code by hand: the code was written by
coding agents under our direction, and the commits to `src/bima/engine` are from Daksh's account. We did set the
rules the engine follows, so the manual check is independent of the engine's arithmetic and implementation but not
of its rule design; the paper states that as a limitation. Amey entered his answers from Daksh's claude.ai account;
his written statement is recorded in `docs/PERMISSIONS.md` §8 [pending until it arrives].

**How fast is a language model compared with the engine?** We did not measure model latency on the 300-claim runs:
they went through the batch interface, which reports no time per request (`results/llm_latency_stored_runs.json`).
The only per-call timings we have are from a 3-claim pilot on 22 October through the standard interface: a median
of 6 to 11 s per call depending on the model, against 0.08 ms per claim for the engine (0.25 ms with parsing and the
gate). The pilot is small and used other claims, so we quote it only as an order of magnitude.

**Who classified the 80 awards?** One annotator, a coding agent working under our direction, recorded every value
with a verbatim quote that a script checked against the award text (`data/manual/a2_awards/extraction.json`). There
was no second annotator, so there is no agreement figure; the paper says so.

## Terminology

| Old | New | Reason |
|---|---|---|
| "read by hand" (80 awards) | "read and classified once, by a single annotator, a coding agent working under the authors' direction" | the record says agent RAW read the awards |
| "Daksh wrote the engine" | "the code was written by coding agents under the authors' direction; commits are from Daksh's account" | owner, §1 |
| "not run" (Fable 5.2 structured JSON) | "not run (no API credit)" | owner, §2 |
| "not recorded" (LLM latency) | "not measured" | the batch interface reports no time per request; nothing was measured that could have been recorded |

## Records

Rows for the lead to apply (the files are not edited here).

- `reports/HEADLINE_NUMBERS.md`, A3 Terms row (N-A3T-1 or the A3 market row): add "Since 28 Nov the screen's market
  is the 110 standalone hospitalisation specs (owner, `OWNER_ANSWERS_28NOV.md` §5 item 2): 18 of 110 flagged
  [0.106, 0.244], 26 flags, on the specs re-parsed by AREG (`8c82b1c`); on the 123, 20 [0.108, 0.238], 29 flags.
  Superseded (before the re-parse): 16 of 110 [0.092, 0.223], 24 flags; 18 of 123 [0.095, 0.219], 27 flags.
  No flag moves on a shared spec. `results/a3_market_flags_110.json`; code `3f2704e`."
- `reports/HEADLINE_NUMBERS.md`, new row N-C3-lat: "LLM latency on settlement (examiner C3): not measured on the B3
  runs (Message Batches; 0 of 11 row files store a time). Stored per-call timings exist only for the 22 Oct pilot
  (standard API, 3 claims, n = 12 per model): median 6.05 s Haiku 4.5, 6.75 s Haiku 5.5, 7.55 s Sonnet 5.5, 10.8 s
  Opus 5.5, 9.95 s Fable 5.1. `results/llm_latency_stored_runs.json`."
- `reports/HEADLINE_NUMBERS.md`, N-B3-18 (engine latency): add "re-run 28 Nov (AMISC): 0.089 / 0.252 ms
  (`results/cost_latency_per_claim_rerun_amisc.json`); the paper keeps the committed 0.08 / 0.25 ms."
- `reports/HEADLINE_NUMBERS.md`, A2-awards row: add "single annotator (agent RAW, a coding agent); no second reader."
- `docs/PAPER_FACTS.md`, C3 row: "C3 and C4: manual, by the two authors working independently, without a model,
  then adjudicated; no assessor outside the project. Neither author wrote engine code by hand (coding agents under
  the authors' direction); the check is independent of the engine's arithmetic and implementation, not of its rule
  design. Amey's statement: pending (`docs/PERMISSIONS.md` §8)."
- `docs/PAPER_FACTS.md`, front matter: title "Bima Sahayak: Policy-Grounded Computation and Verification for Indian
  Health-Insurance Claims"; AI-assistance statement P102; references [26] to [28] as P91 above (authors checked
  against arXiv 28 Nov).
- `docs/PAPER_FACTS.md`, Figure 1.1: "32,655 health-insurance complaints received by the Insurance Ombudsmen in
  2024-25 (CIO Annual Report 2024-25, Statement H2, report p. 40; all lines 53,102, Statement L1G1H1, p. 34). The
  report's 3.26 crore, 8%, 53,184 and 71% were dropped: none is in any document on disk (search of 28 Nov)."
- `docs/LIMITATIONS.md`, Track A: "Non-payable matcher vocabulary: 'MRD charges', 'N-95 mask', 'Respirometer' and
  'Food charges' (IRDAI List I items) are not matched, so the engine pays them; no change (owner, 28 Nov, §5 item
  5), because the B7 bill generator draws from the same table. Source: `reports/A2_awards_engine_check.md`,
  `reports/review/RAW.md`."
- `docs/LIMITATIONS.md`: "Manual verification (C3, C4) is by the two authors only; independent of the engine's
  arithmetic and implementation, not of its rule design (owner, 28 Nov, §1)." and "The A2 award classification is
  single-annotator (a coding agent); no kappa."
- `docs/LIMITATIONS.md`, Track B item 25 (A3 on the 110): mark done (`3f2704e`).
- `docs/LIMITATIONS.md`: "Fable 5.2 structured JSON on B3: not run (no API credit; owner, 28 Nov: no more paid
  calls). LLM latency on B3: not measured; pilot timings only."
- `docs/LIMITATIONS.md`: "4 Care Health documents (Extra Care CIS, Instant Care CIS and wording, Special Care CIS)
  stay unclassified (owner, 28 Nov, §5 item 6)."
- `TASKS.md`: close "A3 on the 110" (done, `3f2704e`), "Fable 5.2 structured and latency" (closed by decision: not
  run, no credit), "matcher vocabulary" (closed by decision: no change, limitation recorded); open "Record Amey's
  statement on arrival (`docs/PERMISSIONS.md` §8)" and "Replace [TAG] in P99".
- `PROGRESS.md`: "28 Nov, AMISC: owner answers applied (hand-check wording and independence statement, Amey's
  statement pending in PERMISSIONS §8; no API credit: Fable 5.2 structured not run, LLM latency not measured, pilot
  timings quoted; title, Figure 1.1, AI statement, references checked; A3 market on the 110)."
- `FEATURES.md`, Terms to watch: "compares against the 110 standalone hospitalisation policies" (was 123).
- `REPORT_FOR_REVIEW.md`: one line, as PROGRESS.

## Blocked

§6 status after this file (for `reports/REPORT_REVIEW_RESPONSE.md` §6):

1. Amey's statement: **open (owner/Amey)**. Paper text no longer depends on it: the checks are described as
   "manual, by the two authors working independently", and the independence limit is stated. When the email
   arrives, record it as `docs/PERMISSIONS.md` §8 says; no paper change follows unless Amey changes the draft. The
   one rule is settled by the owner: both authors adjudicated 00093 as repudiated and both notes give Rs 45,000 for
   00003 under the disease reading. A non-author reader: **closed by decision** (none will be added).
2. API credit: **closed by decision** (no more paid calls). Fable 5.2 structured JSON "not run (no API credit)"; LLM
   latency not measured on B3, pilot timings quoted; grid and cost scripts re-run on what exists.
3. Pages 1 to 6: **open (owner applies)**. P97, P98 kept as old → new; P100 corrected; AI statement P102 added.
4. Title: **resolved** (P101).
6. Figure 1.1 sources: **resolved**. 32,655 (health, p. 40) replaces 53,184; 53,102 (all lines, p. 34) goes in
   the caption; 3.26 crore, 8% and 71% are dropped because no document on disk has them; reference [1] (IRDAI
   Annual Report) is no longer cited. The IRDAI Annual Report 2024-25 is still not in the repository; if the owner
   adds it, the claims figures can come back with their page.
8. Repository availability: **resolved** (kept private, on request; cite "[TAG]", which the lead fills).
9. References [26] to [28]: **resolved** (authors checked against arXiv; venues as the owner gives them).
12. Second reader for the 80 awards: **closed by decision** (single annotator, stated in the paper).
13. Care Health documents: **resolved by decision** (stay unclassified; P23 as written).
14. Matcher vocabulary: **resolved by decision** (no change; limitation in P84 item 3 and LIMITATIONS).
Lead item "whether the A3 screen's market switches to the 110": **done** (`ce73307`, `3f2704e`).

Still open after AMISC: Amey's statement (1); pages 1 to 6 (3); [TAG] (8, after the merge); the owner's section
split in P100. Not mine: 5 (AFIG), 7 (AHF), 10 (AREG), 11 (AV3).
