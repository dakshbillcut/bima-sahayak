# V1 coverage scores with each policy's own exclusions (16 Nov 2026)

Owner's decision of 16 November 2026: the V1 coverage score applies each policy's
own exclusions (`src/bima/scoring/scores.py`, `coverage()`). Before, every scored
policy was built with an empty exclusion list (`reports/A0_engine_fixes.md` §5).

Baseline: `scripts/run_policy_scores.py` on `1ad92e9` (Track B's parser fixes in,
exclusions not applied), which reproduced the committed `results/v1_scores.json`
exactly (0 of 133 coverage or clarity scores moved). After: the same script with
the change. Every move is the basket's maternity claim repudiated under Excl18.

| Insurer | Product | UIN | doc_id | Before | After | Change |
|---|---|---|---|---:|---:|---:|
| care_health | Care Plus | CHIHLIP22047V012122 | `a8d3fe2acd658891` | 80.00 | 71.60 | -8.40 |
| care_health | Senior Health Advantage | CHIHLIP22223V012122 | `02aa51777a8769d0` | 80.00 | 71.60 | -8.40 |
| care_health | Senior Health Advantage | CHIHLIP22223V012122 | `2ad1216c9c81bd7d` | 80.00 | 71.60 | -8.40 |
| care_health | Super Mediclaim | RHIHLIP21374V022021 | `a52f33cc10034bfe` | 80.00 | 71.60 | -8.40 |
| care_health | Supreme Enhance | CHIHLIP25036V012425 | `f7c50e9fa20abaf2` | 80.00 | 71.60 | -8.40 |
| care_health | Ultimate Joy | CHIHLIP27060V012627 | `28c0b6b96e4dc26e` | 80.00 | 71.60 | -8.40 |
| star_health | Special Care Gold | SHAHLIP23182V012223 | `d6b8e0206cd1e4a6` | 80.00 | 71.60 | -8.40 |
| star_health | Star Women Care Insurance | SHAHLIP23132V022223 | `5cc0527f00713c97` | 80.00 | 71.60 | -8.40 |
| star_health | Classic Group Health Insurance | SHAHLGP21239V022021 | `3c4b3caf0b9f02ae` | 84.10 | 75.80 | -8.30 |
| star_health | SGHI Gold For Bank Customers | SHAHLGP21058V022021 | `ee9fb17e9ff7051b` | 84.10 | 75.80 | -8.30 |
| star_health | Star Net Plus | SHAHLGP21267V022021 | `a8c45d23cf55f1c0` | 84.10 | 75.80 | -8.30 |
| care_health | Care Heart | CHIHLIP26053V032526 | `c7129fd19a356f30` | 72.00 | 64.50 | -7.50 |
| star_health | Medi Classic Insurance Individual | SHAHLIP26047V092526 | `1037793484539a87` | 72.00 | 64.50 | -7.50 |
| star_health | Star Health Assure Insurance | SHAHLIP26048V032526 | `9b577e1226bbfde5` | 72.00 | 64.50 | -7.50 |
| star_health | Star Health Gain Insurance | SHAHLIP21262V032021 | `8db797e6df61f22d` | 64.00 | 57.30 | -6.70 |
| star_health | Star Micro Rural and Farmers Care | no UIN | `fc7bc8757c2eed81` | 64.00 | 57.30 | -6.70 |
| star_health | Super Surplus Insurance | SHAHLIP22035V062122 | `b81e13bcce9f0663` | 67.50 | 60.80 | -6.70 |
| star_health | Senior Citizens Red Carpet | SHAHLIP26041V082526 | `3d5d8c4624e7e261` | 56.00 | 50.10 | -5.90 |
| care_health | Ultimate Care | CHIHLIP27063V012627 | `9adc5eb689f0c9da` | 51.80 | 46.80 | -5.00 |
| care_health | Ultimate Care | CHIHLIP25044V012425 | `a273ce33a0dd1cc5` | 51.80 | 46.80 | -5.00 |
| niva_bupa | Health Premia | MAXHLIP21176V022021 | `15126ef2694a65ce` | 41.40 | 37.40 | -4.00 |
| niva_bupa | Health Premia | MAXHLIP21176V022021 | `4cac748cb130ac53` | 41.40 | 37.40 | -4.00 |
| niva_bupa | Heart Beat | NBHHLIP23113V072223 | `b54af2ed017bbeda` | 41.40 | 37.40 | -4.00 |
| niva_bupa | Heartbeat | MAXHLIP21175V062021 | `32629c317b812672` | 41.40 | 37.40 | -4.00 |

**24 of 35 moved.** The 11 that did not either list no Excl18 or carry a
maternity waiting period (maternity covered once served).

| Summary | Before | After |
|---|---:|---:|
| Mean coverage | 65.39 | 60.63 |
| Range | 41.4 – 84.1 | 37.4 – 84.1 |
| Distinct scores | 8 | 12 |
| Kendall tau-b v. basket B | +0.976 | +0.930 |

Reproduce: `python scripts/run_policy_scores.py`.
