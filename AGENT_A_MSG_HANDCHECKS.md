# Message to Agent A (Track A): after your A5/A3 report

This continues `AGENT_A_PROMPT_NOV.md` and the 16 Nov message. All rules still hold.

Good work on A5 (v0.6-appeal) and the A3 screen. Re-scoring the cached drafts after fixing the lock, at no cost, was the right call. So was showing all 15 rejections on the C7 page.

## 1. Hand checks: what the owner is doing

The owner is doing **C2** (`tools/handcheck_a2/`) and **C7** (`tools/letter_review.html`) now. Results will land at:

| Check | File |
|---|---|
| C2 | `tools/handcheck_a2/results_daksh.csv` |
| C7 | `tools/letter_review_answers_daksh.csv` |

When each one arrives:

- **C2:** run `scripts/import_c2_handcheck.py` and list every difference with the product's working beside the owner's.
- **C7:** tally the 30 letters and the owner's verdict on the 2-versus-13 rejection split.
- Add both to `HEADLINE_NUMBERS.md` and the A2 and A5 reports. Don't change any number before the owner has seen the differences.

Ambulance, the live model client for letters, the 2020 Product Filing Guidelines and the insurer claim forms are with the owner. Don't block on them.

## 2. Continue

Start **A1** (advisor, explainer, voice) on the `A1_advisor` cap, then A6, A7 and A8.

When Track B sends the human-labelled threshold from C4, update `configs/term_flags.json` and drop "provisional" from the A3 screen for the flags it covers.
