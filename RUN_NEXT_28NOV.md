# Lead agent: what to do next (owner, 28 Nov)

Do these in order. All rules in `AGENT_LEAD_PROMPT.md` still hold.

1. **Finish the build.**
   - Merge `lead/integ` into `main` (suite, ruff, bug reverts green), push.
   - A8 part 2: clean-unpack check of `dist/bima-laptop.zip`, then the final tag.
   - Small open items from PROGRESS: restate A3 market flags on the 110; the line on the 2020 guideline in `docs/REGULATORY_FINDINGS.md` §5 and `reports/A0b_engine_rules.md`; re-price the B7 letters v2.
   - Claim 00003 (C3, medical sub-limit): both authors' notes already give Rs 45,000. Treat that as confirmed unless you find a reason not to, and say so in the record.
2. **Respond to the report review.** Work through `REPORT_REVIEW_PROMPT.md` together with `REPORT_REVIEW_ADDENDUM.md`. The submitted report (pages 7 to 23) is `docs/paper/end_sem/Bima_Sahayak_Report_Pages_7-23.pdf`; there is no LaTeX source in the repository, so give paper changes as exact old text and new text. API cap for this work: $25, new cap `R_review`. GPU runs need no approval.
3. **Report back** as both files ask, then push. Put the response log, viva sheet and terminology table in `reports/REPORT_REVIEW_RESPONSE.md`.
