# PolicySpec annotation guide (R6 silver set)

For each policy wording, fill every field below **from the document alone**.
Every value must come with a **verbatim quote** (copied exactly, at least the
words that state the value) and the **page number** where the quote is. If
the document does not state a field, the value is `"unknown"`, with no quote.
Do not infer from other policies, from regulations, or from what is usual.

| Field | Type | What to record |
|---|---|---|
| `co_pay_percent` | number | co-payment percentage on admissible claims (0 if none stated as applying to all claims) |
| `co_pay_condition` | text | when the co-pay applies: 'always', 'age above N', 'zone', 'voluntary', or 'none' |
| `room_rent_limit` | text | normal room limit per day: 'N% of sum insured', 'Rs N', or 'no limit' |
| `icu_limit` | text | ICU limit per day: 'N% of sum insured', 'Rs N', or 'no limit' |
| `proportionate_deduction` | bool | do associated expenses reduce proportionately when the room limit is exceeded? |
| `proportionate_exempt_heads` | text | heads exempt from proportionate deduction, comma-separated (e.g. pharmacy, consumables, implants) |
| `initial_waiting_days` | number | initial waiting period in days (30 if '30 days') |
| `ped_waiting_months` | number | pre-existing disease waiting period in months |
| `specific_disease_waiting_months` | number | specified disease/procedure waiting period in months |
| `maternity_waiting_months` | number | maternity waiting period in months, or 'not covered' |
| `pre_hospitalisation_days` | number | days of pre-hospitalisation expenses covered |
| `post_hospitalisation_days` | number | days of post-hospitalisation expenses covered |
| `day_care_covered` | bool | are day-care procedures covered? |
| `ayush_covered` | bool | is AYUSH treatment covered? |
| `cataract_sub_limit` | text | cataract sub-limit, e.g. 'Rs 40,000 per eye', or 'none' |

Rules:
1. **Base product terms only.** If a value differs by plan or sum insured,
   record the one for the **lowest sum insured** of the base plan, and say so
   in the quote's surroundings.
2. **Optional covers and add-ons do not count** unless they are part of the base policy.
3. **Percentages** as `"N% of sum insured"`; **rupees** as `"Rs N"`; **days and months** as numbers.
4. **When two clauses disagree**, record the one in the operative section (not the definitions) and quote it.
5. **Output one JSON object per policy**, exactly in this format:

```
{
  "file": "<the PDF file name>",
  "fields": {
    "<field>": {"value": <value or "unknown">, "quote": "<words copied exactly from the PDF>", "page": <page number>},
    ...
  }
}
```

A script checks every quote against the PDF's text on the stated page.
Values whose quote is not found, or whose value is not in the quote, are
treated as unknown.
