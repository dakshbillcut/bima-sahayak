"""A6: the rules "My policies" cites, quoted from the primary source.

Two rules, both from the Master Circular on Health Insurance Business
(IRDAI/HLT/CIR/PRO/84/5/2024, 29 May 2024), the file the owner supplied in
``data/manual/irdai/regulations/`` (downloaded 15 Nov 2026; URL in
``SOURCES.txt``, hash in ``MANIFEST.sha256``). Every quote is checked word for
word on its page by ``tests/test_portfolio_rules.py`` when the PDF is on the
machine. Nothing here is from memory.

* **Several health policies on one person** (Chapter I, para 18). For an
  indemnity policy the policyholder picks the policy to claim under; that
  insurer is the primary insurer and, when its cover is less than the
  admissible amount, coordinates "settlement of the balance amount as per the
  policy conditions" with the other insurers. The circular does not say how
  the second policy's conditions apply to the balance, so A6 shows what the
  household gets back as a range, never a single guessed figure
  (``bima.portfolio.check``). For a benefit policy the policyholder "can claim
  from all Insurers under all policies".
* **The grace period** (Chapter I, para 8): fifteen days for monthly
  instalments, thirty for quarterly, half-yearly and annual, with the credits
  protected when the policy is renewed within it. Shown next to each health
  renewal date.

The same multiple-policies rule is repeated, in more detail, in the Master
Circular on Protection of Policyholders' Interests, 2024 (page 122, "Claims in
respect of multiple Policies held by policyholders"); the health circular is
quoted because it is the shorter and is the health business's own circular.

**What is deliberately not here.** No document on disk states an income
multiple for life cover (a full-text search of all 13 regulation PDFs in
``data/manual/irdai/regulations/`` for "times the annual income", "income
multiple", "human life value" and "multiple of income" found nothing, 28 Nov
2026). So the multiple A6 compares life cover against is the user's own number,
and no rule is cited for it.
"""
from __future__ import annotations

SOURCES: dict[str, dict] = {
    "health_business": {
        "title": "Master Circular on Health Insurance Business",
        "ref": "IRDAI/HLT/CIR/PRO/84/5/2024",
        "dated": "2024-05-29",
        "pages": 17,
        "file": "regulations/Master_Circular_on_Health_Insurance_Business_English.pdf",
        "retrieved": "2026-11-15",
        "sha256": ("fdc70264ce307e0c0ead2de442881c90"
                   "7a03a638477c03a7aaf473d3cc139134"),
        "bytes": 962_806,
    },
}

REFS: dict[str, dict] = {
    "multiple_indemnity": {
        "doc": "health_business", "clause": "Chapter I, para 18(a)", "page": 10,
        "quote": (
            "A policyholder can file for claim settlement as per his/her choice "
            "under any policy. The Insurer of that chosen policy shall be treated as "
            "the primary Insurer. In case the available coverage under the said "
            "policy is less than the admissible claim amount, the primary Insurer "
            "shall seek the details of other available policies of the policyholder "
            "and shall coordinate with other Insurers to ensure settlement of the "
            "balance amount as per the policy conditions, without causing any "
            "hassles to the policyholder.")},
    "multiple_benefit": {
        "doc": "health_business", "clause": "Chapter I, para 18(b)", "page": 10,
        "quote": ("On occurrence of the insured event, the policyholders can claim "
                  "from all Insurers under all policies.")},
    "grace_period": {
        "doc": "health_business", "clause": "Chapter I, para 8(a)", "page": 7,
        "quote": (
            "The grace period of fifteen days (where premium is paid on a monthly "
            "instalments) and thirty days (where premium is paid in "
            "quarterly/half-yearly/annual instalments) is available on the premium "
            "due date, to pay the premium.")},
    "grace_period_credits": {
        "doc": "health_business", "clause": "Chapter I, para 8(b)", "page": 7,
        "quote": (
            "If the policy is renewed during grace period, all the credits (sum "
            "insured, No Claim Bonus, Specific Waiting periods, waiting periods for "
            "pre-existing diseases, Moratorium period etc.) accrued under the policy "
            "shall be protected.")},
}

#: Grace days by premium frequency (para 8(a)). "single" has none in the
#: circular's terms; it is not listed.
GRACE_DAYS = {"monthly": 15, "quarterly": 30, "half_yearly": 30, "annual": 30}


def cite(key: str) -> dict:
    ref = REFS[key]
    doc = SOURCES[ref["doc"]]
    return {"document": doc["title"], "ref": doc["ref"], "dated": doc["dated"],
            "file": f"data/manual/irdai/{doc['file']}", "clause": ref["clause"],
            "page": ref["page"], "quote": ref["quote"]}
