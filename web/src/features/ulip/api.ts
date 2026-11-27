/**
 * A7 — ULIP and endowment true cost: API calls, with fixture mode.
 *
 * Nothing is computed here. Every IRR, rupee figure and flag on the screen is
 * a number the backend returned (bima.ulip.analyse).
 */
import { ApiError } from "../../lib/api";

export type Row = {
  year: number; premium: number | null; mortality: number | null;
  other_charges: number | null; gst: number | null; fund_end: number | null;
  surrender: number | null; death_benefit: number | null;
  survival_benefit: number | null; maturity_benefit: number | null;
  premium_allocation: number | null; policy_admin: number | null;
  guarantee: number | null; fmc: number | null; line: number | null; page: number | null;
};

export type Scenario = {
  label: "4%" | "8%" | "guaranteed"; gross_pct: number | null; rows: Row[];
  printed_net_yield_pct: number | null;
};

export type Illustration = {
  kind: "linked" | "non_linked"; participating: boolean | null; annexure: number | null;
  product_name: string | null; insurer: string | null; uin: string | null;
  age: number | null; policy_term: number; premium_term: number;
  sum_assured: number | null; annual_premium: number;
  premium_paid_year1: number | null; premium_paid_later: number | null;
  scenarios: Scenario[];
  source: { kind: "parsed" | "manual" | "synthetic"; file: string | null; note: string | null;
            synthetic: boolean };
};

export type Parsed = {
  layout: number | null; illustration: Illustration | null; unread: string[];
  warnings: string[]; confirmed: boolean; privacy: string; next: string;
};

export type Citation = {
  document: string; ref: string; dated: string; clause: string; page: number; quote: string;
};

export type W5 = {
  phrase_family: string; pattern: string | null; ratio: number; source: string; report: string;
  caveat: string;
  mis_selling: { mentions: number; of: number; share_pct: number; wilson95_pct: [number, number] };
  other_life: { mentions: number; of: number; share_pct: number; wilson95_pct: [number, number] };
};

export type Flag = {
  id: string; title: string; status: "raised" | "clear" | "not_checked"; detail: string;
  basis: string[]; rules: Citation[]; w5: W5 | null;
  threshold: { key: string; value: number; kind: "judgement"; label: string } | null;
};

export type Alternative = {
  gross_pct: number; expense_pct: number; net_pct: number; term_cover: number | null; term_years: number;
  term_premium: number | null; policy_value: number | null;
  break_even_term_premium: number | null; break_even_note?: string | null;
  final_value: number | null; difference: number | null; alternative_irr_pct: number | null;
  shortfall_years: number[];
  death_benefits: { year: number; policy: number; alternative: number }[];
};

export type ScenarioResult = {
  label: string; gross_pct: number | null; maturity_value: number | null; maturity_from: string;
  irr_pct: number | null; irr_note: string | null; printed_net_yield_pct: number | null;
  net_yield_gap_pp: number | null; reduction_in_yield_pp: number | null;
  printed_reduction_in_yield_pp: number | null;
  surrender: { year: number; value: number; irr_pct: number | null; paid_in: number }[];
  charges: {
    available: boolean; reason: string | null; premiums_total: number;
    no_charge_value?: number; cost_at_maturity?: number; cost_note?: string;
    totals?: Record<string, number | null>; total?: number;
    total_pct_of_premiums?: number | null; part_b?: boolean;
  };
  alternatives: Alternative[];
};

export type AssumptionRow = {
  key: string; kind: "assumption" | "input" | "judgement"; basis: string;
  value: number | boolean | null; default: number | boolean | null;
};

export type Analysis = {
  disclaimer: string; illustrative_only: string | null; synthetic: boolean;
  synthetic_note: string | null; illustration: Illustration; warnings: string[];
  conventions: string[]; premiums_total: number; outlays: number[];
  scenarios: ScenarioResult[]; assumptions: AssumptionRow[]; flags: Flag[];
  net_yield_rule: Citation | null; privacy: string;
  product: null | {
    uin: string;
    decoded: { insurer_registration: string; nature: string; linked: boolean } | null;
    listed: { product_name: string; insurer: string; status: string; approved: string | null;
              closed: string | null; source: string; source_date: string } | null;
    lifespec: LifeSpecDoc[]; lifespec_note: string | null;
  };
};

export type Sourced = { value: number | boolean | string | null; page?: number; quote?: string;
                        reason?: string };
export type LifeSpecDoc = {
  uin: string; product_name: string; file: string; free_look_days: Sourced;
  surrender_after_years: Sourced; policy_loan: Sourced;
  charges: Record<string, Sourced>;
};

export type Example = {
  ulip_text: string; endowment: Illustration; endowment_text: string;
  synthetic_note: string; disclaimer: string;
};

export type Assumptions = {
  term_premium?: number | null; term_cover?: number | null; term_years?: number | null;
  expense_ratio_pct?: number; income?: number | null;
  max_age_at_maturity?: number; retirement_age?: number; premium_income_max_pct?: number;
  irr_gap_pp?: number; net_yield_gap_pp?: number;
  told_guaranteed?: boolean | null; told_deposit?: boolean | null; sold_at_bank?: boolean | null;
};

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

export const getExample = () => post<Example>("/api/ulip/example", {}, "ulip_example");

export const parseText = (text: string) =>
  post<Parsed>("/api/ulip/parse", { text }, "ulip_parse");

export const analyse = (illustration: Illustration, assumptions: Assumptions) =>
  post<Analysis>("/api/ulip/analyse", { illustration, confirmed: true, assumptions },
                 assumptions.term_premium ? "ulip_analyse_term"
                   : illustration.kind === "linked" ? "ulip_analyse" : "ulip_analyse_endowment");
