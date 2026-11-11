"""Read an insurer's settlement letter or deduction sheet.

Text in, structure out: the amount claimed, the amount paid, and each
deduction with the reason the insurer printed. Deterministic, like the bill
reader, and with the same two rules: a letter whose own figures do not add up
is reported as such and not repaired, and the user confirms what was read
before it is compared with anything.

Each deduction is put in a *category* by the words the insurer used. The
category decides which of the engine's own deductions it is compared with
(``bima.claims.audit``). A deduction whose words fit no category is kept as
``other`` and will come out "unclear": the product does not guess what an
insurer meant.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from ..bills.lines import IDENTIFIER, TRAILING, _num

#: First match wins. "Proportionate deduction on room rent" is proportionate,
#: not room; "co-pay on consumables" is co-pay.
CATEGORY_RULES: tuple[tuple[str, str], ...] = (
    ("proportionate", r"proportionate|proportional|pro[\s\-]?rata|associated\s+medical"),
    ("co_pay", r"co[\s\-]?pay"),
    ("deductible", r"deductible|(?:policy|compulsory|voluntary)\s+excess"),
    ("sum_insured", r"sum\s+insured|exhaust|balance\s+s\.?i\b|\bsi\s+limit"),
    ("sub_limit", r"sub[\s\-]?limit|capping|capped|disease[\s\-]?wise|package\s+limit"),
    # Said outright, "non payable" outranks a room or tariff word that happens
    # to be in the item's own name ("Extra bed charges (non payable item)").
    ("non_payable", r"non[\s\-]?payable|non[\s\-]?medical|not\s+payable|\bnme\b|annexure"),
    ("room", r"room\s+rent|room\s+charge|room\s+categor|room\s+eligib|bed\s+charge|"
             r"excess\s+room|\bicu\s+(?:rent|charge|limit)"),
    ("customary", r"reasonable\s+(?:and|&)\s+customary|\br\s?&\s?c\b|tariff|"
                  r"excess\s+of\s+agreed|as\s+per\s+mou|\bppn\b|\bgipsa\b|"
                  r"hospital\s+discount|\bdiscount\b"),
    ("documents", r"document|not\s+submitted|not\s+enclosed|prescription\s+not|"
                  r"bill\s+not|original"),
    ("not_related", r"not\s+related|unrelated|not\s+justified|not\s+indicated|"
                    r"not\s+medically\s+necessary|not\s+required"),
    ("non_payable", r"consumable|disallowed\s+item|administrative|"
                    r"registration|admission\s+charge|service\s+charge"),
)
_CATEGORY_RX = tuple((c, re.compile(p, re.IGNORECASE)) for c, p in CATEGORY_RULES)

CLAIMED = re.compile(
    r"^\s*(?:total\s+)?(?:amount\s+claimed|claimed\s+amount|claim\s+amount|"
    r"bill(?:ed)?\s+amount|total\s+bill(?:\s+amount)?|gross\s+(?:bill\s+)?amount|"
    r"hospital\s+bill(?:\s+amount)?)\b", re.IGNORECASE)
PAID = re.compile(
    r"^\s*(?:net\s+|total\s+|final\s+)?(?:amount\s+)?(?:settled|approved|sanctioned|"
    r"paid|payable|admissible)(?:\s+amount)?\b|^\s*(?:net\s+)?(?:settlement|approved|"
    r"sanctioned|payable|admissible|paid)\s+amount\b|^\s*amount\s+(?:settled|approved|"
    r"sanctioned|paid|payable)\b", re.IGNORECASE)
TOTAL_DEDUCTED = re.compile(
    r"^\s*(?:total|sum\s+of)\s+(?:deductions?|disallow(?:ed|ance)s?|non[\s\-]?payables?)\b|"
    r"^\s*(?:deductions?|disallowed\s+amount|amount\s+disallowed|amount\s+deducted)\s*"
    r"(?:total)?\s*$|^\s*total\s+amount\s+(?:deducted|disallowed)\b", re.IGNORECASE)
REPUDIATED = re.compile(
    r"repudiat|claim\s+(?:is\s+|stands\s+|has\s+been\s+)?(?:rejected|denied|declined)|"
    r"not\s+admissible|regret\s+(?:our|to\s+inform)", re.IGNORECASE)


def categorise(text: str) -> str:
    for category, rx in _CATEGORY_RX:
        if rx.search(text):
            return category
    return "other"


@dataclass
class InsurerDeduction:
    description: str
    amount: Decimal
    category: str
    reason: str = ""
    source_line: int = 0

    def as_dict(self) -> dict:
        return {"description": self.description, "amount": float(self.amount),
                "category": self.category, "reason": self.reason,
                "source_line": self.source_line}


@dataclass
class Settlement:
    claimed: Decimal | None = None
    paid: Decimal | None = None
    total_deducted: Decimal | None = None
    deductions: list[InsurerDeduction] = field(default_factory=list)
    repudiated: bool = False
    repudiation_text: str = ""
    skipped: list[str] = field(default_factory=list)

    @property
    def sum_of_deductions(self) -> Decimal:
        return sum((d.amount for d in self.deductions), Decimal(0))

    def reconciliation(self) -> dict:
        """Do the letter's own figures agree with each other?"""
        problems = []
        s = self.sum_of_deductions
        if self.total_deducted is not None and abs(s - self.total_deducted) > 1:
            problems.append(
                f"the deductions listed add up to {s:,.2f} but the letter "
                f"prints a total of {self.total_deducted:,.2f}")
        if self.claimed is not None and self.paid is not None:
            implied = self.claimed - self.paid
            if abs(implied - s) > 1:
                problems.append(
                    f"claimed {self.claimed:,.2f} less paid {self.paid:,.2f} is "
                    f"{implied:,.2f}, but the deductions listed add up to "
                    f"{s:,.2f}: {implied - s:+,.2f} is not explained by any "
                    f"listed deduction")
        missing = [name for name, v in (("the amount claimed", self.claimed),
                                        ("the amount paid", self.paid)) if v is None]
        if missing and not problems:
            return {"status": "incomplete", "problems": [],
                    "message": f"The letter does not state {' or '.join(missing)}, "
                               f"so its figures could not be checked against each other."}
        return {"status": "mismatch" if problems else "ok", "problems": problems,
                "message": ("The letter's figures agree with each other."
                            if not problems else
                            "The letter's own figures do not agree: "
                            + "; ".join(problems) + ". Ask the insurer for an "
                            "itemised deduction sheet.")}

    def as_dict(self) -> dict:
        return {
            "claimed": float(self.claimed) if self.claimed is not None else None,
            "paid": float(self.paid) if self.paid is not None else None,
            "total_deducted": (float(self.total_deducted)
                               if self.total_deducted is not None else None),
            "deductions": [d.as_dict() for d in self.deductions],
            "repudiated": self.repudiated,
            "repudiation_text": self.repudiation_text,
            "reconciliation": self.reconciliation(),
            "skipped": self.skipped, "needs_confirmation": True}


def _split_reason(desc: str) -> tuple[str, str]:
    """'Gloves (non payable as per Annexure I)' -> ('Gloves', 'non payable ...')."""
    m = re.match(r"^(.*?)\s*\(([^()]{3,})\)\s*$", desc)
    if m and m.group(1).strip():
        return m.group(1).strip(" :-–"), m.group(2).strip()
    for sep in (" - ", " – ", ": "):
        if sep in desc:
            head, tail = desc.split(sep, 1)
            if head.strip() and tail.strip():
                return head.strip(), tail.strip()
    return desc, ""


def parse_settlement_text(text: str) -> Settlement:
    out = Settlement()
    for n, raw in enumerate(text.splitlines(), start=1):
        line = " ".join(raw.replace("\t", "  ").split())
        if not line:
            continue
        m = TRAILING.match(line)
        if not m:
            if REPUDIATED.search(line) and not out.repudiation_text:
                out.repudiated = True
                out.repudiation_text = line[:300]
            continue
        amount = _num(m.group("amt"))
        desc = re.sub(r"^\d+[.)]\s+", "", m.group("desc").strip(" :-–."))
        if amount is None or not re.search(r"[A-Za-z]", desc) or IDENTIFIER.search(desc):
            continue
        # Totals first: "Total deductions" would otherwise read as a deduction.
        if TOTAL_DEDUCTED.match(desc):
            out.total_deducted = amount
        elif CLAIMED.match(desc):
            out.claimed = amount
        elif PAID.match(desc):
            out.paid = amount
        else:
            what, reason = _split_reason(desc)
            out.deductions.append(InsurerDeduction(
                what, amount, categorise(desc), reason, n))
    if out.repudiated and out.paid is None:
        out.paid = Decimal(0)
    return out
