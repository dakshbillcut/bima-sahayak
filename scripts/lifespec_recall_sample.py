"""LifeSpec recall (and precision and F1) on the documents of the precision sample.

The precision check (``scripts/sample_life_fields.py``, seed 20261116, 43/50)
drew 50 filled (document, field) pairs, from 49 documents. Recall needs the
fields a document states that LifeSpec left empty, so here **every field of
each of those 49 documents** is judged against the PDF text: the nine general
fields, and the five ULIP charge fields where the document is unit linked.
Same method as the precision check: judged by an agent (Claude, lead/f1
subagent, 27-28 Nov 2026) against the quote and the source page, **not by a
person**; every missed or wrong value below carries its page and quote.

The specs judged are today's ``data/processed/life_specs.jsonl`` (data
checkout), the output of the parser after the four fixes of ``117f2fd``; they
were re-generated from the PDFs with today's code and found identical. The
50-item precision sample was drawn from the specs *before* those fixes, so its
43/50 is not the precision of these cells; this file measures both P and R on
the same, current cells.

Verdict per cell: ``tp`` filled and right; ``fp`` filled where the document
states no value; ``fp_fn`` filled with a wrong value where the document states
another (one FP and one FN); ``fn`` empty where the document states a value;
``tn`` empty and rightly so; ``na`` not applicable (charge fields of a
non-linked document). **Every cell was read**; a cell not listed in ``JUDGED``
was judged right as it stands (``tp`` if filled, ``tn`` if empty), and
``JUDGED`` lists every other verdict and the few ``tp``/``tn`` that needed a
reason.

Rules fixed before judging (same for P and R):

* individual/group, linked, participating, plan kind: stated when the document
  classifies the product (the IRDAI phrase or a sentence "This is a ...
  plan"), anywhere in the text, or for group when it is a master policy with
  members; a product name alone does not count. A UIN's class letter states
  linked or non-linked. ``other`` is right only when no classification in the
  document names a kind (endowment counts as savings, pure risk or protection
  as term).
* grace period: the figure for non-monthly modes when the document gives
  two (15 monthly, 30 others -> 30). Free look: the standard figure, not the
  distance-marketing one.
* surrender after: the years of premiums after which a surrender value is
  acquired; for a unit-linked plan, the five-year lock-in (the surrender value
  is paid only after it), as accepted for a filled ULIP value. "No surrender
  value" leaves the field rightly empty.
* revival: a revival period stated in years (a definition counts); periods in
  days or months are not representable and leave the field rightly empty.
* policy loan: stated whether available or not.
* fund management charge: a rate of the plan's investment funds (or their
  stated maximum); the Discontinued Policy Fund's 0.5% is not the plan's FMC.
  Other charge flags: the charge is named (as in the precision check).

    BIMA_DATA_ROOT=<data checkout> python scripts/lifespec_recall_sample.py
    python scripts/score_f1.py lifespec
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bima.runprov import write_json  # noqa: E402

DATA = Path(os.environ.get("BIMA_DATA_ROOT", ROOT))
SPECS = DATA / "data" / "processed" / "life_specs.jsonl"
SAMPLE = ROOT / "results" / "life_field_sample.json"
OUT = ROOT / "results" / "lifespec_recall_sample.json"
FIELDS = ["individual", "linked", "participating", "plan_kind", "free_look_days",
          "grace_period_days", "surrender_after_years", "revival_years", "policy_loan"]
CHARGES = ["fund_management_pct_pa", "premium_allocation", "policy_administration",
           "mortality", "discontinuance"]
FILLED_VERDICTS = {"tp", "fp", "fp_fn"}
EMPTY_VERDICTS = {"fn", "tn"}

#: doc -> field -> (verdict, page, quote, note). "_charges": the document's charge
#: cells are not applicable (it is non-linked although LifeSpec read it otherwise).
JUDGED: dict[str, dict] = {
    'D01': {
        'individual': ('fn', 4, 'This is a non-linked, non-participating, life, individual, limited premium POS endowment (savings) assurance product', 'individual'),
        'plan_kind': ('fp_fn', 4, 'This is a non-linked, non-participating, life, individual, limited premium POS endowment (savings) assurance product', "savings; 'other' is wrong"),
        'grace_period_days': ('fn', 4, '“Grace Period” means a period of fifteen (15) days for a monthly Premium Payment Frequency and thirty (30) days for', '30 (15 monthly only)'),
        'surrender_after_years': ('fn', 5, 'provided at least two (2) full years’ Regular Premiums are received in full under a Policy', '2'),
        'revival_years': ('fn', 4, '“Revival period” means a period of five (5) consecutive years from the due date of first unpaid Regular Premium', '5'),
    },
    'D02': {
        'surrender_after_years': ('fn', 1, "Policy will acquire Guaranteed Surrender Value after receipt of at least Clause 5 (A, B, C)of Part D first 2 consecutive Policy Years' Premiums in full", '2'),
        'policy_loan': ('fp_fn', 3, 'Policy Loan, if applicable Not applicable', 'no loan; recorded as available'),
    },
    'D03': {
        'surrender_after_years': ('fn', 1, 'Lock-in Period means the period of five consecutive years from the date of commencement of the policy, during which period the proceeds of the Policy cannot', '5 (ULIP lock-in)'),
        'revival_years': ('fn', 3, 'Revival Period means a period of 2 consecutive years during which period the Policyholder is entitled to Revive', '2'),
    },
    'D04': {
        'individual': ('fn', 3, '(This is a non-linked One Year Renewable Term group insurance plan)', 'group'),
        'linked': ('fn', 3, '(This is a non-linked One Year Renewable Term group insurance plan)', 'non-linked'),
        'plan_kind': ('fn', 3, '(This is a non-linked One Year Renewable Term group insurance plan)', 'term'),
        'policy_loan': ('fn', 12, '5. Loan We will not provide any loans under this Policy.', 'no loan'),
        'revival_years': ('tn', 12, 'A lapsed scheme has the option to modify the Annual Renewal Date within 150 days from the expiry of the grace period', 'a 150-day window, not a period in years'),
        '_charges': 'na: the document is non-linked (p3); LifeSpec left linked unknown',
    },
    'D05': {
        'grace_period_days': ('fn', 7, '“Grace Period” means a period of 15 (Fifteen) days from the due date of the first unpaid Premium for monthly premium payment mode and 30 (Thirty) days from the due date of the first unpaid Premium for all other Premium payment modes', '30 (15 monthly only)'),
        'surrender_after_years': ('fn', 7, '“Lock in Period” means a period of 5 (Five) consecutive Policy Years from the Date of Commencement of Risk', '5 (ULIP lock-in)'),
        'revival_years': ('fn', 8, '“Revival Period” means a period of 2 (Two) years from the Date of Discontinuance', '2'),
        'policy_loan': ('fn', 17, '2. LOANS 2.1. You are not entitled to loans under the Policy.', 'no loan'),
        'charges.fund_management_pct_pa': ('fn', 23, 'Fund name Fund Management Charge (per annum) Secure Fund 0.90% Balanced Fund 1.10% Growth Fund', 'per-fund rates stated'),
    },
    'D06': {
        'participating': ('fn', 6, 'This policy is a unit-linked, non-participating, endowment assurance plan.', 'non-participating'),
        'plan_kind': ('fp_fn', 6, 'This policy is a unit-linked, non-participating, endowment assurance plan.', "savings (endowment); 'other' is wrong"),
        'charges.fund_management_pct_pa': ('fp_fn', 23, 'a) Future Secure Fund (SFIN: ULIF001180708FUTUSECURE133) – at the rate of 1.10 % per annum ... b) Future Income Fund ... – at the rate of 1.35 % per annum', "0.5% (p14) is the Discontinued Policy Fund's charge, not the funds'"),
    },
    'D07': {
        'revival_years': ('fn', 10, '“Revival Period” means a period of 5 consecutive year', '5'),
        'surrender_after_years': ('tn', 17, 'Surrender value is not applicable under this Policy.', 'no surrender value: rightly empty'),
    },
    'D08': {
        'individual': ('fn', 1, 'A Non-Participating Unit-Linked Life Insurance Individual Savings Product', 'individual'),
        'participating': ('fn', 1, 'A Non-Participating Unit-Linked Life Insurance Individual Savings Product', 'non-participating'),
        'plan_kind': ('fp_fn', 1, 'A Non-Participating Unit-Linked Life Insurance Individual Savings Product', "savings; 'other' is wrong"),
        'grace_period_days': ('fn', 14, '18. Grace Period: Means the specified period of time granted by the Insurer i.e. thirty (30) days from the due date', '30'),
        'surrender_after_years': ('fn', 15, '21. Lock-in Period: Means the period of five (5) consecutive completed Policy years from the Date of Commencement of Policy', '5 (ULIP lock-in)'),
    },
    'D09': {
        'grace_period_days': ('fp_fn', 19, 'A Grace Period of 15 days from the Premium Due Date will be allowed for payment of monthly premium and 30 days for Annual mode.', '30; 15 is monthly only'),
        'surrender_after_years': ('fn', 12, '“Lock-in-Period” means the period of five consecutive completed years from the Policy Commencement Date', '5 (ULIP lock-in)'),
        'policy_loan': ('fp_fn', 25, '9) Policy Loan: a) We shall not grant any loans under this Policy.', "no loan; 'Policy Loan' was read from the table of contents (p2)"),
        'charges.fund_management_pct_pa': ('fp_fn', 28, 'Name of Fund Fund Management Charge (% per annum) Future Income Fund 1.35% Future Balance Fund 1.35%', "0.5% (p31) is the Discontinued Policy Fund's charge"),
    },
    'D10': {
        'grace_period_days': ('fp_fn', 9, 'Grace Period A period of 15 days from the Instalment Premium due date if the Instalment Premium is payable monthly and 30 days for all other frequencies', '30; 15 is monthly only'),
        'surrender_after_years': ('fn', 17, 'if all due Installment Premiums have been paid for at least two consecutive years, the policy shall acquire a Guaranteed Surrender Value', '2'),
        'revival_years': ('fn', 10, 'Revival Period The period of five consecutive years from the date of first unpaid Regular/Limited Premium', '5'),
    },
    'D11': {
        'surrender_after_years': ('fn', 17, 'This Policy will acquire Surrender Value after the due Instalment Premiums have been received in full for first 2 Policy Years.', '2'),
        'revival_years': ('fn', 9, '“Revival Period” means a period of 5 consecutive years from the first Premium Due Date', '5'),
    },
    'D12': {
        'grace_period_days': ('fp_fn', 16, 'There is a grace period of 30 days (15 days for monthly frequency) from the due date of first unpaid Premium', '30; the bracketed monthly figure was read'),
        'surrender_after_years': ('fn', 17, 'The Policy will acquire a surrender value provided the premiums have been paid in full for at least two consecutive years.', '2'),
        'revival_years': ('fn', 12, '“Revival Period” means the period of five consecutive years from the date of first unpaid Premium', '5'),
        'policy_loan': ('fp_fn', 7, 'Policy Loan Loan facility is not available under the plan.', 'no loan; recorded as available'),
    },
    'D13': {
        'participating': ('fn', 5, 'This policy is a unit-linked, non-participating, single premium endowment assurance plan.', 'non-participating'),
        'plan_kind': ('fn', 5, 'This policy is a unit-linked, non-participating, single premium endowment assurance plan.', 'savings (endowment)'),
        'surrender_after_years': ('fn', 2, '“Lock-in-Period” means the period of five consecutive years from the date of commencement of the policy', '5 (ULIP lock-in)'),
        'charges.fund_management_pct_pa': ('fn', 17, 'a) Future Secure Fund (SFIN: ULIF001180708FUTUSECURE133) – at the rate of 1.10 % per annum ... b) Future Income Fund ... – at the rate of 1.35 % per annum', 'per-fund rates stated'),
    },
    'D14': {
        'individual': ('fn', 1, 'PRAMERICA LIFE GROUP TERM PLAN (NON-LINKED) ... Master Policyholder', 'group (a master policy with members)'),
        'surrender_after_years': ('tn', 3, 'No surrender value is payable under the Policy.', 'rightly empty'),
        'revival_years': ('tn', 3, 'Revival is available up to 3 months from the date of first unpaid Premium', 'months, not years'),
    },
    'D15': {
        'grace_period_days': ('fn', 5, '“Grace Period” means a period of fifteen (15) days for a monthly Premium Payment Frequency and thirty (30) day', '30 (15 monthly only)'),
        'surrender_after_years': ('fn', 10, 'The policy will acquire a Guaranteed Surrender Value provided two (2) full years’ premiums have been paid.', '2'),
        'revival_years': ('fn', 7, '“Revival period” means a period of five (5) consecutive years from the due date of first unpaid Regular Premium', '5'),
    },
    'D16': {
        'plan_kind': ('fp_fn', 1, 'A Non-Linked Non-Participating Individual Life POLICY CONTRACT Pure Risk Premium Plan', "term (pure risk); 'other' is wrong"),
        'grace_period_days': ('fp_fn', 5, 'You will be given a Grace Period of 30 days (15 days in case of month[ly mode])', '30; the bracketed monthly figure was read'),
        'revival_years': ('fn', 3, '“Revival Period” means, subject to the Policy Term the period of five consecutive complete years from the due date of first unpaid installment of Premium', '5'),
        'policy_loan': ('fp_fn', 7, '6. Policy Loan This Policy does not provide for any loan facility.', 'no loan; the heading was read as a loan'),
    },
    'D17': {
        'grace_period_days': ('fp_fn', 16, 'There is a Grace Period of 30 days (15 days for monthly mode) from the due date of first unpaid premium', '30; the bracketed monthly figure was read'),
        'surrender_after_years': ('fn', 17, '4.2. Surrender Benefit The Policy shall acquire a Surrender Value after completion of first Policy Year provided one full year premium has been paid.', '1'),
        'revival_years': ('fn', 10, '“Revival period” means the period of five consecutive complete years from the date of first unpaid premium.', '5'),
    },
    'D18': {
        'grace_period_days': ('tp', 32, '6.6. Grace period for payment of premium There is a grace period of 30 days (15 days for monthly mode)', 'value right; the quote LifeSpec cites (p18) is the revival-notice period, not the grace period'),
        'surrender_after_years': ('fn', 12, '"Lock-in-period" means the period of five consecutive years from the date of commencement of the policy', '5 (ULIP lock-in)'),
        'policy_loan': ('fn', 18, '4.3. Loans Loan facility is not available under this policy.', 'no loan'),
        'charges.fund_management_pct_pa': ('fp_fn', 27, '5.2.4. Fund Management Charge ... Fund Name Annual Rate Life Equity', "0.50% (p19) is the Discontinued Policy Fund's charge; the funds' rates are tabled on p27"),
    },
    'D19': {
        'individual': ('fn', 1, 'Group Sampoorna Raksha is a Non-Linked, Non-Participating, Group Protection Oriented Life Insurance Plan.', 'group'),
        'participating': ('fn', 1, 'Group Sampoorna Raksha is a Non-Linked, Non-Participating, Group Protection Oriented Life Insurance Plan.', 'non-participating'),
        'plan_kind': ('fn', 1, 'Group Sampoorna Raksha is a Non-Linked, Non-Participating, Group Protection Oriented Life Insurance Plan.', 'term (protection)'),
        'grace_period_days': ('fn', 23, 'A Grace Period of fifteen (15) days for monthly mode and thirty (30) days for all other modes', '30'),
        'free_look_days': ('tn', 25, '4.1. Free look period Where free look cancellation is exercised by You', 'no number of days stated'),
    },
    'D20': {
        'surrender_after_years': ('fn', 5, 'If the request for Surrender is received before the completion of first 5 Policy Years: The Fund Value net of Discontinuance Charge shall', '5 (ULIP lock-in)'),
    },
    'D21': {
        'surrender_after_years': ('tn', 11, 'Surrender is not allowed for Annuity Options 1, 3 and 7', 'no years-of-premium threshold stated'),
    },
    'D22': {
        'grace_period_days': ('fp_fn', 14, 'The Grace Period for payment of the premium shall be 15 days, where the Policyholder pays the premium on a monthly basis and 30 days in all other cases.', '30; 15 is monthly only'),
        'surrender_after_years': ('fn', 15, '4.2. Surrender Benefit The Policy shall acquire a Surrender Value after completion of first Policy Year provided one full year premium has been paid.', '1'),
        'revival_years': ('fn', 9, '"Revival Period" means the period of five consecutive complete years from the date of first unpaid premium.', '5'),
    },
    'D23': {
        'grace_period_days': ('fn', 4, 'The Policyholder gets the Grace period of: • Fifteen (15) days in case of Monthly Premium Payment Mode • Thirty (30) days in case of Annual Premium Payment', '30'),
        'surrender_after_years': ('fn', 1, 'Lock-in Period is a period of five years from the Date of Commencement of Risk.', '5 (ULIP lock-in)'),
        'policy_loan': ('fn', 9, '12. Loan There is no provision of loan on the Policy.', 'no loan'),
        'charges.fund_management_pct_pa': ('fn', 13, 'Fund Fund Management Charge (as a % of Fund Value) Growth Opportunities Plus Fund 1.35% per annum Grow Money Plus Fund 1.35%', '1.35'),
    },
    'D24': {
        'grace_period_days': ('fn', 5, '“Grace Period” means a period of 15 (Fifteen) days from the due date of the unpaid Premium for monthly Premium payment mode and 30 (Thirty) days from the due date of unpaid Premium for all other Premium payment modes', '30'),
        'surrender_after_years': ('fn', 21, '1.2.2. The Policy shall acquire Surrender Value, as the case may be, subject to the criteria given below', 'criteria by premium type stated (Premium Back option)'),
        'revival_years': ('fn', 6, '“Revival Period” means a period of 5 (Five) consecutive years from the due date of the first unpaid Premium', '5'),
        'policy_loan': ('fn', 22, '2. LOANS You are not entitled to any loans under this Policy.', 'no loan'),
    },
    'D25': {
        'revival_years': ('fn', 1, 'Revival Period is the time of 5 years from the date of the last unpaid Premium due date', '5'),
    },
    'D26': {
        'grace_period_days': ('fn', 3, 'Grace Period means a period of fifteen (15) days if the premium frequency is monthly and thirty (30) days for all', '30'),
        'revival_years': ('fn', 4, 'Revival Period means a period of five (05) years from the date of the first unpaid instalment of Limited Premium.', '5'),
        'surrender_after_years': ('tn', 8, 'for Limited Premium cover, the cover can be surrendered only if We have received at least three Limited Premiums', 'a premium count, not years'),
    },
    'D27': {
        'grace_period_days': ('fn', 1, 'Grace Period means a period of thirty (30) days commencing from the date on which the Regular Premium was due.', '30'),
        'surrender_after_years': ('fn', 5, 'A Regular Premium Policy can be surrendered ... provided that We have received the Regular Premium in full for at least two (2) Policy Years.', '2'),
        'revival_years': ('fn', 2, 'Reinstatement Period means a period of two (2) years commencing from the date of the first unpaid Regular Premium.', '2'),
    },
    'D28': {
        'revival_years': ('fn', 3, 'The Revival Period is the period between the expiry of the Grace Period and 2 years of the due date of the first unpaid instalment of Regular Premium.', '2'),
        'policy_loan': ('fn', 6, 'Loan: w) The Policyholder cannot take a loan under this Policy.', 'no loan'),
    },
    'D29': {
        'participating': ('fn', 1, 'PRAMERICA LIFE U-PROTECT (A Non-Linked Non-Participating Level Term Insurance Plan)', 'non-participating'),
        'plan_kind': ('fn', 1, 'PRAMERICA LIFE U-PROTECT (A Non-Linked Non-Participating Level Term Insurance Plan)', 'term'),
    },
    'D30': {
        'individual': ('fn', 1, 'Individual, Non – Linked, Non-Participating Savings, Life Insurance Plan', 'individual'),
        'linked': ('fp_fn', 1, 'Individual, Non – Linked, Non-Participating Savings, Life Insurance Plan', "non-linked; 'Non – Linked' (spaced dash) read as linked"),
        'surrender_after_years': ('fn', 25, 'If all due premiums have been paid for first full policy year, the policy shall acquire Special Surrender Value after completion of first policy year.', '1'),
        '_charges': "na: the document is non-linked; LifeSpec's charge cells follow its wrong 'linked'",
    },
    'D32': {
        'plan_kind': ('fn', 1, '3 Type of Insurance Policy Immediate Annuity Plan', 'annuity'),
        'grace_period_days': ('fp', 2, 'Grace Period Not Applicable Not Applicable 11 Free Look Period 30 days', 'no grace period (not applicable); 30 is the free-look figure'),
    },
    'D33': {
        'grace_period_days': ('fn', 3, '1.Grace period of fifteen (15) days for monthly mode and thirty (30) days for all other modes', '30'),
        'revival_years': ('tn', 3, 'the Policyholder may apply for revival within the policy term', 'no period in years'),
    },
    'D34': {
        'policy_loan': ('fn', 8, 'PART D 1. Loans: Loans shall not be available under the Policy.', 'no loan'),
    },
    'D35': {
        'grace_period_days': ('fn', 5, 'The grace period is a period of 15 (Fifteen) days from the due date of the first unpaid Premium for monthly Premium pa[yment] ... 30 (Thirty) days ... for annual premium payment mode', '30'),
        'surrender_after_years': ('fn', 9, '1.6. This Policy shall acquire a Surrender Value subject to fulfillment of following criteria: ... completion of first Policy Year for Limited Premium Payment Variant/ Regular Premium Payment Variant', '1'),
        'revival_years': ('fn', 6, '“Revival Period” means a period of 5 (Five) consecutive years from the due date of the first unpaid Premium', '5'),
        'policy_loan': ('fn', 10, 'LOANS 1.8. Once this Policy has acquired the Surrender Value, then, You will be eligible for grant of loans from Us.', 'loan available'),
    },
    'D36': {
        'revival_years': ('fn', 6, 'B46. Revival Period: Revival Period is the period of five consecutive years from the date of first unpaid premium', '5'),
    },
    'D37': {
        'grace_period_days': ('fp_fn', 5, 'You will be given a Grace Period of 30 days (15 days in case of monthly frequency)', '30; the bracketed monthly figure was read'),
        'surrender_after_years': ('fn', 7, '4. Surrender Benefit This Policy shall acquire a Surrender Value One Full Year Premium for the first Policy Year has been received by Us.', '1'),
        'revival_years': ('fn', 2, '“Revival Period” means a period of five (5) consecutive years from the due date of first unpaid installment Premium', '5'),
    },
    'D38': {
        'surrender_after_years': ('fn', 1, 'Lock-in Period means the period of five consecutive years from the Policy Commencement Date during which no benefits shall be payable', '5 (ULIP lock-in)'),
        'revival_years': ('fn', 1, '(j) Revival Period means a period of 2 consecutive years during which period the Policyholder is entitled to Revive the Policy', '2'),
    },
    'D39': {
        'linked': ('fp_fn', 1, 'PRAMERICA LIFE SMART CASH PROTECT A NON – LINKED PARTICIPATING ENDOWMENT LIFE INSURANCE PLAN', "non-linked; 'NON – LINKED' (spaced dash) read as linked"),
        'policy_loan': ('fn', 4, 'Section Four: Loan At any time after the Policy acquires a Surrender Value, the Policyholder may avail of a loan under the Policy', 'loan available'),
        '_charges': "na: the document is non-linked; LifeSpec's charge cells follow its wrong 'linked'",
    },
    'D40': {
        'grace_period_days': ('fn', 7, 'The Grace Period for payment of the premium shall be thirty (30) days for non monthly modes and fifteen (15) days for', '30'),
        'revival_years': ('fn', 8, '28. Revival Period means a period of five (5) years commencing from the date of the first unpaid Regular Premium.', '5'),
    },
    'D41': {
        'free_look_days': ('fp_fn', 5, 'Section Four: Free Look Period The Policyholder shall have a period of 15 days (30 days in case the Policy is purchased through distance marketing', '15; 30 was read from the Grace Period definition next to the cross-reference on p1'),
        'policy_loan': ('fn', 5, 'Section Three: Loan The Policyholder may choose to avail the facility of loan under this Policy at any time after it acquires Surrender Value.', 'loan available'),
    },
    'D42': {
        'grace_period_days': ('fn', 5, 'The Grace Period for payment of the Premium for this Policy shall be, 15 (Fifteen) days where You are paying on a monthly basis; and 30 (Thirty) days in all other cases', '30'),
        'revival_years': ('fn', 6, '40. “Revival Period” means a period of 5 (Five) consecutive years from the due date of the first unpaid Premium', '5'),
        'policy_loan': ('fn', 11, '2. LOANS You are not entitled to any loans under this Policy.', 'no loan'),
    },
    'D44': {
        'grace_period_days': ('fp', 11, 'If the Premium is not received by the expiry of the Grace Period, We will, within 15 days of the expiry of the Grace Period, give a notice', '15 is the notice period; the Grace Period definition (p8) gives no number of days'),
        'surrender_after_years': ('fn', 8, 'Lock-in Period The period of 5 consecutive Policy Years from the Policy Commencement Date during which no Benefits will be payable', '5 (ULIP lock-in)'),
    },
    'D45': {
        'linked': ('fp_fn', 1, 'Type of Insurance Policy Pure Risk If ROP Variant is opted – Non- Linked other than pure risk and Savings', "non-linked; read from 'Lock-in period for Linked Insurance product – Not applicable' (p2)"),
        'plan_kind': ('fp_fn', 1, 'Type of Insurance Policy Pure Risk If ROP Variant is opted – Non- Linked other than pure risk and Savings', "term (pure risk); 'other' is wrong"),
        'grace_period_days': ('fn', 2, '11. Grace period Thirty (30) days for premium payment frequencies other than monthly and fifteen (15) days for month[ly]', '30'),
        'surrender_after_years': ('fn', 1, "For ROP Variant: The Policy can be surrendered at any time after completion of the first Policy Year, provided at least one (1) full Policy Years' Premi[um]", '1 (ROP variant)'),
        'revival_years': ('fn', 3, 'Revival Period – Five (5) years from the due date of the first unpaid premium', '5'),
        '_charges': "na: the document is non-linked; LifeSpec's charge cells follow its wrong 'linked'",
    },
    'D46': {
        'individual': ('fn', 2, 'Product Type Individual, Unit Linked, Non-Participating, Life Insurance Plan', 'individual'),
        'grace_period_days': ('fp_fn', 15, 'A Grace Period of 15 days from the Premium Due Date will be allowed for payment of Monthly premium and 30 days for Annual / Quarterly/ Half-Year[ly]', '30; 15 is monthly only'),
        'surrender_after_years': ('fn', 8, '“Lock-in-Period” means the period of five consecutive completed years from the Policy Commencement Date', '5 (ULIP lock-in)'),
        'policy_loan': ('fp_fn', 23, '12) Policy Loan: We shall not grant any loans under this Policy.', 'no loan; the heading was read as a loan'),
        'charges.fund_management_pct_pa': ('fp_fn', 25, 'd) Fund Management Charge: The charge will be levied in accordance with the table below.', "0.5% (p30) is the Discontinued Policy Fund's charge; the funds' rates are tabled on p25"),
    },
    'D47': {
        'grace_period_days': ('fn', 4, 'The Grace Period for payment of the Premium shall be fifteen (15) days where the Policyholder pays the Premium on monthly basis and thirty (30) days in all other cases.', '30'),
        'surrender_after_years': ('fn', 4, '23. Lock-In Period means the period of five (5) consecutive Policy Years from the Policy Commencement Date.', '5 (ULIP lock-in)'),
        'revival_years': ('fn', 5, '47. Revival Period means a period of three consecutive years from the date of the first unpaid installment of the Premium.', '3'),
        'charges.fund_management_pct_pa': ('fn', 18, 'Fund Management Charge (FMC) of 1.35% of the value of assets underlying the Fund per annum will be applied on the below given Funds', '1.35'),
    },
    'D48': {
        'revival_years': ('fn', 14, '4.5. Revival or Reinstatement of the Policy Revival or reinstatement shall be allowed within the period of one year during the Policy Term', '1'),
    },
    'D49': {
        'surrender_after_years': ('fn', 3, 'Surrender Benefit: The Policy shall acquire a Surrender Value after completion of first policy year provided one full', '1'),
        'revival_years': ('fn', 4, 'Revival: A policy in lapsed or paid-up condition can be revived within the revival period of five years from the', '5'),
    },
}


def main() -> None:
    sample = json.loads(SAMPLE.read_text(encoding="utf-8"))
    files = list(dict.fromkeys(x["file"] for x in sample["items"]))
    specs = {}
    with SPECS.open(encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            if d["file"] in files:
                specs[d["file"]] = d
    cells, used = [], set()
    for k, f in enumerate(files, 1):
        doc_id = f"D{k:02d}"
        spec, judged = specs[f], JUDGED.get(doc_id, {})
        rows = [(name, spec[name]) for name in FIELDS]
        rows += [(f"charges.{c}", spec["charges"][c]) for c in CHARGES]
        for name, cell in rows:
            filled = bool(cell["evidence"])
            if name.startswith("charges.") and (
                    "_charges" in judged or (not filled and cell["extractor"] == "not a linked plan")):
                verdict, page, quote, note = "na", None, None, judged.get("_charges", "not a linked plan")
            elif name in judged:
                verdict, page, quote, note = judged[name]
                used.add((doc_id, name))
            else:
                verdict, page, quote, note = ("tp" if filled else "tn"), None, None, "right as it stands"
            ok = FILLED_VERDICTS if filled else EMPTY_VERDICTS
            if verdict != "na" and verdict not in ok:
                sys.exit(f"{doc_id} {name}: verdict {verdict} for a {'filled' if filled else 'empty'} cell")
            ev = cell["evidence"][0] if filled else None
            cells.append({"doc": doc_id, "file": f, "field": name, "value": cell["value"],
                          "lifespec_page": ev["page"] if ev else None,
                          "lifespec_quote": ev["quote"][:200] if ev else None,
                          "verdict": verdict, "page": page, "quote": quote, "note": note})
    stray = {(d, n) for d, v in JUDGED.items() for n in v if not n.startswith("_")} - used
    if stray:
        sys.exit(f"JUDGED names cells that do not exist: {sorted(stray)[:5]}")
    scored = [c for c in cells if c["verdict"] != "na"]
    count = {v: sum(c["verdict"] == v for c in scored) for v in ("tp", "fp", "fp_fn", "fn", "tn")}
    out = {"seed_of_precision_sample": sample["seed"], "documents": len(files),
           "cells_judged": len(scored), "cells_not_applicable": len(cells) - len(scored),
           "verdicts": count,
           "judged_by": "Claude agent (lead/f1 subagent), against the PDF text with page and "
                        "quote; not a person",
           "specs": "data/processed/life_specs.jsonl (data checkout), parser of 117f2fd; "
                    "re-generated from the PDFs with today's code and identical",
           "cells": [c for c in cells if c["verdict"] != "na"]}
    write_json(OUT, out, script=__file__, inputs=[SAMPLE, SPECS])
    print({k: v for k, v in out.items() if k != "cells"})


if __name__ == "__main__":
    main()
