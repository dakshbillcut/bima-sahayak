/**
 * A4 — claim understander and writer: API calls, with fixture mode.
 *
 * Nothing here computes money. Every rupee on the screen is a number one of
 * these endpoints returned.
 */
import { ApiError } from "../../lib/api";

export type BillLine = {
  description: string; head: string; amount: number;
  qty: number | null; rate: number | null; source_line: number;
};

export type Reconciliation = {
  status: "ok" | "mismatch" | "no_total"; sum_of_lines: number;
  printed_total: number | null; difference: number | null; message: string;
};

export type BillDraft = {
  lines: BillLine[]; reconciliation: Reconciliation;
  room: { rate_per_day: number; days: number } | null;
  reading: {
    method: string; pages: number; skew_degrees: number[]; reason: string;
    /** text_rules | pdf_text_rules | vision_flashlite | ocr_rules */
    reader: string; model: string | null;
    /** Why the default image reader was not used, when it was not. */
    fallback_reason: string | null;
    cost_usd: number; sent_outside: boolean;
    measured: { cost_usd_per_bill: number; seconds_median: number; seconds_p95: number; source: string } | null;
  };
  confirmed: boolean; needs_confirmation: boolean; stored: boolean; check: string;
};

export type InsurerDeduction = {
  description: string; amount: number; category: string; reason: string;
};

/** The insurer's claim number as read from the letter (A5), or why not. */
export type ClaimNumber = {
  status: "found" | "ambiguous" | "not_found" | "given";
  value: string | null; source_line: number | null; candidates: string[];
  message: string;
};

export type SettlementDraft = {
  claimed: number | null; paid: number | null; total_deducted: number | null;
  deductions: InsurerDeduction[]; repudiated: boolean; repudiation_text: string;
  reconciliation: { status: "ok" | "mismatch" | "incomplete"; message: string };
  claim_number?: ClaimNumber;
  confirmed: boolean;
};

export type LineReason = { label: string; amount: number; clause_id: string | null; page: number | null };

export type AuditLine = {
  description: string; head: string; billed: number; deducted: number;
  payable_before_claim_level: number; reasons: LineReason[];
};

export type ClaimStep = {
  label: string; amount: number; running_total: number;
  clause_id: string | null; page: number | null; rule: string; because: string;
};

export type ComparisonItem = {
  description: string; insurer_reason: string; amount: number; category: string;
  verdict: "consistent" | "not_supported" | "unclear";
  supported_amount: number; unsupported_amount: number; why: string;
  clause_id: string | null; page: number | null;
  needs_document: string | null; bill_line: string | null;
};

export type Comparison = {
  items: ComparisonItem[];
  counts: { consistent: number; not_supported: number; unclear: number };
  insurer_paid: number | null; policy_should_pay: number;
  amount_you_may_be_owed: number | null;
  owed_range: { low: number; high: number } | null;
  insurer_paid_more_than_policy: boolean;
  not_supported_total: number; unclear_total: number;
  letter_reconciliation: { status: string; message: string };
  repudiation: { verdict: string; insurer_said: string; why: string;
                 needs_document: string | null } | null;
  explanation: string;
};

export type Audit = {
  policy: { insurer: string; product_name: string; uin: string | null; doc_id: string };
  bill: { gross: number; lines: AuditLine[]; room_rate_per_day: number | null;
          room_days: number | null; eligible_room_per_day: number | null;
          /** ward | icu | mixed | none: only "icu" is checked against the ICU limit */
          stay: "ward" | "icu" | "mixed" | "none";
          icu_rate_per_day: number | null; icu_days: number | null;
          icu_checked: boolean; eligible_icu_per_day: number | null };
  claim_level: ClaimStep[];
  policy_should_pay: number; you_bear: number; outcome: string;
  repudiated: boolean; grounds: string[];
  gate: { flagged: boolean; p_lo: number | null; p_hi: number | null;
          relative_width: number | null };
  flags: { severity: "stop" | "warn" | "info"; date: string | null;
           clause_id: string | null; title: string; detail: string }[];
  notes: string[];
  assumptions: { field: string; question: string; assumed: string; alternative: string;
                 policy_pays_assumed: number; policy_pays_alternative: number;
                 moves_by: number }[];
  comparison: Comparison | null;
  regulatory_notes: { about: string; text: string; quote: string; quote_icu: string;
                      document: string; reference: string; dated: string; url: string;
                      retrieved: string; status: string }[];
  disputed_items: { label: string; amount: number; clause_id: string | null;
                    because: string; classification: string }[];
  offer_appeal: boolean; disclaimer: string; check: string; privacy: string;
};

export type FormField = {
  section: string; label: string; value: string; source: string; blank: boolean;
};

export type Pack = {
  source: { form: string; document: string; reference: string; dated: string;
            annexure: string; first_issued: string; retrieved: string; url: string;
            cautions: string[] };
  form: FormField[]; filled_count: number; blank_count: number;
  checklist: { item: string; from_form: boolean; needed: boolean; why: string;
               you_have_it: boolean }[];
  missing_documents: string[];
  cover_letter: string;
  cover_letter_source: { document: string; reference: string; dated: string; url: string };
  written_by: string;
};

async function fixture<T>(name: string): Promise<T> {
  const r = await fetch(`./fixtures/${name}.json`);
  if (!r.ok) throw new ApiError(`fixture ${name} missing`, r.status);
  return (await r.json()) as T;
}

async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const text = await r.text();
  let parsed: unknown;
  try { parsed = JSON.parse(text); }
  catch { throw new ApiError(`${path} returned non-JSON (${r.status})`, r.status); }
  if (!r.ok) {
    const e = parsed as { error?: string; kind?: string };
    throw new ApiError(e.error ?? `${path} failed`, r.status, e.kind);
  }
  return parsed as T;
}

/** Text, or a file read in the browser and sent as base64. */
export type Upload = { text?: string; file_base64?: string; local_only?: boolean };

export function readBill(u: Upload): Promise<BillDraft> {
  return __USE_FIXTURES__ ? fixture<BillDraft>("claim_bill")
    : post<BillDraft>("/api/claim/bill", u);
}

export function readSettlement(u: Upload): Promise<SettlementDraft> {
  return __USE_FIXTURES__ ? fixture<SettlementDraft>("claim_settlement")
    : post<SettlementDraft>("/api/claim/settlement", u);
}

export function auditClaim(req: Record<string, unknown>): Promise<Audit> {
  if (__USE_FIXTURES__) {
    return fixture<Audit>(req.settlement ? "claim_audit" : "claim_audit_no_letter");
  }
  return post<Audit>("/api/claim/audit", req);
}

export function claimPack(req: Record<string, unknown>): Promise<Pack> {
  return __USE_FIXTURES__ ? fixture<Pack>("claim_pack")
    : post<Pack>("/api/claim/pack", req);
}

export function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1] ?? "");
    reader.onerror = () => reject(new Error("the file could not be read"));
    reader.readAsDataURL(file);
  });
}

/** The worked example: an invented bill and an invented insurer's letter. */
export const EXAMPLE = {
  doc_id: "a8c45d23cf55f1c0",
  policy_label: "Star Net Plus (parsed wording), SHAHLGP21267V022021",
  personal: { sum_insured: 500000, cumulative_bonus: 0, deductible: 0, co_pay_pct: 0,
              claims_paid_this_year: 0, continuous_since: "2021-04-01",
              declared_conditions: [] as string[],
              policy_number: "P/141100/01/2026/004521" },
  bill: `CITY CARE HOSPITAL - FINAL BILL (invented example)
IP No: 44521          Bill No: FB/2026/9912
Admission: 11/08/2026     Discharge: 15/08/2026

1. Room rent (Single AC)   4 days   12,500        50,000
2. Surgeon fees                                    60,000
3. OT charges                                      30,000
4. Pharmacy and medicines                          20,000
5. Lab investigations                               8,000
6. Gloves                                             500

Grand Total                                      1,68,500
Advance paid                                       40,000
`,
  letter: `CLAIM SETTLEMENT ADVICE (invented example)
Claim No: CL/2026/118822
Amount claimed                                   1,68,500
Deductions
1. Gloves (non payable item)                          500
2. Room rent excess over eligibility               10,000
3. Proportionate deduction                         23,600
4. Reasonable and customary deduction               3,000
5. Co-payment 10%                                  13,140
Total deductions                                   50,240
Net amount paid                                  1,18,260
`,
  admission: "2026-08-11", discharge: "2026-08-15",
  diagnosis: "Laparoscopic appendicectomy", age: 42,
  who: { policyholder: { name: "Mehta Rohan", city: "Pune", other_insurance: false },
         patient: { name: "Mehta Rohan", gender: "Male", relationship: "Self" },
         hospital: { name: "City Care Hospital", room_category: "Single occupancy",
                     bill_no: "FB/2026/9912" } },
  held: ["Hospital Main Bill", "Hospital Break-up Bill", "Hospital Discharge Summary",
         "Pharmacy Bill"],
  today: "2026-09-05",
};

/** An ICU-only stay on a policy with an ICU limit (2% of the sum insured a
 * day): the ICU check. Same as `icu_example` in prototype/claim_demo.json. */
export const EXAMPLE_ICU = {
  doc_id: "d6b8e0206cd1e4a6",
  policy_label: "Special Care Gold (parsed wording), ICU limit 2% of sum insured a day",
  personal: { sum_insured: 500000, cumulative_bonus: 0, deductible: 0, co_pay_pct: 0,
              claims_paid_this_year: 0, continuous_since: "2021-04-01",
              declared_conditions: [] as string[] },
  bill: `CITY CARE HOSPITAL - FINAL BILL (invented example)
Patient: R. Mehta          Diagnosis: Dengue fever
1. ICU charges   3 days   15,000   45,000
2. Intensivist visits   18,000
3. Pharmacy and medicines   21,500
4. Lab investigations   9,800
Total   94,300
`,
  admission: "2026-08-11", discharge: "2026-08-14",
  diagnosis: "Dengue fever", age: 42,
};
