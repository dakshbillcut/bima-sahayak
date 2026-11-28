# Owner answers to the review's blocked items (28 Nov 2026)

These answer section 6 of `reports/REPORT_REVIEW_RESPONSE.md` and the five questions the lead asked. Apply them, then finish the review without further paid calls.

## 1. Who did the hand checks (A1, A3)

- C3 and C4 were done by **Daksh and Amey, the two authors**, each on his own, by hand, without a model. Amey entered his answers while logged in to Daksh's claude.ai account (L2). There is no non-author reader, and none will be added.
- Amey is sending a short written statement from his own email (text in `tools/AMEY_STATEMENT_DRAFT.md`). Until it arrives, describe the checks as "manual, by the two authors working independently"; when it arrives, record it in `docs/PERMISSIONS.md` and the C3/C4 rows.
- **Independence, stated plainly in the paper:** neither author wrote engine code by hand (the code was written by the coding agents under the authors' direction), but the authors set the rules the engine follows. So the manual check is independent of the engine's arithmetic and implementation, not of its rule design. Keep this as a limitation; do not claim more.
- **The one rule:** the sheet's disease keywords mean **the disease**, not the literal word. Both authors already applied this when they adjudicated 00093 (repudiated) and 00003 (Rs 45,000). Amey confirms it in his statement.
- Optional item 12 (second reader for the 80 awards): not done. Report the award classification as single-annotator.

## 2. API credit (C3, C4, O1a)

The Anthropic account is out of credit and will not be topped up for this review. **Make no more paid calls.**

- Fable 5.2: report direct, PAL and CoT; mark structured "not run (no API credit)". Run `scripts/b3_review_grid.py` and `scripts/cost_latency_per_claim.py` on what exists.
- LLM seconds per claim: use timings already stored in run records if any exist; otherwise report engine latency only and say LLM latency was not measured.
- Local and GPU work (RSLM, RENC, engine latency) continues as planned.

## 3. The June 2020 circular (D2, D3): supplied

`data/manual/irdai/regulations/Norms_on_Proportionate_Deductions_IRDAI-HLT-REG-CIR-151-06-2020.pdf` (2 pages, 665,134 bytes, SHA-256 `8b786b22ae9d0526a66a8748bb169240ad4eaf1dd6d7dd9279c146e0bbe938ec`), downloaded through the owner's Chrome from the URL in `src/bima/claims/writer.py`; in both checkouts with SOURCES.txt and MANIFEST.sha256 lines. Its text confirms clauses 4 (pharmacy and consumables, implants and devices, diagnostics are not "associate medical expenses"), 5, 6 (no proportionate deduction where the hospital does not follow differential billing by room category) and 7 (none on ICU charges). Clause 8 makes it apply to products filed from 1 Oct 2020 and to renewals from 1 Apr 2021. Cite clause and page; keep the note that the Health Master Circular 2024 lists it as superseded. The other downloads in item 10 (Insurance Products Regulations 2024 and the English annexure) are not supplied; record them as not checked.

## 4. Report front matter, figures, title, sources

- **Pages 1 to 6 and the LaTeX source:** the owner will put them in `docs/paper/end_sem/` if available. Until then, give every front-matter change as old text and new text (P97 to P100), and keep it in the response.
- **Figures:** do not wait for the original figure files. Write one script, `scripts/make_report_figures.py`, that draws every figure the report needs from the result files (Figure 7.5 with eight bars and the y-axes capped at 100%; Figures 7.3 and 7.4 with the full grids and model names; every label change in P03 to P74), saves PNG and PDF to `docs/paper/end_sem/figures/`, and records the source file of each in a README. Use one number format (Indian, 2,61,000) and "Rs" throughout, matching the text.
- **Title:** use "Bima Sahayak: Policy-Grounded Computation and Verification for Indian Health-Insurance Claims". Drop "Agentic" and "for Bharat".
- **Figure 1.1:** keep only figures with a page in the repository. Replace 53,184 with the CIO report's figure and page (53,102 all lines, p. 34, or 32,655 health, p. 40; prefer the health figure and say so). Give the page for 71% if the CIO report has it. Drop 3.26 crore and 8% unless you find them in a document on disk, and say they were dropped.
- **AI assistance statement:** add one, short and factual: the code and experiments were built with Claude Code agents directed and reviewed by the authors; the text was drafted with AI assistance and checked by the authors.
- **Repository availability:** keep P99 ("private; available to the examiners on request") and cite the final tag.
- **References [26] to [28]:** checked by the planner on 28 Nov:
  - [26] S. Yao, N. Shinn, P. Razavi, K. Narasimhan, "τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains", ICLR 2025 (arXiv:2406.12045). pass^k is defined there.
  - [27] X. Wang, J. Wei, D. Schuurmans, Q. Le, E. Chi, S. Narang, A. Chowdhery, D. Zhou, "Self-Consistency Improves Chain of Thought Reasoning in Language Models", ICLR 2023 (arXiv:2203.11171).
  - [28] S. Dhuliawala, M. Komeili, J. Xu, R. Raileanu, X. Li, A. Celikyilmaz, J. Weston, "Chain-of-Verification Reduces Hallucination in Large Language Models", Findings of ACL 2024 (ACL Anthology 2024.findings-acl.212; arXiv:2309.11495).
  Check the author lists against the arXiv pages before printing; the venues and years are confirmed.

## 5. Decisions

1. **Wording order:** yes. Every policy uses the insurers' wording order (deductible and co-payment on the admissible amount, then the sum-insured cap). Make it `keys_v3` beside v1 and v2 (all kept), re-score every stored run on it at no cost, and use v3 for the paper's main numbers with v1 and v2 in the appendix. List the 18 test, 5 dev, 20 hard and 5 B7 claims that move.
2. **A3 market comparison on the 110:** yes.
3. **Datasheet and Hugging Face card wording:** replace "robots.txt checked first, rate-limited" with the facts: "The award books were downloaded from the Council for Insurance Ombudsmen website (cioins.co.in) in September 2026, including books not linked from the monthly archive, which were found by trying file addresses that follow the site's naming pattern. The collector sent up to six requests in parallel with no delay and did not check robots.txt at the time." Then fetch `https://www.cioins.co.in/robots.txt` once now and add one sentence on what it says (or that none exists), with the date. Update the datasheet, the Hugging Face card (only if `HF_TOKEN` still works; otherwise list it as pending) and the paper's Ethics section.
4. **Names and contact details in the public corpus:** no change for now; the owner will decide separately. In Ethics, state what the release keeps (names, phone numbers, addresses, emails beside medical conditions) and why (owner's N3 decision), so the paper does not hide it.
5. **Non-payable matcher vocabulary (item 14):** no change; record the four unmatched terms as a limitation.
6. **Care Health documents (item 13):** keep them "unclassified" and say so; P23 stays as written.

## 6. Then

Merge everything to `main`, run the full suite and `scripts/verify_silent_bugs.py`, push, tag, and update `reports/REPORT_REVIEW_RESPONSE.md` section 6 to show what is resolved and what is still open. Report back with the tag and the list of anything still open.
