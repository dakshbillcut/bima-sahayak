"""Line items out of the text of a hospital bill or a written estimate.

Deterministic, and deliberately modest. It reads lines that end in an amount,
classifies each into a billing head by keyword, finds the printed total, and
checks that the lines add up to it. It does not guess.

Two rules the callers rely on:

1. **Reconciliation is reported, never repaired.** If the lines do not sum to
   the printed total the difference is returned as it is. A missing line and a
   misread digit look the same from here, and silently "fixing" either would
   put an invented number in front of the engine.
2. **The user confirms before anything is computed** (November plan, section
   1.2 rule 4). What this returns is a draft for a confirmation screen.

Used by A2 for the hospital's written estimate, and by A4 for the final bill.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

NUMBER = r"\d[\d,]*(?:\.\d{1,2})?"
TRAILING = re.compile(rf"^(?P<desc>.*?\S)\s*[:\-–.\s]\s*(?:Rs\.?|INR|₹)?\s*(?P<amt>{NUMBER})\s*(?:/-)?\s*$")
QTY_RATE = re.compile(rf"^(?P<desc>.*?\S)\s+(?P<qty>\d+(?:\.\d+)?)\s*(?:x|X|@|days?|nos?\.?|units?)?\s+"
                      rf"(?:Rs\.?|INR|₹)?\s*(?P<rate>{NUMBER})$")

DATE_TAIL = re.compile(r"\d{1,4}[/\-.]\d{1,2}[/\-.]\d{1,4}\s*$")

#: Lines that are sums or settlements, not charges.
#: A bare "Total" counts only when it is the whole label: "Total knee
#: replacement - surgeon fees" is a charge, and the largest one on its bill.
TOTAL = re.compile(r"^\s*(?:(?:grand\s+total|gross\s+total|net\s+total|total\s+(?:bill\s+)?amount|"
                   r"total\s+estimate[d]?(?:\s+cost)?|estimated\s+total|net\s+(?:bill\s+)?amount|"
                   r"gross\s+amount|bill\s+amount)\b|"
                   r"total(?:\s+(?:rs\.?|inr|payable|due|charges|bill))?\s*(?:\(.*\))?\s*$)",
                   re.IGNORECASE)
SUBTOTAL = re.compile(r"^\s*sub[\s\-]?total\b", re.IGNORECASE)
NOT_A_CHARGE = re.compile(
    r"^\s*(?:advance|deposit|discount|less\b|balance|amount\s+(?:paid|payable|due)|"
    r"net\s+payable|paid\s+by|refund|round(?:ing)?\s+off|tds\b|page\s+\d)", re.IGNORECASE)

#: The same labels with their spaces lost, as OCR prints them on scans:
#: "GROSSTOTAL" was the total in 544 of B7's 600 OCR readings, and without
#: these it was read as one more charge, doubling the bill. Matched against
#: the label lowercased with everything but letters and digits removed.
#: "Totalkneereplacement..." is still a charge: a bare "total" must be the
#: whole label.
JOINED_TOTAL = re.compile(r"^(?:grandtotal|grosstotal|nettotal|total(?:bill)?amount|"
                          r"totalestimated?(?:cost)?|estimatedtotal|net(?:bill)?amount|"
                          r"grossamount|billamount)|^total(?:rs|inr|payable|due|charges|bill)?$")
JOINED_NOT_A_CHARGE = re.compile(r"^(?:amount(?:paid|payable|due)|netpayable|paidby|"
                                 r"round(?:ing)?off|less(?:discount|advance|deposit))")


def _squeeze(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())

#: Labels whose number is an identifier, an age or a date, not money.
IDENTIFIER = re.compile(
    # Words that are also ordinary items stay out of the first group: "Bed
    # pan" and "Safety pin" are charges; "PAN", "PIN" and "Bed" are labels
    # only when they are the whole label.
    r"(?:\b(?:no|number|id|uhid|mrn|mrd|phone|mobile|tel|contact|age|date|"
    r"pincode|gstin|cin)\.?\s*$)|^(?:pan|pin|bed)(?:\s+(?:no|number|code))?\.?\s*$|"
    r"^(?:ip|op|bill|invoice|receipt|"
    r"reg(?:istration)?|admission|discharge|policy|claim)\s+(?:no|number|date)\b",
    re.IGNORECASE)

#: First match wins, so the order matters: "ICU nursing" is ICU, "OT
#: consumables" is consumables.
HEAD_RULES: tuple[tuple[str, str], ...] = (
    ("ambulance", r"ambulance"),
    ("icu", r"\bi\.?c\.?c?\.?u\b|intensive\s+care|\bhdu\b|\bnicu\b|\bitu\b"),
    # A fee is a fee whatever it was for: "Hernia repair (mesh) - surgeon
    # fees" is the surgeon, not the mesh. Before implant for that reason.
    ("doctor", r"surgeon|anaesthetist|anesthetist|professional\s+fee|consultation"),
    ("implant", r"implant|stent|prosthe|\blens\b|\biol\b|\bmesh\b|pacemaker|\bscrews?\b|\bplates?\b"),
    ("pharmacy", r"pharmac|medicine|\bdrugs?\b|\binj\b|injection|\btab\b|tablet|\biv\s+fluid"),
    ("consumables", r"consumable|disposable|glove|syringe|\bkit\b|gauze|cotton|\bmask\b|sundr|"
                    r"dressing|cannula|catheter|collection\s+bag|urine\s+bag|suture|bandage"),
    ("investigation", r"\blab|patholog|radiolog|x[\s\-]?ray|\bct\b|\bmri\b|\bscan|investigation|"
                      r"\becg\b|\becho|ultrasound|\busg\b|diagnos|\btests?\b|biops|"
                      r"\bcbc\b|\besr\b|culture|hba1c|\blft\b|\bkft\b|\brft\b|profile"),
    ("ot", r"\bo\.?t\.?\b|operation\s+theat|theatre|anaesthesia\s+(?:gas|equipment)"),
    ("doctor", r"surgeon|consult|doctor|\bdr\.?\b|anaesthe|anesthe|physician|visit|professional\s+fee|"
               r"assistant\s+fee"),
    ("nursing", r"nursing|\bnurse|\brmo\b|duty\s+doctor"),
    ("room", r"\broom\b|\bbed\b|\bward\b|accommodation|\bsuite\b"),
    ("procedure", r"package|procedure|surgery|operation"),
)
_HEAD_RX = tuple((h, re.compile(p, re.IGNORECASE)) for h, p in HEAD_RULES)

#: The same heads, matched against the line with every space and mark taken
#: out ("CBCwithESR" -> "cbcwithesr"). On scans the OCR drops spaces and glues
#: the serial number to the first word, so the word boundaries the table
#: above relies on are gone (B7: 260 investigation, 99 consumables and 95 room
#: lines filed as "other" on 200 scanned bills). With no boundaries left,
#: only keywords long enough not to turn up inside other words are matched
#: anywhere; short ones (ICU, CBC, MRI, ECG...) only at the start of the line,
#: after any serial number. "plate", "screw", "lens" and "lab" are left out:
#: "Platelet count" and "Labour room" contain them.
JOINED_RULES: tuple[tuple[str, str], ...] = (
    ("ambulance", r"ambulance"),
    ("icu", r"^\d*(?:icu|iccu|hdu|nicu)|intensivecare"),
    ("doctor", r"surgeon|anaesthetist|anesthetist|professionalfee|consultation"),
    ("implant", r"implant|stent|prosthe|pacemaker"),
    ("pharmacy", r"pharmac|medicine|injection|tablet|ivfluid|^\d*inj"),
    ("consumables", r"consumable|disposable|glove|syringe|gauze|cotton|mask|sundr|dressing|"
                    r"cannula|catheter|collectionbag|urinebag|suture|bandage"),
    ("investigation", r"patholog|radiolog|xray|investigation|echo|ultrasound|diagnos|biops|"
                      r"culture|hba1c|profile|functiontest|tests?$|scan|"
                      r"^\d*(?:ct|mri|usg|ecg|cbc|esr|lft|kft|rft)"),
    ("ot", r"operationtheat|theatre|^\d*otcharge"),
    ("doctor", r"consult|doctor|physician|visit|assistantfee|anaesthe|anesthe"),
    ("nursing", r"nursing|nurse"),
    ("room", r"room|accommodation|suite|^\d*ward|generalward"),
    ("procedure", r"package|procedure|surgery|operation"),
)
_JOINED_RX = tuple((h, re.compile(p)) for h, p in JOINED_RULES)


def _first_head(text: str, rules) -> str | None:
    for head, rx in rules:
        if rx.search(text):
            return head
    return None


def classify_head(description: str) -> str:
    """The billing head, by keyword; "other" when no keyword is found.

    The ordinary table decides every line it can. Only a line it calls
    "other" is looked at again: first with full-width characters folded and a
    glued serial number split off ("1Room charges" -> "1 Room charges"), then
    with every space removed against ``JOINED_RULES``. So no line that had a
    head before this fallback existed has a different one now.
    """
    head = _first_head(description, _HEAD_RX)
    if head:
        return head
    folded = unicodedata.normalize("NFKC", description).strip()
    folded = re.sub(r"^(\d{1,3})(?=[A-Za-z]{2})", r"\1 ", folded)
    head = _first_head(folded, _HEAD_RX)
    if head:
        return head
    joined = re.sub(r"[^a-z0-9]", "", folded.lower())
    return _first_head(joined, _JOINED_RX) or "other"


def _num(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.replace(",", ""))
    except (InvalidOperation, AttributeError):
        return None


@dataclass
class BillLine:
    description: str
    head: str
    amount: Decimal
    qty: Decimal | None = None
    rate: Decimal | None = None
    source_line: int = 0

    def as_dict(self) -> dict:
        return {"description": self.description, "head": self.head,
                "amount": float(self.amount),
                "qty": float(self.qty) if self.qty is not None else None,
                "rate": float(self.rate) if self.rate is not None else None,
                "source_line": self.source_line}


@dataclass
class BillParse:
    lines: list[BillLine] = field(default_factory=list)
    printed_total: Decimal | None = None
    subtotals: list[tuple[str, Decimal]] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    @property
    def sum_of_lines(self) -> Decimal:
        return sum((ln.amount for ln in self.lines), Decimal(0))

    def reconciliation(self) -> dict:
        """Do the lines add up to the printed total? Reported, never repaired."""
        total = self.printed_total
        s = self.sum_of_lines
        if total is None:
            return {"status": "no_total", "sum_of_lines": float(s),
                    "printed_total": None, "difference": None,
                    "message": "No total was found on the document, so the "
                               "lines could not be checked against one."}
        diff = s - total
        ok = abs(diff) <= Decimal("1")
        return {"status": "ok" if ok else "mismatch", "sum_of_lines": float(s),
                "printed_total": float(total), "difference": float(diff),
                "message": ("The lines add up to the printed total." if ok else
                            f"The lines add up to {s:,.2f} and the document "
                            f"prints {total:,.2f}: a difference of {diff:+,.2f}. "
                            f"A line was missed or misread. Check the lines "
                            f"against the paper before using this.")}

    def room(self) -> dict | None:
        """Rate per day and days from the room line, when it states them."""
        for ln in self.lines:
            if ln.head == "room" and ln.qty and ln.rate:
                return {"rate_per_day": float(ln.rate), "days": int(ln.qty)}
        return None

    def as_dict(self) -> dict:
        return {"lines": [ln.as_dict() for ln in self.lines],
                "reconciliation": self.reconciliation(),
                "subtotals": [{"label": k, "amount": float(v)} for k, v in self.subtotals],
                "room": self.room(), "skipped": self.skipped,
                "needs_confirmation": True}


def parse_bill_text(text: str) -> BillParse:
    """Every line that ends in an amount, as a draft for the user to confirm."""
    out = BillParse()
    for n, raw in enumerate(text.splitlines(), start=1):
        line = " ".join(raw.replace("\t", "  ").split())
        if not line:
            continue
        # A line that ends in a date is a header, not a charge. Without this,
        # "Discharge: 2024-06-03" reads as a charge of 3 rupees and the bill
        # stops reconciling by exactly that.
        if DATE_TAIL.search(line):
            continue
        m = TRAILING.match(line)
        if not m:
            continue
        amount = _num(m.group("amt"))
        # A serial number in front ("3. Surgeon fees", "12  2D Echo") is not
        # part of the description. Stripped before anything is decided, or
        # the totals and the non-payable matcher both suffer.
        desc = re.sub(r"^\d{1,3}(?:[.)]\s*|\s+)(?=[A-Za-z]|\d[A-Za-z])", "",
                      m.group("desc").strip(" :-–."))
        if amount is None or not re.search(r"[A-Za-z]", desc):
            continue
        if IDENTIFIER.search(desc):
            continue
        squeezed = _squeeze(desc)
        if NOT_A_CHARGE.match(desc) or JOINED_NOT_A_CHARGE.match(squeezed):
            out.skipped.append(line)
            continue
        if SUBTOTAL.match(desc):
            out.subtotals.append((desc, amount))
            continue
        # The squeezed form only for a label with no space left in it: one
        # that has its spaces and still is not a total is not an OCR fault.
        if TOTAL.match(desc) or (" " not in desc and JOINED_TOTAL.match(squeezed)):
            # The last total on the document is the bill's total.
            out.printed_total = amount
            continue
        qty = rate = None
        q = QTY_RATE.match(desc)
        if q:
            q_qty, q_rate = _num(q.group("qty")), _num(q.group("rate"))
            # Only when the arithmetic agrees; otherwise the numbers are part
            # of the description ("CT scan 64 slice").
            if q_qty and q_rate and abs(q_qty * q_rate - amount) <= Decimal("1"):
                qty, rate, desc = q_qty, q_rate, q.group("desc").strip(" :-–.")
        out.lines.append(BillLine(desc, classify_head(desc), amount, qty, rate, n))
    return out
