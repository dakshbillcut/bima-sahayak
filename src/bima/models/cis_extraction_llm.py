"""A2: LLM extraction of PolicySpec fields from a CIS.

The rung above the regex/layout baseline, which fills **18%** of the product-
rule fields across 77 real health CIS. That baseline is not weak because the
tables fail to extract — ``pdfplumber`` recovers tables from 100% of the
documents — but because the mandated CIS template is followed loosely enough
that row labels and value formats vary widely between insurers. Matching
labels lexically is exactly the wrong tool for that, which is what makes this
comparison worth running.

Scored only on **product-rule** fields. A CIS states the room-rent basis, the
co-pay and the waiting periods; it does not state the sum insured, which lives
on the policy schedule. Scoring an extractor on a field the document cannot
contain measures nothing.

Constrained decoding is requested via JSON mode, so schema validity should be
near 100% by construction and any failure is worth reporting rather than
silently retrying away.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .llm import LlmClient

#: The fields a CIS can answer. Matches PolicySpec.RULE_FIELDS so the LLM arm
#: and the regex baseline are scored on identical ground.
SCHEMA_FIELDS = {
    "co_pay_percent": "number or null — percentage of the claim the insured bears",
    "co_pay_applies_when": "string or null — 'always', 'age_above_N', 'zone_mismatch'",
    "room_rent_basis": "string or null — 'absolute', 'pct_sum_insured' or 'no_limit'",
    "room_rent_amount": "number or null — rupees per day when basis is absolute",
    "room_rent_percent": "number or null — percent of sum insured when basis is pct",
    "icu_basis": "string or null — same vocabulary as room_rent_basis",
    "icu_amount": "number or null",
    "icu_percent": "number or null",
    "proportionate_deduction_applies": "true, false or null",
    "pre_hospitalisation_days": "integer or null",
    "post_hospitalisation_days": "integer or null",
    "day_care_covered": "true, false or null",
    "ayush_covered": "true, false or null",
    "initial_waiting_months": "integer or null — the Excl03 bar, usually 1",
    "ped_waiting_months": "integer or null — the Excl01 bar, 24 to 48",
    "specific_disease_waiting_months": "integer or null — the Excl02 bar, usually 24",
}

SYSTEM = (
    "You extract structured facts from Indian health insurance Customer "
    "Information Sheets. You return JSON only.\n\n"
    "The single most important rule: **use null when the document does not "
    "state something.** A CIS routinely says 'refer to your policy schedule' "
    "or leaves a field blank, and that is a real answer, not a gap to fill. "
    "Never infer a value from what is typical in the market, and never carry "
    "a number over from a different row. A wrong number is far worse than a "
    "null, because a claim will be computed from it."
)

PROMPT = """Extract the following fields from this Customer Information Sheet.

Return a single JSON object with exactly these keys:

{schema}

Rules:
- Use null for anything the document does not state.
- Amounts in rupees as plain numbers: "Rs. 5,000" becomes 5000.
- "1% of Sum Insured" means room_rent_basis="pct_sum_insured", room_rent_percent=1.
- "Rs 5000 per day" means room_rent_basis="absolute", room_rent_amount=5000.
- "No capping" or "up to Sum Insured" means basis="no_limit".
- Convert waiting periods to months: "4 years" becomes 48, "30 days" becomes 1.
- proportionate_deduction_applies is true only if the document says that
  exceeding the room limit reduces OTHER charges too, not merely that a room
  limit exists.

DOCUMENT:
{document}
"""


@dataclass
class ExtractionResult:
    doc_id: str
    insurer: str
    filename: str
    fields: dict = field(default_factory=dict)
    schema_valid: bool = False
    filled: int = 0
    error: str | None = None
    cost_usd: float = 0.0
    prompt_tokens: int = 0


def build_prompt(text: str, *, max_chars: int = 60_000) -> str:
    schema = "\n".join(f'  "{k}": {v}' for k, v in SCHEMA_FIELDS.items())
    # A CIS is short; truncation should almost never fire. Keep the head,
    # where the mandated table lives.
    return PROMPT.format(schema=schema, document=text[:max_chars])


def validate(payload: dict | None) -> tuple[bool, dict]:
    """Check the reply against the schema without being pedantic about types.

    A model returning "5000" as a string for an amount has extracted the fact
    correctly; failing it would measure formatting, not extraction.
    """
    if not isinstance(payload, dict):
        return False, {}

    cleaned: dict = {}
    for key in SCHEMA_FIELDS:
        value = payload.get(key)
        if value in ("", "null", "N/A", "NA", "not stated", "Not Stated"):
            value = None
        if isinstance(value, str) and key.endswith(("_percent", "_amount", "_days",
                                                    "_months")):
            stripped = value.replace(",", "").replace("Rs.", "").replace("Rs", "").strip()
            try:
                value = float(stripped) if "." in stripped else int(stripped)
            except ValueError:
                value = None
        cleaned[key] = value

    # Valid if every mandated key is present, whatever its value.
    return set(payload) >= set(SCHEMA_FIELDS), cleaned


#: Fields that count towards "filled", mirroring PolicySpec.RULE_FIELDS so the
#: LLM arm and the regex baseline are scored on identical ground.
SCORED = [
    "co_pay_percent", "room_rent_basis", "icu_basis",
    "proportionate_deduction_applies", "pre_hospitalisation_days",
    "post_hospitalisation_days", "day_care_covered", "ayush_covered",
]

#: Waiting periods, reported separately. The regex baseline stores these in a
#: list field rather than as scalars, so they are outside the like-for-like
#: comparison — but the LLM fills them reliably and hiding that would
#: understate what it actually recovers.
EXTRA_SCORED = [
    "initial_waiting_months", "ped_waiting_months",
    "specific_disease_waiting_months",
]


def extract_one(client: LlmClient, text: str, *, doc_id: str, insurer: str,
                filename: str) -> ExtractionResult:
    response = client.complete(
        build_prompt(text), system=SYSTEM, max_tokens=1_200,
        temperature=0.0, json_mode=True,
    )
    if not response.ok:
        return ExtractionResult(doc_id=doc_id, insurer=insurer, filename=filename,
                                error=response.error)

    valid, cleaned = validate(response.json())
    filled = sum(1 for key in SCORED if cleaned.get(key) is not None)
    return ExtractionResult(
        doc_id=doc_id, insurer=insurer, filename=filename, fields=cleaned,
        schema_valid=valid, filled=filled, cost_usd=response.cost_usd,
        prompt_tokens=response.prompt_tokens,
        error=None if valid else "schema incomplete",
    )


def save(results: list[ExtractionResult], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
    return path
