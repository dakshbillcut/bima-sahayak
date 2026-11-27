# A1 advisor: steps 2 and 3, and the number-word fix

Written 27-28 Nov 2026 on branch `lead/a1-advisor`. Design: `docs/ADVISOR.md`
(sections 1-6 of 19 Nov; section 7, clarifications, committed before any fit
report was computed). Synthetic profiles and dialogues only; no personal data.

## 5. Pilot projection (written before any paid call)

Development calls only, cap `A1_advisor` ($40; $0.0147 spent on 26 Nov for
the voice evaluation, recorded in the `Desktop/bima-sahayak` ledger; the shared
ledger at `BIMA_SPEND_LEDGER` shows $0 for this cap).

* **What runs:** `scripts/pilot_a1_turn.py`: 3 synthetic dialogues, 9 turns,
  on `claude-haiku-5-5` (effort low), and the same 9 on `claude-sonnet-5-5`.
* **Per call:** system prompt and tools about 1,300 tokens, the profile about
  600, a fit-summary tool result about 3,500; so about 5,000 input tokens and
  at most 800 output (thinking included) per call; at most 4 calls a turn
  (tool rounds plus one regeneration).
* **Projection:** Haiku 5.5 ($0.10 / $0.50 per M): about $0.001 a call, $0.004
  a turn, **$0.04** for 9 turns. Sonnet 5.5 ($2 / $10 per M): about $0.018 a
  call, $0.07 a turn, **$0.65** for 9 turns. Total about **$0.70**. The script
  stops at $1.00 spent; the ledger refuses any call beyond the cap.
