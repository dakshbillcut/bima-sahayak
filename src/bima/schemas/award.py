"""Structured Insurance Ombudsman award record.

Awards are the closest thing to claim-level ground truth that exists anywhere:
no claim-level denial dataset has been published in any country. Each award
states what was billed, what the insurer deducted, what the ombudsman held,
and why. That makes them simultaneously the training signal for clause-denial
entailment (A3), the label source for outcome prediction (B2), and the only
external ground truth for deduction computation (A1).
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field


class AwardOutcome(str, Enum):
    """What the ombudsman decided.

    ``PARTIALLY_ALLOWED`` matters disproportionately: those are the awards
    that state a specific rupee figure different from both the billed amount
    and the insurer's offer, which is exactly the supervision A1 needs.
    """

    ALLOWED = "allowed"                    # complaint upheld, insurer directed to pay
    PARTIALLY_ALLOWED = "partially_allowed"
    DISMISSED = "dismissed"                # repudiation upheld
    WITHDRAWN = "withdrawn"
    SETTLED = "settled"                    # resolved between the parties
    UNKNOWN = "unknown"


class InsuranceLine(str, Enum):
    LIFE = "life"
    HEALTH = "health"       # mediclaim
    MOTOR = "motor"
    FIRE = "fire"
    MARINE = "marine"
    MISC = "misc"
    UNKNOWN = "unknown"


class DenialGround(str, Enum):
    """Why the insurer refused. The taxonomy the entailment task predicts."""

    PRE_EXISTING_DISEASE = "pre_existing_disease"
    NON_DISCLOSURE = "non_disclosure"           # suppression of material fact
    WAITING_PERIOD = "waiting_period"
    POLICY_EXCLUSION = "policy_exclusion"
    LATE_INTIMATION = "late_intimation"
    LATE_SUBMISSION = "late_submission"
    NOT_MEDICALLY_NECESSARY = "not_medically_necessary"
    ROOM_RENT_PROPORTIONATE = "room_rent_proportionate"
    SUB_LIMIT = "sub_limit"
    NON_PAYABLE_ITEMS = "non_payable_items"
    FRAUD_FABRICATED_DOCUMENTS = "fraud_fabricated_documents"
    POLICY_LAPSED = "policy_lapsed"
    OUTSIDE_SCOPE = "outside_scope"
    OTHER = "other"


class AwardSection(BaseModel):
    """One narrative section of an award."""

    name: str = Field(
        ...,
        description=(
            "facts | complainant_contention | insurer_reply | hearing | "
            "observations | award"
        ),
    )
    text: str
    char_start: int = Field(..., ge=0, description="Offset into the parent award text")
    char_end: int = Field(..., ge=0)


class MonetaryMention(BaseModel):
    """A rupee figure found in the award, with the words around it.

    The context is kept because the role of a figure (billed, deducted,
    awarded, sum insured) is inferred from surrounding text, and that
    inference is itself a modelling problem we want to be able to audit.
    """

    amount: Decimal
    context: str
    role: str | None = Field(
        None, description="billed | deducted | awarded | sum_insured | premium | unknown"
    )


class Award(BaseModel):
    """One ombudsman award, parsed from a bundled PDF."""

    # ---- identity --------------------------------------------------------
    award_id: str = Field(..., description="Stable id: sha1 of source doc + case no + offset")
    source_doc: str = Field(..., description="Filename of the bundle it came from")
    source_page_start: int | None = None
    case_no: str | None = Field(
        None,
        description=(
            "As printed. Formats vary by era and centre: 'NIA / 1 / 300', "
            "'11.002.0001', 'COMPLAINT NO-11-014-0797', 'GI/UII/427/10', "
            "'AHD-G-047-1314-0365'."
        ),
    )
    award_no: str | None = None

    # ---- parties and context --------------------------------------------
    centre: str | None = Field(None, description="Ombudsman centre, e.g. Ahmedabad, Delhi")
    complainant: str | None = None
    insurer: str | None = None
    insurer_normalised: str | None = Field(
        None, description="Canonical insurer name after alias resolution"
    )
    line: InsuranceLine = InsuranceLine.UNKNOWN
    award_date: date | None = None
    policy_no: str | None = None
    sum_insured: Decimal | None = None

    # ---- substance -------------------------------------------------------
    subject: str | None = Field(None, description="Nature of complaint as stated")
    sections: list[AwardSection] = Field(default_factory=list)
    full_text: str

    outcome: AwardOutcome = AwardOutcome.UNKNOWN
    outcome_evidence: str | None = Field(
        None, description="The sentence the outcome was read from, for auditing"
    )
    denial_grounds: list[DenialGround] = Field(default_factory=list)
    clauses_cited: list[str] = Field(
        default_factory=list, description="e.g. '4.1', '5.11', 'Excl01'"
    )
    amounts: list[MonetaryMention] = Field(default_factory=list)
    awarded_amount: Decimal | None = None

    # ---- quality ---------------------------------------------------------
    parse_warnings: list[str] = Field(default_factory=list)

    @property
    def is_usable_for_deduction_ground_truth(self) -> bool:
        """True when the award states enough numbers to supervise A1.

        Only a minority qualify. Being explicit about which ones do keeps the
        A1 test set honest rather than silently padded with awards that merely
        mention a rupee figure.
        """
        roles = {a.role for a in self.amounts}
        return (
            self.outcome in (AwardOutcome.ALLOWED, AwardOutcome.PARTIALLY_ALLOWED)
            and self.awarded_amount is not None
            and {"billed", "awarded"} <= roles
        )

    def section(self, name: str) -> str | None:
        for sec in self.sections:
            if sec.name == name:
                return sec.text
        return None
