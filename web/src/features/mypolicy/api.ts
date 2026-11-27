/**
 * A2 — "My policy" API calls, with fixture mode.
 *
 * Nothing here computes money. Every rupee on the screen is a number one of
 * these endpoints returned.
 */
import { ApiError, type Preauth } from "../../lib/api";

export type LibraryHit = {
  doc_id: string; uin: string | null; insurer: string | null;
  product_name: string | null;
};

export type ScheduleField = {
  field: string; value: unknown; page: number; quote: string; conflict: boolean;
};

export type ScheduleReading = {
  fields: ScheduleField[];
  conflicts: Record<string, unknown[]>;
  notes: string[];
  stored: boolean; privacy: string; check: string;
};

export type EstimateLine = {
  description: string; head: string; amount: number;
  qty: number | null; rate: number | null; source_line: number;
};

export type HospitalEstimate = {
  lines: EstimateLine[];
  reconciliation: {
    status: "ok" | "mismatch" | "no_total"; sum_of_lines: number;
    printed_total: number | null; difference: number | null; message: string;
  };
  room: { rate_per_day: number; days: number } | null;
  skipped: string[]; needs_confirmation: boolean; stored: boolean;
};

export type PersonalField = {
  field: string; value: unknown; source: string; source_label: string;
  page: number | null; quote: string | null; affects_estimate: boolean;
};

export type PStep = {
  label: string; amount: number; running_total: number;
  clause_id: string | null; page: number | null; rule: string; because: string;
};

export type RoomOption = {
  room: string; room_rate_per_day: number;
  multiple_of_entitlement: number | null; within_entitlement: boolean | null;
  bill: number; policy_pays: number; you_pay: number; outcome: string;
  repudiated: boolean; grounds: string[]; steps: PStep[]; warnings: string[];
  gate: { flagged: boolean; violations: string[]; p_lo: number | null;
          p_hi: number | null; relative_width: number | null };
};

export type PFlag = {
  severity: "stop" | "warn" | "info"; date: string | null;
  clause_id: string | null; title: string; detail: string;
};

export type Assumption = {
  field: string; question: string; assumed: string; alternative: string;
  alternative_is_illustration: boolean; at_room: string;
  you_pay_assumed: number; you_pay_alternative: number; moves_by: number;
  policy_pays_assumed: number; policy_pays_alternative: number;
};

export type PickedProcedure = {
  name: string; code: string; source: string; year: string;
  schedule_cost: number; cost_used: number | null; edited: boolean;
  city_tier: string; tier_multiplier: number | null;
};

export type PersonalEstimate = {
  policy: { insurer: string; product_name: string; uin: string | null; doc_id: string };
  admission: { procedure_name: string; admission_date: string; days: number;
               city_tier: string; network: boolean | null; bill_source: string;
               /** The procedure picked from the published schedules, or null. */
               procedure: PickedProcedure | null };
  fields: PersonalField[];
  eligible_room_per_day: number | null;
  options: RoomOption[];
  best_for_you: string;
  flags: PFlag[];
  sum_insured: { sum_insured: number; bonus: number; already_paid_this_year: number;
                 available_before: number; available_after: number; at_room: string };
  assumptions: Assumption[];
  still_to_ask: { field: string; question: string }[];
  schedule: { conflicts: Record<string, unknown[]>; notes: string[] };
  disclaimer: string; stored: boolean; privacy: string;
};

export type MyPolicyPreauth = Preauth & {
  personal_fields: PersonalField[];
  procedure: PickedProcedure | null;
  bill_source: string;
  sum_insured: PersonalEstimate["sum_insured"];
  gate: RoomOption["gate"];
  schedule: { conflicts: Record<string, unknown[]>; notes: string[] };
  stored: boolean; privacy: string;
};

export type EstimateRequest = {
  policy: { doc_id: string };
  schedule_text?: string;
  personal: Record<string, unknown>;
  admission: Record<string, unknown>;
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

export async function searchLibrary(query: string): Promise<LibraryHit[]> {
  const f = __USE_FIXTURES__
    ? await fixture<{ results: LibraryHit[] }>("mypolicy_library")
    : await post<{ results: LibraryHit[] }>("/api/mypolicy/library", { query });
  return f.results;
}

export async function readSchedule(text: string): Promise<ScheduleReading> {
  if (__USE_FIXTURES__) return fixture<ScheduleReading>("mypolicy_schedule");
  return post<ScheduleReading>("/api/mypolicy/schedule", { text });
}

export async function readHospitalEstimate(text: string): Promise<HospitalEstimate> {
  if (__USE_FIXTURES__) return fixture<HospitalEstimate>("mypolicy_hospital_estimate");
  return post<HospitalEstimate>("/api/mypolicy/hospital-estimate", { text });
}

/** W2's pack on the user's own policy: the estimate request plus the room
 * the user intends to take and the patient's details. */
export async function myPolicyPreauth(req: Record<string, unknown>): Promise<MyPolicyPreauth> {
  if (__USE_FIXTURES__) return fixture<MyPolicyPreauth>("mypolicy_preauth");
  return post<MyPolicyPreauth>("/api/mypolicy/preauth", req);
}

export async function personalEstimate(req: EstimateRequest): Promise<PersonalEstimate> {
  if (__USE_FIXTURES__) {
    const a = req.admission as { procedure_source?: unknown };
    return fixture<PersonalEstimate>(
      a.procedure_source ? "mypolicy_estimate_procedure"
        : req.schedule_text ? "mypolicy_estimate" : "mypolicy_estimate_no_schedule");
  }
  return post<PersonalEstimate>("/api/mypolicy/estimate", req);
}

/** The worked example: an invented schedule and hospital estimate. */
export const EXAMPLE = {
  query: "star health assure",
  doc_id: "9b577e1226bbfde5",
  schedule: `POLICY SCHEDULE (invented example)

Policy Number: P/141100/01/2026/004521
Period of Insurance: From 15/03/2026 to 14/03/2027
Date of First Inception: 15/03/2024
Policy Type: Family Floater

Sum Insured (Rs.): 7,50,000
Cumulative Bonus: Rs. 75,000
Deductible: Nil
Co-payment: 10%
Room Rent Limit: Rs. 7,500 per day
Room Category: Single Private Room

Premium (Rs.): 24,310
\fDETAILS OF INSURED PERSONS
Sr  Name               Relationship   Date of Birth
1   Rohan Mehta        Self           02/08/1984
2   Anita Mehta        Spouse         19/11/1986
3   Kabir Mehta        Son            05/01/2015

Pre-existing Diseases declared: Hypertension
Nominee: Anita Mehta
`,
  estimate: `CITY CARE HOSPITAL - ESTIMATE FOR PLANNED ADMISSION
Patient: R. Mehta            Procedure: Laparoscopic hernia repair

1. Room rent (Single AC)   3 days   6,000        18,000
2. Surgeon fees                                   55,000
3. Anaesthetist fees                              15,000
4. OT charges                                     22,000
5. Hernia mesh (implant)                          18,500
6. Pharmacy and medicines                         12,400
7. Lab investigations                              6,300
8. Surgical gloves and disposables                 1,800

Estimated total                                 1,49,000
Advance payable                                   50,000
`,
  procedure: "Laparoscopic hernia repair",
  admission: "2026-12-01",
  days: 3,
  age: 42,
};
