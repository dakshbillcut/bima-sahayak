# Hospital bill annotation guideline

Version 1.0 · read this fully before annotating a single page.

No annotated hospital bill dataset exists in any country. What you produce
here is the dataset, so the rules below are the dataset's definition. When a
rule and your intuition disagree, follow the rule and file the disagreement —
consistency is worth more than any individual judgement call.

---

## 1. What we are building and why the rules are strict

A hospital bill is the input to a claim computation. The number that comes out
the other end decides whether a family is reimbursed ₹4,00,000 or ₹1,80,000.
Two annotators who disagree about whether "Consumables" is one line item or
fourteen produce training data that teaches a model to be inconsistent in
exactly the place where money is decided.

The schema deliberately copies **DocILE** (KILE header fields located by
bounding box, LIR line items grouped by `line_item_id`) so that DocILE's
MIT-licensed evaluation library and its AP/F1 metrics apply to this corpus
without modification. Do not invent fields. If something important has no
field, flag it (§9) rather than improvising.

### Coverage beats volume

**20 hospital formats × 20 pages each beats 2 formats × 200 pages.** A model
that has seen twenty layouts generalises; one that has seen two has memorised.
If you are choosing what to annotate next, always choose the unfamiliar
layout.

---

## 2. Before you start: de-identification

**Bills contain patient data. This is the part that cannot be got wrong.**

Annotate on the de-identified copy only. The de-identification pass runs
before annotation and does the following:

| Field | Treatment |
|---|---|
| Patient name | Replaced with a consistent pseudonym per document |
| UHID / MRN / IPD number | Replaced with a synthetic id of the same shape |
| Policy number | Replaced with a synthetic id of the same shape |
| Address, phone, email | Removed |
| Treating doctor name | Retained (professional, not patient, data) |
| Hospital name | Retained |
| Dates | **Retained** — length of stay drives proportionate deduction |
| All amounts | **Retained unchanged** |

Shape is preserved because field *format* is part of what the model learns; a
UHID that becomes `XXXX` teaches nothing about where UHIDs appear.

If you encounter a page where identifying information survived the
de-identification pass, **stop, do not annotate it, and report it.** Do not fix
it yourself in the annotation tool — the raw file needs correcting upstream or
the leak recurs on the next export.

---

## 3. The two annotation layers

### KILE — document-level header fields

One value per document per field, located by bounding box. If a field appears
in several places (e.g. the bill number in a header and a footer), annotate
**every** occurrence; the metric rewards recall of all mentions.

| Field | What counts |
|---|---|
| `patient_name` | The patient's name as printed, pseudonymised |
| `uhid` | Unique Hospital ID, MRN, Registration No. — whichever the hospital uses |
| `ipd_no` | In-Patient Department number, admission number |
| `admission_date` | Date of admission |
| `discharge_date` | Date of discharge |
| `hospital_name` | The billing hospital, not the TPA and not the insurer |
| `bill_no` | Invoice or bill number |
| `bill_date` | Date the bill was raised |
| `policy_no` | Insurance policy number, pseudonymised |
| `tpa_name` | Third Party Administrator, if named |
| `gross_amount` | Total before any discount or deduction |
| `discount` | Any hospital discount |
| `net_payable` | The printed final payable figure |
| `advance_paid` | Deposit already paid by the patient |
| `non_payable_total` | The hospital's own non-payable subtotal, if printed |

**Do not compute values.** If `gross_amount` is not printed, leave it absent.
An annotator adding up the lines and writing the total in destroys the
`total_reconciliation_error` metric, which is valuable precisely because it
compares our extraction against the hospital's own printed arithmetic.

### LIR — line items

Every billed line gets a `line_item_id`. All cells belonging to one row share
that id. The id must be unique and consistent **within a page**.

| Field | What counts |
|---|---|
| `li_description` | The item text as printed |
| `li_code` | Hospital's own code, or a CGHS/PMJAY code if the bill prints one |
| `li_date` | Service date, if the line carries one |
| `li_qty` | Quantity |
| `li_rate` | Unit rate |
| `li_amount` | Line total |
| `li_department` | Room, Pharmacy, Investigation, Consumables, Procedure, Doctor |
| `li_payable_flag` | See §5 |

---

## 4. Line item boundaries: the rules that cause the most disagreement

**Rule 4.1 — One printed row is one line item.** Even if the description wraps
onto two visual lines, it is one item. The test is whether there is one
amount.

**Rule 4.2 — A sub-total is not a line item.** Department subtotals
("PHARMACY TOTAL 12,480") are not annotated as line items. They are structural.

**Rule 4.3 — A date-grouped repeat is a separate line item.** If "Room rent"
appears once per day for five days, that is five line items, not one.

**Rule 4.4 — An itemised pharmacy annexure is line items.** Many bills print a
summary page and an annexure listing every tablet. Annotate the annexure
lines. If both the summary line and the annexure exist, annotate **both**, and
they will disagree with the total — that is real and we want to capture it.

**Rule 4.5 — A line with no amount is still a line item** if it has a
description and appears in the item table (some are zero-rated or bundled).
Leave `li_amount` absent rather than writing 0.

**Rule 4.6 — Multi-column bills.** Where a bill prints two item tables side by
side, `line_item_id` runs down the left column first, then the right. Never
interleave.

---

## 5. The payable flag

Four values. This is a *judgement about the bill line*, not about a specific
policy — a bill is annotated once and adjudicated against many policies.

| Value | When |
|---|---|
| `non_payable_irdai` | The item is on the IRDAI list of 145 non-payable items |
| `non_payable_policy` | The bill itself marks it non-payable / non-medical |
| `payable` | Ordinary medical charge |
| `unknown` | You cannot tell from the printed text |

**Use the reference table, do not rely on memory.**
`data/reference/irdai_non_payable_items.csv` has all 145 items with the list
each belongs to. The list matters: gloves are not "excluded", they are
"already inside the room charge the hospital also billed", and that
distinction is what the engine explains to the user.

`unknown` is a legitimate answer and is much better than a guess. Abbreviated
pharmacy lines ("Disp. syr 5ml", "Neb kit") are frequently genuinely
ambiguous. Flag rather than guess.

---

## 6. Departments

Assign from the printed section heading where the bill has one. Where it does
not:

- **Room** — bed, room rent, nursing when charged per day with the bed
- **ICU** — ICU/ITU/HDU/NICU bed charges
- **Doctor** — surgeon, anaesthetist, consultant visit, physician fees
- **Investigation** — lab, radiology, pathology, ECG, scans
- **Pharmacy** — drugs and IV fluids
- **Consumables** — gloves, syringes, catheters, dressings
- **Implant** — stents, prostheses, meshes, lenses
- **Procedure** — OT charges, procedure packages, dialysis
- **Ambulance**, **Other**

When a bill's own heading conflicts with this list, **follow the bill's
heading** and note it. The hospital's grouping is what the insurer's TPA will
also see.

---

## 7. Working method

1. Run the pre-annotation model first and **correct** its output. Do not draw
   from scratch — correction is roughly three times faster and the plan
   depends on that throughput.
2. Do the KILE header fields first, then the line items top to bottom.
3. Do not re-order or "tidy" pre-annotation boxes that are already correct.
   Time spent on box aesthetics is time not spent on the next format.
4. Target 3–5 minutes per page. If a page is taking 15 minutes, it is either a
   genuinely hard format (good, flag it as such) or you are over-thinking a
   boundary rule (re-read §4).

---

## 8. Quality control

**Every tenth page is double-annotated** by a second annotator who has not
seen the first annotation. We report inter-annotator agreement publicly;
DocLayNet reached 82–83% with a 100-page guideline and that is the bar.

The IAA number is what makes the corpus credible to a reviewer. A corpus
without one is an assertion. Do not skip the double annotation to hit a page
target.

**The held-out test set is never tuned on.** At least 200 pages from hospitals
that appear nowhere in training are locked away. If you find yourself looking
at a test page to decide a rule, stop — that page is burned.

---

## 9. When the guideline does not cover it

Write it in the flag field, annotate your best reading, and move on. Do not
stall, and do not invent a field.

Collect the flags weekly. Anything that recurs more than three times becomes a
new rule in version 1.1, and everything annotated under the old rule gets
re-checked. That re-check is cheap now and enormously expensive after 400
pages.

---

## 10. Worked example

A four-day admission, single private room at ₹8,000/day.

```
Room Rent 01/06/2024 - 04/06/2024   4   8000    32000
```

This is **four** line items (Rule 4.3), each `li_qty=1`, `li_rate=8000`,
`li_amount=8000`, `li_department=Room`, `li_payable_flag=payable`.

Annotating it as one item with `li_qty=4` is also defensible in the abstract —
and is wrong here, because the engine computes proportionate deduction per
day and needs the days separable.

```
Gloves (sterile)                    5   30      150
```

One line item, `li_department=Consumables`,
`li_payable_flag=non_payable_irdai` (List I).

```
Admission charges                   1   500     500
```

One line item, `li_department=Other`,
`li_payable_flag=non_payable_irdai` — List IV, already inside the treatment
cost. Note it is *not* List I; the reason differs and the reason is what gets
shown to the user.

```
PHARMACY SUB-TOTAL                          12480
```

**Not a line item** (Rule 4.2).
