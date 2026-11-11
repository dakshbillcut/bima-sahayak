# R6 annotator B prompt (Gemini 2.5 Flash via OpenRouter, temperature 0, JSON mode)

Source: `scripts/run_r6_annotator_b.py`. User message = the guide `docs/POLICYSPEC_ANNOTATION_GUIDE.md`, then
`Policy file: <name>`, then the PDF text page by page (`=== PAGE n ===`, cut at 400,000 characters), then
`Return the JSON object for this policy, with all 15 fields.`

System: `You annotate Indian health insurance policy wordings exactly as instructed. Reply with JSON only.`
