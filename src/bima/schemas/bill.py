"""Hospital bill annotation schema.

Deliberately modelled on DocILE (KILE header fields located by bounding box,
LIR line items grouped by ``line_item_id``) so that DocILE's MIT-licensed
evaluation library and its AP/F1 metrics apply to this corpus without
modification. The output JSON nesting follows CORD, which is the closest
public analogue to an itemised bill.

No annotated hospital bill dataset exists in any country, so this schema and
the corpus built against it are a primary contribution of the project. Treat
the field list as frozen once annotation starts: renaming a field mid-push
invalidates every page annotated before the change.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, model_validator


class BBox(BaseModel):
    """Normalised page coordinates, 0-1, origin top-left."""

    x0: float = Field(..., ge=0, le=1)
    y0: float = Field(..., ge=0, le=1)
    x1: float = Field(..., ge=0, le=1)
    y1: float = Field(..., ge=0, le=1)
    page: int = Field(..., ge=1)

    @model_validator(mode="after")
    def _ordered(self) -> BBox:
        if self.x1 < self.x0 or self.y1 < self.y0:
            raise ValueError("bbox corners out of order")
        return self


class PayableFlag(str, Enum):
    """Whether a line item is admissible under the policy.

    ``NON_PAYABLE_IRDAI`` marks items on the IRDAI list of 145 non-payable
    items; ``NON_PAYABLE_POLICY`` marks items excluded by this particular
    wording. Keeping them apart is what lets us measure how much of a
    deduction is regulatory versus product-specific.
    """

    PAYABLE = "payable"
    NON_PAYABLE_IRDAI = "non_payable_irdai"
    NON_PAYABLE_POLICY = "non_payable_policy"
    UNKNOWN = "unknown"


class KileField(str, Enum):
    """Document-level header fields, DocILE KILE style."""

    PATIENT_NAME = "patient_name"
    UHID = "uhid"
    IPD_NO = "ipd_no"
    ADMISSION_DATE = "admission_date"
    DISCHARGE_DATE = "discharge_date"
    HOSPITAL_NAME = "hospital_name"
    BILL_NO = "bill_no"
    BILL_DATE = "bill_date"
    POLICY_NO = "policy_no"
    TPA_NAME = "tpa_name"
    GROSS_AMOUNT = "gross_amount"
    DISCOUNT = "discount"
    NET_PAYABLE = "net_payable"
    ADVANCE_PAID = "advance_paid"
    NON_PAYABLE_TOTAL = "non_payable_total"


class KileAnnotation(BaseModel):
    """One header field occurrence, located on the page."""

    field: KileField
    text: str
    bbox: BBox
    normalised: str | None = Field(
        None, description="Canonical form: ISO date, or digits-only amount"
    )


class LineItem(BaseModel):
    """One billed line, DocILE LIR style.

    ``line_item_id`` groups the cells of a single row. It is the grouping key
    the LIR metric evaluates against, so it must be consistent within a page.
    """

    line_item_id: int = Field(..., ge=0)
    li_description: str
    li_code: str | None = Field(None, description="Hospital's own code, or CGHS/PMJAY when printed")
    li_date: date | None = None
    li_qty: Decimal | None = Field(None, ge=0)
    li_rate: Decimal | None = Field(None, ge=0)
    li_amount: Decimal | None = Field(None, ge=0)
    li_department: str | None = Field(
        None, description="Room, Pharmacy, Investigation, Consumables, Procedure, Doctor"
    )
    li_payable_flag: PayableFlag = PayableFlag.UNKNOWN
    bbox: BBox | None = None

    @property
    def arithmetic_consistent(self) -> bool | None:
        """qty * rate == amount, when all three are present.

        A cheap self-check that needs no annotation and catches most OCR digit
        errors before they reach the claims engine.
        """
        if self.li_qty is None or self.li_rate is None or self.li_amount is None:
            return None
        return abs(self.li_qty * self.li_rate - self.li_amount) <= Decimal("1.00")


class BillPage(BaseModel):
    """One annotated page."""

    doc_id: str
    page: int = Field(..., ge=1)
    image_path: str | None = None
    kile: list[KileAnnotation] = Field(default_factory=list)
    line_items: list[LineItem] = Field(default_factory=list)
    annotator: str | None = None
    is_double_annotated: bool = False


class HospitalBill(BaseModel):
    """A whole bill document, one or more pages."""

    doc_id: str
    hospital_format_id: str = Field(
        ...,
        description=(
            "Stable id for the hospital/TPA template. Coverage of distinct "
            "formats matters more than page count: 20 formats x 20 pages beats "
            "2 formats x 200 pages."
        ),
    )
    pages: list[BillPage]
    is_deidentified: bool = False
    split: str = Field("train", description="train | dev | test")

    @property
    def all_line_items(self) -> list[LineItem]:
        return [li for p in self.pages for li in p.line_items]

    def reconciliation_error(self, printed_total: Decimal) -> Decimal:
        """Sum of extracted line items minus the printed total.

        A self-checking metric: it needs no gold annotation, so it can be
        computed on unlabelled bills and used to score extraction in the wild.
        """
        got = sum((li.li_amount or Decimal(0)) for li in self.all_line_items)
        return got - printed_total
