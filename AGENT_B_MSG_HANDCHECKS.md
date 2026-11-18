# Message to Agent B (Track B): hand checks

This continues `AGENT_B_PROMPT_NOV.md` and the 16 Nov message. All rules still hold.

## 1. C9 is done: R6 annotator A exists

Claude, in the owner's Cowork session, ran annotator A on all 25 policies. It did not see `annotator_b.json`, any `data/processed` file or any parser output.

- **Output:** `C:\Users\dc163\Desktop\bima-sahayak\tools\r6\annotator_a.json`, in the guide's format, in the instruction order.
- **Method notes:** `annotator_a_NOTES.md`, next to it.

The file is in Track A's checkout, untracked. Copy it into `tools/r6/` in your checkout and commit it with the notes. Every quote was checked against `pdftotext` page text. 240 of 375 values are filled.

There are 27 values with an empty quote and null page. These are co-pay 0 / "none" where a policy has no co-pay clause, and cataract "none" where there is no sub-limit. Your quote checker will treat them as unknown. In the R6 comparison, report agreement both ways: treating them as unknown, and treating them as "none".

**Findings to act on:**

1. **Four of the 25 selected wordings aren't hospitalisation policies:**
   - p02 Care Group Secure (personal accident)
   - p03 Niva Bupa Saral Suraksha Bima (personal accident)
   - p04 `Policy_Wordings_9748ec0ecc.pdf` (an Oriental drone policy)
   - p08 Care Secure (personal accident)

   Report R6 with and without them. Then check how many of the 133 parsed "health" specs have the same problem, and report the number. If it is more than a handful, ask before changing any headline.
2. Room limits are sometimes stated as a category ("single private room") or as a percentage of the deductible (top-up p12). Decide how the comparison scores these and write the rule down before running it.

**Next:** build the C1 page now. Show every field where the two annotators disagree, plus 20 fields where they agree, each with both quotes and the page, so the owner can pick the right value or "not stated". Use the same offline, single-file style as the other kits, with an Export CSV button. Then report per-field precision and recall, with intervals.

## 2. Owner decision: essential hand checks only

The owner and Amey will do C1, C2, C3, C4 and C7. **C5 (A3 label check), C6 (detector re-check) and C8 (precedent relevance) are dropped.**

- Record each of the three as a limitation in `docs/LIMITATIONS.md` and `docs/PAPER_FACTS.md`:
  - A3 label noise is unmeasured.
  - Detector precision for D3 and D4 stays withdrawn; D1 and D2 are builder-checked only.
  - B1 relevance is a proxy only.
- Keep the kits in the repo as future work. Don't spend more time on them.

## 3. Where the results will land, and what to do then

| Check | Files | Then |
|---|---|---|
| C3 | `tools/handcalc/results_daksh.csv`, `tools/handcalc/results_amey.csv` | `scripts/import_handcalc.py`: agreement with the engine and between the two people (kappa on exact match and on within ₹1), every disagreement listed for joint adjudication |
| C4 | `tools/term_review/term_labels_Daksh.csv`, `tools/term_review/term_labels_Amey.csv` | Cohen's kappa per flag; adjudicate; B6 test score on the 300; the threshold at 0.80 precision; the LLM zero-shot baseline (inside the $1.46 left in `B6_termrisk`). Hand Track A the new threshold for `configs/term_flags.json` |

The files arrive in Track A's checkout. Copy them into yours.

Run nothing that reveals the engine's or the other person's answers until **both** files for a check are present. Then add the results to `HEADLINE_NUMBERS.md` and `PAPER_FACTS.md`.

## 4. Report back

Answer these in your next report:

- The C1 page path.
- R6 agreement before the owner's review.
- How many of the 133 specs are not hospitalisation products.
- The text of the three limitation entries.
