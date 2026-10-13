# W5 research add-on: mis-selling red flags in life awards

14 October 2026. Script: `scripts/w5_misselling_flags.py` (no API). Result:
`results/w5_misselling_flags.json`. Design fixed in the script's docstring
before counting. **Descriptive only.**

## Data and filter

- **Scope:** life awards in `awards_recent.jsonl` (2018–2023 releases) that print
  a complaint-type field: **7,450** awards (text-deduplicated).
- **Mis-selling** (the field names mis-selling, mis-sale or misrepresentation):
  **4,248**; **other life complaints** (mostly death-claim
  repudiations): **3,202**.
- **Filter precision:** 50 / 50 on a fixed random sample = **1.00 [0.93, 1.00]**
  (Claude-reviewed, not human). The field is how the complaint was registered,
  not what the Ombudsman found.

## How often each red flag is mentioned

Share of awards whose text mentions the flag's phrases, Wilson 95% interval,
(count); ratio = mis-selling share ÷ other share.

| Red flag (W5 rule family) | Mis-selling awards | Other life awards | Ratio |
|---|---|---|---|
| sold as a deposit or a one-time payment | 43.0% [41.5%, 44.5%] (1,827) | 15.4% [14.2%, 16.7%] (494) | 2.79 |
| guaranteed returns promised | 5.7% [5.1%, 6.5%] (243) | 2.3% [1.8%, 2.9%] (74) | 2.48 |
| premium unaffordable for income | 37.0% [35.6%, 38.5%] (1,573) | 22.9% [21.5%, 24.4%] (733) | 1.62 |
| long premium term or lock-in | 35.9% [34.5%, 37.4%] (1,525) | 22.3% [20.9%, 23.8%] (714) | 1.61 |
| buyer elderly or retired | 14.2% [13.2%, 15.3%] (605) | 10.4% [9.4%, 11.5%] (334) | 1.37 |
| sold by a bank official | 3.1% [2.7%, 3.7%] (134) | 2.3% [1.9%, 2.9%] (75) | 1.35 |
| market-linked product (ULIP) | 11.1% [10.2%, 12.1%] (471) | 12.0% [10.9%, 13.2%] (384) | 0.92 |
| life cover far below premium paid | 0.1% [0.0%, 0.2%] (2) | 0.8% [0.5%, 1.1%] (25) | 0.06 |

The patterns are in the results file (`patterns`). A mention is a phrase in
the award, by either party or the Ombudsman; it is not a finding that the flag
applied.

## Reading

- The flags most over-represented in mis-selling complaints are **the policy
  being presented as a deposit or a one-time payment** (2.8×) and **guaranteed
  returns** (2.5×), followed by **unaffordable premium relative to income** and
  **long premium terms / lock-in** (about 1.6× each), then **an elderly or
  retired buyer** (1.4×). These support the W5 rules on "guaranteed" wording,
  term past a stated age, and premium as a share of income.
- **Market-linked (ULIP) mentions do not distinguish** mis-selling awards
  (0.92×): ULIP status alone is not a red flag in this corpus.
- "Life cover far below premium" is almost never phrased that way (0.1%);
  the W5 rule on minimum cover multiples needs the policy's own figures, not
  award text.
- Outcomes, for context: mis-selling complaints decided for the policyholder
  in 35.7% of 2,154 decided awards; other life complaints 38.8% of 1,550.
  Over half of both groups have no determined outcome.
