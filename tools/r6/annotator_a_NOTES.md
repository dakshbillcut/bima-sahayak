# R6 annotator A: how `annotator_a.json` was made

- **Who:** Claude, in the owner's Cowork session (16 Nov 2026), at the owner's request (checklist item C9). Not one of the build agents.
- **Independence:** read only the 25 PDFs listed in `ANNOTATOR_A_INSTRUCTIONS.md`, `docs/POLICYSPEC_ANNOTATION_GUIDE.md` and these instructions. Did not open `annotator_b.json`, any `data/processed` file or any parser output.
- **Method:** each PDF converted to page-marked text with `pdftotext` (reading order, poppler). Five helper sessions, five policies each, filled the 15 guide fields with a verbatim quote and page number. Every quote was checked by a script against that page's text (whitespace collapsed, case ignored); all quotes pass.
- **Output:** one JSON list of 25 objects in the guide's format, in the order of the instructions. 240 of 375 values filled; 135 "unknown".
- **Empty quotes:** 27 values have no quote because there is nothing to quote: co-pay recorded as 0 / "none" where the policy has no co-pay clause, and cataract "none" where no sub-limit exists. The guide's checker will treat these as unknown; read them as "not stated, so none".

## Things Track B should know

1. **Four of the 25 are not hospitalisation policies:** p02 Care Group Secure (group personal accident), p03 Niva Bupa Saral Suraksha Bima (personal accident), p04 `Policy_Wordings_9748ec0ecc.pdf` (Oriental drone insurance, not health), p08 Care Secure (personal accident). Almost every field is unknown for them. The selection or the health classifier let them through.
2. **Values only in the schedule:** several wordings defer room rent, ICU, PED waiting, pre/post days or co-pay percent to a Policy Schedule or Product Benefit Table that the PDF doesn't include (p01, p05, p06, p07, p09, p13, p18, p23). These are unknown, not missing reads.
3. **Values outside the guide's formats:** room limits stated as a category ("Single Private AC room" p24, "single private room" p06, "shared room" p20) or as a percent of the deductible (p12 top-up: 1% and 2% of deductible). Recorded as stated.
4. **Judgement calls, per the guide's lowest-sum-insured rule:** p13 room Rs 2,000 and cataract Rs 12,000 per eye (Rs 2 lakh plan); p20 Protect plan; p21 Silver plan; p22 Premium plan; p18 cataract Rs 40,000 per eye (Zone I, plan assumed lowest).
5. **Co-pay conditions the guide's list doesn't cover:** room-upgrade co-pay (p11, Variant 2023 only), non-network co-pay (p22), zone co-pays alongside voluntary ones (p21, p25). One condition was recorded per policy; the quote shows which.
6. **Mixed waiting-period lists:** where specified-disease lists mix 12, 24 and 36 or 48 months (p01, p07, p12, p22), one value was recorded and the quote shows it.
