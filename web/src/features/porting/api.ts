/**
 * W4 — porting advisor API calls (Track B), with fixture mode.
 */
export type PolicyRow = {
  spec: string;
  insurer: string;
  uin: string | null;
  document: string;
  source_url: string | null;
  portability_clause_found: boolean;
  scores: ScoreRow | null;
};

export type ScoreRow = {
  clarity: number | null;
  coverage: number | null;
  coverage_reason: string | null;
  coverage_defaults_used: number;
  defaults_note: string | null;
};

export type ChecklistStep = {
  when: string;
  what: string;
  basis: string;
  page: number | null;
  quote: string | null;
  status: "past" | "today" | "upcoming";
};

export type BasketRow = {
  key: string;
  claim: string;
  bill: number;
  you_pay_current: number;
  you_pay_considered: number;
  grounds_current: string[];
  grounds_considered: string[];
};

export type WaitRow = {
  kind: string;
  exclusion_code: string | null;
  new_policy_months: number;
  served_months: number;
  remaining_on_ported_sum_insured: number;
  remaining_on_increase: number | null;
  clause: { page: number; quote: string } | null;
};

export type PortingResult = {
  disclaimer: string;
  window:
    | { opens: string; closes: string; renewal: string; open_today: boolean;
        days_until_close: number; page: number; quote: string; from_policy: string }
    | { status: string; advice: string };
  credits_transferable: { value?: string[]; page?: number; quote?: string; status?: string };
  waiting_periods_on_new_policy: WaitRow[];
  increase_restarts_waits: { value?: boolean; page?: number; quote?: string; status?: string };
  checklist: ChecklistStep[];
  scores: { current: ScoreRow | null; considered: ScoreRow | null; note: string | null };
  basket: BasketRow[];
  not_shown: string[];
  insurer_links: string[];
};

async function post<T>(path: string, body: unknown, fixture: string): Promise<T> {
  if (__USE_FIXTURES__) {
    const r = await fetch(`./fixtures/${fixture}.json`);
    if (!r.ok) throw new Error(`fixture ${fixture} missing`);
    return (await r.json()) as T;
  }
  const r = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const out = await r.json();
  if (!r.ok) throw new Error(out.error ?? `HTTP ${r.status}`);
  return out as T;
}

export const listPolicies = () =>
  post<{ policies: PolicyRow[]; disclaimer: string }>("/api/porting/policies", {},
                                                      "porting_policies");

export const compare = (payload: {
  current_spec: string; target_spec: string; continuous_months: number;
  old_sum_insured: number; new_sum_insured: number; renewal_date: string;
}) => post<PortingResult>("/api/porting", payload, "porting_example");
