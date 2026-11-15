/**
 * A5 — appeal writer: API calls, with fixture mode.
 *
 * Nothing here computes money or dates. The fact sheet, the eligibility
 * result and the letter all come from the backend; the screen only shows
 * them and lets the user edit the letter's wording.
 */
import { ApiError } from "../../lib/api";

export type Deduction = {
  label: string; amount: number; clause_id: string | null;
  rule: string | null; because: string;
};

export type FactSheet = {
  insurer: string; policy_no: string; claim_id: string; sum_insured: number;
  gross_billed: number; engine_payable: number; insurer_paid: number; disputed: number;
  deductions_disputed: Deduction[]; deductions_supported: Deduction[];
  precedents: { case_no: string; insurer: string; awarded_amount: number | null }[];
  precedents_dropped: number; dates: Record<string, string>;
  clauses_cited: string[]; rules_cited: string[]; notes: string[];
};

export type Finding = {
  rule: string; requirement: string; passed: boolean | null; detail: string;
};

export type Eligibility = {
  status: "eligible" | "eligible_capped" | "representation_first" | "not_yet"
        | "out_of_time" | "barred";
  headline: string; findings: Finding[];
  open_from?: string | null; filing_deadline?: string | null;
};

export type Violation = { kind: string; raw: string; reason: string; severity?: string };

export type Letter = {
  kind: "grievance" | "ombudsman"; text: string; source: string; attempts: number;
  violations_before: Violation[]; violations_after: Violation[]; model: string;
  notes: string[]; missing_required: string[]; disclaimer: string;
};

export type Suggestion = {
  case_no: string; insurer_normalised: string | null; centre: string | null;
  award_year: number | null; outcome: string; denial_grounds: string[];
  source_doc: string | null; source_page_start: number | null; award_id: string;
};

export type AppealResponse = {
  kind: "grievance" | "ombudsman"; eligibility: Eligibility; fact_sheet: FactSheet;
  letter: Letter; source_of_rules: { instrument: string; version: string;
                                     retrieved: string; url: string };
  offline: boolean;
  precedent_suggestions?: { available: boolean; awards: Suggestion[]; method?: string;
                            caution?: string; reason?: string };
};

export type Exported = {
  filename: string; mime: string; content_base64: string; bytes: number;
  kind: string; letter_source: string; violations: Violation[];
  unsupported_characters: string[]; note: string; disclaimer: string;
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

/** The letter, from the claim understander's confirmed request. */
export function claimAppeal(req: Record<string, unknown>): Promise<AppealResponse> {
  return __USE_FIXTURES__ ? fixture<AppealResponse>("claim_appeal")
    : post<AppealResponse>("/api/claim/appeal", req);
}

/** The same letter as a Word or PDF file; `edited_text` is re-checked. */
export function exportLetter(req: Record<string, unknown>): Promise<Exported> {
  return __USE_FIXTURES__ ? fixture<Exported>("appeal_export")
    : post<Exported>("/api/appeal/export", req);
}

/** Save a base64 file returned by the backend. */
export function download(file: Exported): void {
  const bytes = Uint8Array.from(atob(file.content_base64), (c) => c.charCodeAt(0));
  const url = URL.createObjectURL(new Blob([bytes], { type: file.mime }));
  const a = document.createElement("a");
  a.href = url;
  a.download = file.filename;
  a.click();
  URL.revokeObjectURL(url);
}
