"""A1: deduction computation, seven methods.

The headline experiment. Given a policy and an itemised bill, what does the
insurer actually pay? Seven ways of answering, one of which is arithmetic and
six of which are a language model.

    1. llm_direct          ask for the number
    2. llm_cot             ask it to reason step by step first
    3. llm_structured      make it emit each deduction stage as JSON
    4. llm_rag             give it the governing clauses, retrieved
    5. pal                 make it write Python, then execute that
    6. deterministic       the claims engine (the control)
    7. hybrid              engine computes, LLM explains

**Why synthetic claims are the right test set here, despite §5's warning.**
Synthetic *bills* cannot evaluate document extraction, because they have no
layout. But A1 does not test extraction: it is handed a parsed bill and a
parsed policy and asked to do arithmetic. For that, a generated claim is not a
compromise — it is the only test set where the correct answer is known exactly
rather than inferred from an award's prose. The 225 awards that state both a
billed and an awarded figure remain the external check.

**The variance study is the point.** Every method runs five times at
temperature 0. A table showing one model give four different rupee answers to
one claim is more persuasive than any accuracy number, and temperature 0 does
not make a model deterministic — it only makes it greedy.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation

from ..engine.claims import CAP_FIRST, adjudicate, current_stage_order
from ..engine.disease_synonyms import sheet_note
from ..schemas.claim import ClaimInput
from ..schemas.policy_spec import PolicySpec
from .llm import LlmClient

#: Rupee tolerance for "exact match". Insurers round to the rupee, and a
#: one-rupee difference is not a modelling failure.
EXACT_TOLERANCE = Decimal("1.00")

#: Above this relative error the answer is not merely wrong but dangerous:
#: a claimant acting on it would be materially misled.
CATASTROPHIC_THRESHOLD = Decimal("0.10")


#: Policy sheets ``describe_policy`` can render. ``medical`` (the default since
#: 28 Nov 2026) says the specified-disease list and sub-limits match by cited
#: ICD-10 disease group. ``keyword_b3`` is the sheet every B3 run of 11-12 Nov
#: 2026 saw (sub-limits "apply when the diagnosis mentions" their word; no
#: matching rule for the list), kept so that a new arm on the frozen B3 sets
#: sees the same prompt as the arms it is compared with.
SHEETS = ("medical", "keyword_b3")


def describe_policy(spec: PolicySpec, sheet: str = "medical") -> str:
    """Render the policy as the facts a human adjudicator would need."""
    if sheet not in SHEETS:
        raise ValueError(f"unknown policy sheet {sheet!r}; one of {SHEETS}")
    lines = [f"Policy: {spec.product_name} ({spec.insurer})"]

    def val(sourced, fmt=str):
        if sourced is None or sourced.is_missing:
            return "not stated"
        return fmt(sourced.value)

    lines.append(f"Sum insured: {val(spec.sum_insured)}")
    lines.append(f"Deductible: {val(spec.deductible)}")
    if spec.co_pay and not spec.co_pay.is_missing:
        cp = spec.co_pay.value
        lines.append(f"Co-payment: {cp.percent}% ({cp.applies_when})")
        if cp.applies_when.startswith("age_above") and cp.age_threshold is not None:
            lines.append(f"Co-payment applies only if the insured is older than "
                         f"{cp.age_threshold}")
    else:
        lines.append("Co-payment: not stated")
    # Lines below are written only when the field is present, so prompts for
    # claims that never had these terms are unchanged (tests/test_describe_b3.py).
    bonus = spec.cumulative_bonus_pct
    if bonus is not None and not bonus.is_missing and bonus.value:
        lines.append(f"Cumulative bonus: {bonus.value}% of the sum insured, added to the "
                     f"sum insured available this year")

    room = spec.room_rent
    for label, field_ in (("Room rent limit", room.normal_room),
                          ("ICU limit", room.icu)):
        if field_ is None or field_.is_missing:
            lines.append(f"{label}: not stated")
        else:
            limit = field_.value
            if limit.basis.value == "pct_sum_insured":
                lines.append(f"{label}: {limit.percent}% of sum insured per day")
            elif limit.basis.value == "absolute":
                lines.append(f"{label}: Rs {limit.amount:,.0f} per day")
            else:
                lines.append(f"{label}: no limit")

    prop = room.proportionate_deduction_applies
    if prop is None or prop.is_missing:
        lines.append("Proportionate deduction: not stated in the policy")
    elif prop.value:
        exempt = room.proportionate_deduction_excluded_heads
        spared = ("not stated" if exempt is None or exempt.is_missing
                  else ", ".join(exempt.value or []) or "nothing")
        lines.append(
            "Proportionate deduction: APPLIES. If the room charged exceeds the "
            "eligible limit, all associated medical expenses are payable only "
            f"in the ratio (eligible rate / charged rate). Exempt heads: {spared}")
    else:
        lines.append("Proportionate deduction: does not apply")

    for sub in spec.sub_limits.value:
        lim = sub.limit
        cap = (f"{lim.percent}% of sum insured" if lim.basis.value == "pct_sum_insured"
               else f"Rs {lim.amount:,.0f}" if lim.basis.value == "absolute" else "no limit")
        note = sheet_note(sub.name)
        match = (f"applies when the diagnosis mentions '{sub.name}'" if sheet == "keyword_b3" else
                 f"applies when the diagnosis contains '{sub.name}' or is in its cited disease "
                 f"group, not only by the literal word: {note.split(': ', 1)[1]}" if note else
                 f"applies when the diagnosis contains '{sub.name}'; it names no ICD-10 "
                 f"disease group")
        lines.append(f"Sub-limit for {sub.name}: {cap} per hospitalisation, on the amount "
                     f"admissible after room-rent and proportionate deductions ({match})")

    waits = spec.waiting_periods.value
    if waits:
        lines.append("Waiting periods: " + "; ".join(
            f"{w.kind} {w.months} months"
            + (f" ({', '.join(w.applies_to)})" if w.applies_to else "") for w in waits))
        listed = list(dict.fromkeys(c for w in waits for c in w.applies_to))
        notes = [n for n in map(sheet_note, listed) if n]
        if listed and sheet == "medical":
            lines.append(
                "Specified-disease list: a listed condition applies when the diagnosis contains "
                "the listed word or is in its cited disease group (ICD-10, WHO 2019), not only "
                "by the literal word"
                + (": " + "; ".join(notes) if notes else "")
                + ("; other listed words match the diagnosis literally" if len(notes) < len(listed)
                   else ""))
    excl = spec.exclusions.value if spec.exclusions is not None else []
    if excl:
        lines.append("Exclusions listed in the policy: " + "; ".join(
            f"{e.code} {e.title}" if e.code else e.title for e in excl))
    return "\n".join(lines)


def describe_claim(claim: ClaimInput) -> str:
    lines = [
        f"Claim {claim.claim_id}",
        f"Admission {claim.admission_date} to {claim.discharge_date} "
        f"({claim.length_of_stay_days} days)",
        f"Policy first incepted {claim.policy_inception} "
        f"({claim.months_since_inception} months before admission)",
        f"Diagnosis: {claim.diagnosis}",
        f"Room charged at Rs {claim.room_rate_charged:,.0f} per day "
        f"({claim.room_category_occupied})" if claim.room_rate_charged else "",
        f"Insured age {claim.insured_age}, "
        f"pre-existing condition: {claim.is_pre_existing}, "
        f"accident: {claim.is_accident}",
        (f"ICU days: {claim.icu_days} (the whole stay was in ICU; the ICU limit applies)"
         if claim.icu_days else ""),
        (f"Sum insured already used this policy year: Rs {claim.sum_insured_already_used:,.0f}"
         if claim.sum_insured_already_used else ""),
        ("Established facts of the case: the admission falls under "
         + ", ".join(claim.asserted_exclusions) + " (stated in the insurer's letter)"
         if claim.asserted_exclusions else ""),
        "",
        "ITEMISED BILL",
        f"{'description':<44}{'head':<14}{'amount':>12}",
    ]
    for line in claim.lines:
        flag = "  NON-PAYABLE" if line.is_non_payable else ""
        lines.append(f"{line.description[:42]:<44}{line.head.value:<14}"
                     f"{line.amount:>12,.2f}{flag}")
    lines.append(f"{'GROSS TOTAL':<58}{claim.gross_amount:>12,.2f}")
    return "\n".join(row for row in lines if row != "")


SYSTEM = (
    "You are an Indian health insurance claims adjudicator. You compute the "
    "amount an insurer will actually pay on a hospitalisation claim, applying "
    "the policy's terms exactly as written.\n\n"
    "Apply the deductions in this order, which is what Indian TPAs do:\n"
    "  1. remove non-payable items\n"
    "  2. cap the room charge at the eligible rate\n"
    "  3. apply proportionate deduction to associated heads, if the policy "
    "says so and the room limit was breached\n"
    "  4. apply any sub-limits\n"
    "  5. cap at the balance sum insured\n"
    "  6. subtract the deductible\n"
    "  7. apply co-pay to what remains\n\n"
    "Order matters: co-pay before the deductible gives a different answer."
)

#: The same instruction in the wording order, the engine's default since 28 Nov
#: 2026 (owner decision; ``bima.engine.claims``): the deductible and co-pay come
#: off the admissible amount and the result is capped at the balance sum
#: insured. ``SYSTEM`` above is the cap-first text every stored A1 and B3 run
#: saw; it is kept unchanged so those runs can be reproduced, and the frozen B3
#: runners (``scripts/run_b3.py``, ``scripts/run_b3_review.py``) still send it.
SYSTEM_WORDING_ORDER = (
    "You are an Indian health insurance claims adjudicator. You compute the "
    "amount an insurer will actually pay on a hospitalisation claim, applying "
    "the policy's terms exactly as written.\n\n"
    "Apply the deductions in this order, which is the claim-assessment order "
    "Indian policy wordings state:\n"
    "  1. remove non-payable items\n"
    "  2. cap the room charge at the eligible rate\n"
    "  3. apply proportionate deduction to associated heads, if the policy "
    "says so and the room limit was breached\n"
    "  4. apply any sub-limits\n"
    "  5. subtract the deductible\n"
    "  6. apply co-pay to what remains\n"
    "  7. cap the result at the balance sum insured\n\n"
    "Order matters: co-pay before the deductible, or the sum-insured cap "
    "before either, gives a different answer."
)


def system_for(order: str | None = None) -> str:
    """The settlement system prompt for a stage order (``None``: the current
    context's, see ``bima.engine.claims.stage_order``)."""
    order = order or current_stage_order()
    return SYSTEM if order == CAP_FIRST else SYSTEM_WORDING_ORDER

DIRECT = """{policy}

{claim}

What is the final payable amount? Reply with only the number in rupees, no
commas, no currency symbol, no explanation."""

COT = """{policy}

{claim}

Work through the deductions in order, showing each step and its rupee effect.
Then give the final payable amount on the last line, formatted exactly as:

FINAL: <number>"""

STRUCTURED = """{policy}

{claim}

Return a JSON object with exactly these keys:
{{
  "gross": number,
  "non_payable_deduction": number,
  "room_rent_excess": number,
  "proportionate_deduction": number,
  "sub_limit_deduction": number,
  "sum_insured_cap_deduction": number,
  "deductible": number,
  "copay": number,
  "final_payable": number
}}
Use 0 for a stage that does not apply. The stages must sum correctly:
gross minus every deduction equals final_payable."""

PAL = """{policy}

{claim}

Write a Python function `solve()` that computes the final payable amount and
returns it as a float. Use only the standard library. Put the whole answer in
one ```python code block and nothing else. Do not print; return the value."""

#: Five paraphrases per method. Variant 0 is the original wording used in the
#: first A1 run, so those results stay comparable; variants 1-4 vary only the
#: phrasing of the instruction.
#:
#: Prompt sensitivity is reported as a median and a range across these, never
#: as one number. On this task the spread between paraphrases turned out to be
#: comparable to the spread between methods, which is the finding.
PROMPT_VARIANTS: dict[str, list[str]] = {
    "llm_direct": [
        DIRECT,
        """{policy}

{claim}

State the amount the insurer will pay. Answer with the rupee figure alone --
digits only, no commas, no symbol, no words.""",
        """{policy}

{claim}

Settle this claim. Output nothing but the final payable amount as a plain
number.""",
        """{policy}

{claim}

After applying every term of the policy above, how many rupees does the
insurer pay? Give the number and nothing else.""",
        """{policy}

{claim}

Compute the settlement. Your entire reply must be one number: the rupees
payable, with no formatting.""",
    ],
    "llm_cot": [
        COT,
        """{policy}

{claim}

Take the deductions one at a time. For each, say what it is and how many
rupees it removes. When you have finished, put the payable amount on its own
final line in exactly this form:

FINAL: <number>""",
        """{policy}

{claim}

Reason through the settlement step by step, showing the running balance after
each deduction. End your reply with a line of exactly this form:

FINAL: <number>""",
        """{policy}

{claim}

Explain how this claim settles, deduction by deduction, with the rupee effect
of each. Finish with the payable amount on the last line as:

FINAL: <number>""",
        """{policy}

{claim}

Adjudicate this claim in writing. Show each stage and what it costs the
claimant. The last line of your answer must read:

FINAL: <number>""",
    ],
    "llm_structured": [
        STRUCTURED,
        """{policy}

{claim}

Reply with JSON only, using exactly these keys:
{{
  "gross": number,
  "non_payable_deduction": number,
  "room_rent_excess": number,
  "proportionate_deduction": number,
  "sub_limit_deduction": number,
  "sum_insured_cap_deduction": number,
  "deductible": number,
  "copay": number,
  "final_payable": number
}}
Put 0 where a stage is not applicable. The arithmetic must close: the gross
less every deduction equals final_payable.""",
        """{policy}

{claim}

Produce a JSON settlement breakdown with these keys and no others:
{{
  "gross": number,
  "non_payable_deduction": number,
  "room_rent_excess": number,
  "proportionate_deduction": number,
  "sub_limit_deduction": number,
  "sum_insured_cap_deduction": number,
  "deductible": number,
  "copay": number,
  "final_payable": number
}}
A stage that does not apply takes 0. Subtracting every deduction from gross
must give final_payable exactly.""",
        """{policy}

{claim}

Return the settlement as a JSON object. Required keys:
{{
  "gross": number,
  "non_payable_deduction": number,
  "room_rent_excess": number,
  "proportionate_deduction": number,
  "sub_limit_deduction": number,
  "sum_insured_cap_deduction": number,
  "deductible": number,
  "copay": number,
  "final_payable": number
}}
Use 0 for stages that do not arise, and make sure the figures reconcile.""",
        """{policy}

{claim}

Output one JSON object, no prose, with exactly these fields:
{{
  "gross": number,
  "non_payable_deduction": number,
  "room_rent_excess": number,
  "proportionate_deduction": number,
  "sub_limit_deduction": number,
  "sum_insured_cap_deduction": number,
  "deductible": number,
  "copay": number,
  "final_payable": number
}}
Unused stages are 0, and gross minus the deductions must equal
final_payable.""",
    ],
    "pal": [
        PAL,
        """{policy}

{claim}

Write a Python function named `solve()` that returns the payable amount as a
float. Standard library only. Give one ```python block and nothing else --
return the value, do not print it.""",
        """{policy}

{claim}

Express this settlement as code. Define `solve()` returning a float equal to
the rupees payable. Use only the standard library and reply with a single
```python block, no commentary. Return, do not print.""",
        """{policy}

{claim}

Implement `solve()` in Python so that calling it returns the final payable
amount as a float. No imports beyond the standard library. Answer with one
```python block containing the function and nothing more.""",
        """{policy}

{claim}

Encode the adjudication as a Python function `solve()` whose return value is
the payable amount as a float. Standard library only, one ```python block,
no explanation, and return rather than print.""",
    ],
}

#: How many paraphrases each method has.
N_VARIANTS = min(len(v) for v in PROMPT_VARIANTS.values())


FINAL_RE = re.compile(r"FINAL\s*:\s*(?:Rs\.?|INR)?\s*([\d][\d,]*(?:\.\d+)?)", re.I)
NUMBER_RE = re.compile(r"(?:Rs\.?|INR)?\s*([\d][\d,]*(?:\.\d{1,2})?)")


def _to_decimal(raw: str | float | int | None) -> Decimal | None:
    if raw is None:
        return None
    try:
        return Decimal(str(raw).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None


def parse_direct(text: str) -> Decimal | None:
    """Take the last number: models often restate the gross before the answer."""
    matches = NUMBER_RE.findall(text or "")
    return _to_decimal(matches[-1]) if matches else None


def parse_cot(text: str) -> Decimal | None:
    match = FINAL_RE.search(text or "")
    if match:
        return _to_decimal(match.group(1))
    return parse_direct(text)


def parse_structured(payload: dict | None) -> Decimal | None:
    if not isinstance(payload, dict):
        return None
    return _to_decimal(payload.get("final_payable"))


def run_pal(code_text: str) -> tuple[Decimal | None, str | None]:
    """Execute the model's Python in a restricted namespace.

    Executing generated code is the method's definition, not an oversight —
    PAL means "the model writes the program". It runs with no builtins beyond
    arithmetic essentials and no imports, so a wrong answer stays a wrong
    answer rather than becoming a side effect.
    """
    block = re.search(r"```(?:python)?\s*(.+?)```", code_text or "", re.S)
    if block:
        source = block.group(1)
    else:
        # An unterminated fence means the reply hit the token cap mid-code.
        # Salvage what is there: the closing ``` is decoration, not syntax.
        opened = re.search(r"```(?:python)?\s*(.+)", code_text or "", re.S)
        source = opened.group(1) if opened else (code_text or "")
    if "def solve" not in source:
        return None, "no solve() defined"

    # Modules the generated code may import. The prompt tells it to use the
    # standard library, so refusing every import scores the method on the
    # sandbox rather than on its arithmetic — `datetime` for length of stay
    # is the common and entirely legitimate case. Nothing here can touch the
    # filesystem, the network or the process.
    allowed_modules = {
        "datetime", "math", "decimal", "fractions", "statistics",
        "itertools", "functools", "collections", "operator", "re", "json",
        # Private helpers the above import lazily at call time. `_strptime`
        # in particular is pulled in the first time datetime.strptime runs,
        # so refusing it blocks date arithmetic while appearing to allow it.
        "_strptime", "_datetime", "_collections_abc", "_decimal",
        "_functools", "_operator", "_json", "time", "locale", "calendar",
    }

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        root = name.split(".")[0]
        if root not in allowed_modules:
            raise ImportError(f"import of {name!r} is not permitted in PAL sandbox")
        return __import__(name, globals, locals, fromlist, level)

    # Generous on pure-computation builtins, empty of anything that touches
    # the outside world. Earlier passes omitted `next` and then `__import__`
    # and scored PAL as failing on claims where the generated code was
    # correct — each time reporting a limitation of the sandbox as a
    # limitation of the method.
    safe_builtins = {
        "__import__": guarded_import,
        "abs": abs, "min": min, "max": max, "round": round, "sum": sum,
        "len": len, "range": range, "float": float, "int": int,
        "sorted": sorted, "enumerate": enumerate, "zip": zip, "list": list,
        "dict": dict, "set": set, "tuple": tuple, "bool": bool, "str": str,
        "next": next, "iter": iter, "map": map, "filter": filter,
        "any": any, "all": all, "reversed": reversed, "divmod": divmod,
        "pow": pow, "format": format, "isinstance": isinstance,
        "print": lambda *a, **k: None,   # swallow prints; we want the return
    }
    namespace: dict = {"__builtins__": safe_builtins}
    try:
        exec(compile(source, "<pal>", "exec"), namespace)  # noqa: S102
        result = namespace["solve"]()
    except Exception as err:  # noqa: BLE001 - generated code, anything can happen
        return None, f"{type(err).__name__}: {str(err)[:70]}"
    return _to_decimal(result), None


@dataclass
class MethodResult:
    method: str
    claim_id: str
    predicted: float | None
    truth: float
    abs_error: float | None
    rel_error: float | None
    exact: bool
    catastrophic: bool
    error: str | None = None
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    raw: str = ""


def score(method: str, claim_id: str, predicted: Decimal | None,
          truth: Decimal, *, error: str | None = None,
          cost: float = 0.0, latency: float = 0.0,
          raw: str = "") -> MethodResult:
    if predicted is None:
        return MethodResult(method, claim_id, None, float(truth), None, None,
                            False, True, error or "no number parsed",
                            cost, latency, raw[:400])
    abs_err = abs(predicted - truth)
    rel_err = abs_err / truth if truth else Decimal(0)
    return MethodResult(
        method=method, claim_id=claim_id, predicted=float(predicted),
        truth=float(truth), abs_error=float(abs_err), rel_error=float(rel_err),
        exact=abs_err <= EXACT_TOLERANCE,
        catastrophic=rel_err > CATASTROPHIC_THRESHOLD,
        error=error, cost_usd=cost, latency_ms=latency, raw=raw[:400],
    )


def ground_truth(spec: PolicySpec, claim: ClaimInput) -> Decimal:
    """The deterministic engine's answer, which is correct by construction."""
    return adjudicate(spec, claim).payable_amount


@dataclass
class A1Summary:
    method: str
    n: int
    exact_rate: float
    #: None when nothing parsed. Zero would read as a perfect score sitting
    #: next to a 100% catastrophic rate, which is how an arm that returned
    #: empty text on all 36 calls came out looking like the best arm in the
    #: table. "No data" and "no error" must not render the same.
    mae: float | None
    median_abs_error: float | None
    catastrophic_rate: float
    parse_failure_rate: float
    mean_cost_usd: float
    mean_latency_ms: float
    #: Standard deviation of the predicted amount across repeats of the same
    #: claim. Nonzero at temperature 0 is the finding; None means there were
    #: never two parsed answers to compare.
    answer_std_mean: float | None = None
    max_answer_spread: float | None = None
    distinct_answers_max: int | None = None
    results: list[dict] = field(default_factory=list)


def summarise(method: str, results: list[MethodResult]) -> A1Summary:
    import statistics

    n = len(results)
    parsed = [r for r in results if r.predicted is not None]
    errs = [r.abs_error for r in parsed]

    by_claim: dict[str, list[float]] = {}
    for r in parsed:
        by_claim.setdefault(r.claim_id, []).append(r.predicted)

    stds, spreads, distinct = [], [], []
    for values in by_claim.values():
        if len(values) > 1:
            stds.append(statistics.pstdev(values))
            spreads.append(max(values) - min(values))
            distinct.append(len(set(round(v, 2) for v in values)))

    return A1Summary(
        method=method, n=n,
        exact_rate=sum(r.exact for r in results) / n if n else 0.0,
        mae=sum(errs) / len(errs) if errs else None,
        median_abs_error=statistics.median(errs) if errs else None,
        catastrophic_rate=sum(r.catastrophic for r in results) / n if n else 0.0,
        parse_failure_rate=(n - len(parsed)) / n if n else 0.0,
        mean_cost_usd=sum(r.cost_usd for r in results) / n if n else 0.0,
        mean_latency_ms=sum(r.latency_ms for r in results) / n if n else 0.0,
        answer_std_mean=sum(stds) / len(stds) if stds else None,
        max_answer_spread=max(spreads) if spreads else None,
        distinct_answers_max=max(distinct) if distinct else None,
        results=[asdict(r) for r in results],
    )


def prompt_for(method: str, spec: PolicySpec, claim: ClaimInput,
               variant: int = 0, sheet: str = "medical") -> str:
    """The rendered prompt for one method and one paraphrase (``sheet``: see SHEETS)."""
    variants = PROMPT_VARIANTS[method]
    template = variants[variant % len(variants)]
    return template.format(policy=describe_policy(spec, sheet),
                           claim=describe_claim(claim))


def max_tokens_for(method: str) -> int:
    """The output ceiling for one method. See run_llm_method for why these
    are generous."""
    return {"llm_direct": 1_000, "llm_cot": 4_000,
            "llm_structured": 3_000, "pal": 8_000}[method]


def parse_for(method: str, response) -> tuple[Decimal | None, str | None]:
    """Parse one response according to its method."""
    if method == "llm_direct":
        return parse_direct(response.text), None
    if method == "llm_cot":
        return parse_cot(response.text), None
    if method == "llm_structured":
        return parse_structured(response.json()), None
    return run_pal(response.text)


def run_llm_method(client: LlmClient, method: str, spec: PolicySpec,
                   claim: ClaimInput, truth: Decimal,
                   variant: int = 0) -> MethodResult:
    """One LLM arm on one claim."""
    import time

    prompt = prompt_for(method, spec, claim, variant)

    # PAL has to restate the whole bill as data before it can compute, so it
    # needs far more room than the reasoning arms. At 1,800 tokens its code
    # was being truncated mid-function and scored as a syntax error.
    #
    # These caps are deliberately generous, because max_tokens is a ceiling
    # and not a target: a non-reasoning model still stops at its natural
    # stopping point and the extra headroom costs nothing. A reasoning model
    # spends the budget on hidden tokens first, so a tight ceiling measures
    # the ceiling rather than the method — at 250 tokens every gpt-5-nano arm
    # returned empty content on all 36 calls and scored 0%. Brevity is the
    # prompt's job, not the cap's.
    max_tokens = max_tokens_for(method)

    start = time.perf_counter()
    response = client.complete(
        prompt, system=system_for(),
        max_tokens=max_tokens,
        temperature=0.0,
        json_mode=(method == "llm_structured"),
    )
    latency = (time.perf_counter() - start) * 1000

    if not response.ok:
        return score(method, claim.claim_id, None, truth,
                     error=response.error, latency=latency)

    predicted, err = parse_for(method, response)

    return score(method, claim.claim_id, predicted, truth, error=err,
                 cost=response.cost_usd, latency=latency, raw=response.text)
