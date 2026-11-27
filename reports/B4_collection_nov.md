# B4 (27 Nov 2026): more insurer collection, new specs, and a fresh precision sample

Lead stream B4/L7 (lead prompt section 2.7). This file is written in two steps.
The pre-registration below was committed before the field sample was drawn
or any new spec was read.

## Pre-registration of the field-precision sample (committed before drawing)

* **Pool:** every sourced field of every spec written to
  `data/policy_specs/wordings_b4/` by `scripts/parse_b4_wordings.py` (the V1
  parser, unchanged), drawn by `scripts/sample_spec_fields.py` exactly as for
  V1-3: the same field list, list-valued fields element by element, the assumed
  sum insured never sampled.
* **Draw:** n = 50, seed **20261127**, `python scripts/sample_spec_fields.py
  --specs data/policy_specs/wordings_b4 --seed 20261127 --out
  results/b4_field_sample.json`.
* **Judging:** each sampled value is judged right or wrong against the source
  PDF's own page text (the page the evidence names, read in full, not only the
  quoted span), by the agent running this stream. **Agent-checked, not by
  hand**, as V1-3b was. A value is right when the page states that value for
  that field for this policy's base cover; a value read from an optional
  cover, another plan's column, an example, or a different clause is wrong.
* **Report:** k / 50 with a Wilson 95% interval; every wrong item listed with
  the reason. Defects found are not fixed in this stream, so the number stays
  an independent measurement of the parser as it stands.
