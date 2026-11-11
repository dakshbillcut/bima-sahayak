# B3 settlement prompts

The A1 prompts and SYSTEM prompt of `src/bima/models/deduction_a1.py` (variant 0 of each method; see
`docs/prompts/` for A1), unchanged. The policy and claim are rendered by `describe_policy` / `describe_claim`,
which since 11 Nov 2026 also state, **only when present**: age-gated co-pay, cumulative bonus, sub-limits
("Sub-limit for X: ... per hospitalisation, on the amount admissible after room-rent and proportionate
deductions (applies when the diagnosis mentions 'X')"), specified-disease lists, listed exclusions, ICU days,
prior sum-insured use, and asserted exclusion facts. October prompts are byte-identical (pinned by
`tests/test_describe_b3.py`).
