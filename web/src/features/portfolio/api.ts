/**
 * A6 — My policies: API calls, with fixture mode.
 *
 * Nothing is computed here. Every rupee, date, range and gap on the screen is
 * a value the backend returned (bima.portfolio.check).
 */
import { ApiError } from "../../lib/api";

export type Member = {
  name?: string; age: number; sex?: "male" | "female" | null; relation?: string;
  annual_income?: number | null; dependant?: boolean | null;
};

export type HealthIn = {
  id: string; label?: string; kind?: "indemnity" | "benefit";
  policy?: { doc_id?: string; spec?: unknown; typed?: Record<string, number | string | boolean> };
  schedule_text?: string; schedule_pdf_base64?: string;
  personal?: Record<string, unknown>; covers: number[]; floater?: boolean;
  premium?: number; premium_frequency?: string;
};

export type LifeIn = {
  id: string; label?: string; schedule_text?: string; schedule_pdf_base64?: string;
  life_assured?: number | null; insurer?: string; product_name?: string; uin?: string;
  plan_type?: string; sum_assured?: number; premium?: number; premium_frequency?: string;
  start?: string; end?: string; next_due?: string;
};

export type CheckRequest = {
  today?: string;
  household: { members: Member[]; price_level?: number; room_rate?: number;
               plans_child?: boolean; life_multiple?: number };
  health: HealthIn[]; life: LifeIn[];
};

export type Field = { field: string; value: unknown; page: number; quote: string; conflict: boolean };

export type ReadResult = {
  kind: "health" | "life"; detected: string; fields: Field[];
  conflicts: Record<string, unknown[]>; notes: string[]; stored: boolean; privacy: string;
  check: string; next: string;
  library_matches?: { doc_id: string; uin: string; insurer: string; product_name: string;
                      matched_on: string }[];
  plan_type?: { value: string | null; from: string };
};

export type Citation = { document: string; ref: string; dated: string; file: string;
                         clause: string; page: number; quote: string };

export type Step = { label: string; amount: number; clause_id: string | null; page: number | null;
                     rule: string; because: string };

export type ClaimRow = {
  member_index: number; member: string; key: string; name: string; maternity: boolean;
  bill: number; covered_by: string[];
  policies: { id: string; name: string; pays: number; you_pay: number; outcome: string;
              grounds: string[]; steps: Step[] }[];
  pays_low: number; pays_high: number; you_pay_low: number; you_pay_high: number;
  exact: boolean; basis: string;
  citation: { source: string; page: number; serial: number; row: string; rate: number };
};

export type MemberRow = {
  member_index: number; member: string; policies: string[]; basket_bill: number;
  basket_you_pay_low: number; basket_you_pay_high: number;
  expected_you_pay_per_year_low: number; expected_you_pay_per_year_high: number;
  admissions_per_year: number;
};

export type Portfolio = {
  today: string; notice: string; synthetic_note: string; stored: boolean; privacy: string;
  policies: { policy: string; kind: "health" | "life"; name: string; source: string;
              covers?: string[]; life_assured?: string | null; sum_insured?: number | null;
              sum_insured_source?: string; sum_assured?: number | null;
              sum_assured_source?: string; plan_type?: string | null; floater?: boolean | null;
              run?: boolean; not_run_because?: string | null; notes: string[];
              see_also?: string | null }[];
  renewals: { policy: string; name: string; kind: string; what?: string; date: string | null;
              days_left?: number; within_window?: boolean; past?: boolean;
              grace_note?: string | null; rule?: Citation | null; source_label?: string;
              note?: string }[];
  premiums: { policies: { policy: string; name: string; premium: number | null;
                          frequency: string | null; source_label: string;
                          per_year: number | null }[];
              per_year_known: number; not_stated: string[]; frequency_not_stated: string[];
              note: string };
  overlaps: { member: string; policies: string[]; risk: string; what_it_means: string;
              rule: Citation }[];
  gaps: { kind: string; member: string | null; detail: string }[];
  underinsurance: {
    price_level: number; room_rate_per_day: number; claims: ClaimRow[]; members: MemberRow[];
    floaters: { policy: string; name: string; floater_source: string; bill: number;
                you_pay_same_year: number; you_pay_separate_years: number;
                extra_from_sharing: number;
                claims: { member: string; key: string; bill: number; pays: number;
                          sum_insured_used_before: number }[] }[];
    waiting_periods: { policy: string; known: boolean; kind?: string; months?: number;
                       ends?: string; clause_id?: string | null; page?: number | null;
                       note?: string }[];
    totals: { basket_bill: number; basket_you_pay_low: number; basket_you_pay_high: number;
              expected_you_pay_per_year_low: number; expected_you_pay_per_year_high: number };
  };
  sensitivity: { price_level: number; basket_bill: number; basket_you_pay_low: number;
                 basket_you_pay_high: number }[];
  life_cover: { multiple: number | null; multiple_source: string; multiple_note: string;
                note: string;
                members: { member: string; annual_income: number | null; cover: number;
                           cover_years_of_income: number | null; multiple: number | null;
                           target: number | null; shortfall: number | null;
                           not_counted: string[] }[] };
  assumptions: string[];
  method: { basket: string; when: string; several_policies: Citation };
};

export type Example = { request: CheckRequest; documents: Record<string, string>;
                        synthetic_note: string };

async function post<T>(path: string, body: unknown, fixture: string): Promise<T> {
  if (__USE_FIXTURES__) {
    const r = await fetch(`./fixtures/${fixture}.json`);
    if (!r.ok) throw new ApiError(`fixture ${fixture} missing`, r.status);
    return (await r.json()) as T;
  }
  const r = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const out = await r.json();
  if (!r.ok) throw new ApiError(out.error ?? `${path} failed`, r.status, out.kind);
  return out as T;
}

export const getExample = () => post<Example>("/api/portfolio/example", {}, "portfolio_example");

export const readDocument = (body: { text?: string; pdf_base64?: string; kind?: string }) =>
  post<ReadResult>("/api/portfolio/read", body,
                   body.kind === "life" ? "portfolio_read_life" : "portfolio_read");

export const checkPortfolio = (req: CheckRequest) =>
  post<Portfolio>("/api/portfolio/check", req, "portfolio_check");

export const searchLibrary = (query: string) =>
  post<{ results: { doc_id: string; uin: string; insurer: string; product_name: string }[] }>(
    "/api/mypolicy/library", { query }, "mypolicy_library");
