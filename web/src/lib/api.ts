/**
 * The only place the frontend talks to the backend.
 *
 * Two rules the redesign must keep:
 *
 * 1. **The frontend never computes money, scores or dates.** Every rupee
 *    figure on screen is a number the engine returned, rendered as-is. If a
 *    value you need is not in the response, add it to the API -- do not derive
 *    it here, because a derived figure can disagree with the audit trail, and
 *    the audit trail is the point.
 * 2. **Fixture mode must stay working.** `npm run dev:fixtures` serves the
 *    recorded responses in `web/fixtures/` with no backend running.
 */

export type GateInfo = {
  checked: number;
  is_engine_answer: boolean;
  flagged: boolean;
  violations: string[];
  p_lo: number | null;
  p_hi: number | null;
  relative_width: number | null;
  engine_answer_flagged: boolean;
  repudiated: boolean;
  grounds: string[];
};

export type Step = {
  label: string;
  amount: number;
  running_total: number;
  clause_id: string | null;
  rule: string;
  because: string;
};

export type BillLine = {
  description: string;
  head: string;
  amount: number;
  non_payable: boolean;
  reason: string | null;
};

export type Adjudication = {
  claim_id: string;
  outcome: string;
  gross: number;
  admissible: number;
  payable: number;
  total_deducted: number;
  steps: Step[];
  repudiation_grounds: string[];
  warnings: string[];
  lines: BillLine[];
  explain: string;
  eligible_room_per_day: number;
  room_charged_per_day: number;
  length_of_stay_days: number;
  gate: GateInfo;
};

export type Capabilities = {
  mode: "offline" | "online";
  requested_mode: string;
  llm: boolean;
  voice: boolean;
  explanations: "model" | "template";
  reason: string;
};

export type Health = {
  ok: boolean;
  api_version: string;
  capabilities: Capabilities;
  models: { loaded: string[]; missing: string[]; reason: string };
  engine: string;
  gate: string;
};

export type Scenario = {
  id: string;
  name: string;
  blurb: string;
  policy: Record<string, number | boolean>;
  claim: Record<string, unknown>;
};

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly kind?: string) {
    super(message);
  }
}

async function fixture<T>(name: string): Promise<T> {
  const r = await fetch(`./fixtures/${name}.json`);
  if (!r.ok) throw new ApiError(`fixture ${name} missing`, r.status);
  return (await r.json()) as T;
}

async function call<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await r.text();
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new ApiError(`${path} returned non-JSON (${r.status})`, r.status);
  }
  if (!r.ok) {
    const e = parsed as { error?: string; kind?: string };
    throw new ApiError(e.error ?? `${path} failed`, r.status, e.kind);
  }
  return parsed as T;
}

export async function getHealth(): Promise<Health> {
  if (__USE_FIXTURES__) return fixture<Health>("health");
  return call<Health>("/api/health");
}

export async function getScenarios(): Promise<Scenario[]> {
  if (__USE_FIXTURES__) {
    const f = await fixture<{ scenarios: Scenario[] }>("scenarios");
    return f.scenarios;
  }
  const f = await call<{ scenarios: Scenario[] }>("/api/scenarios");
  return f.scenarios;
}

export async function adjudicate(payload: {
  policy: Record<string, unknown>;
  claim: Record<string, unknown>;
  candidate?: number;
}): Promise<Adjudication> {
  if (__USE_FIXTURES__) {
    // Fixtures are recorded per scenario; the slider is disabled in this mode
    // because recomputing a settlement is the backend's job, never the UI's.
    const id = (payload.claim as { _fixture?: string })._fixture ?? "room_upgrade";
    return fixture<Adjudication>(`adjudicate_${id}`);
  }
  return call<Adjudication>("/api/adjudicate", payload);
}

/** Indian digit grouping, for display only. Never used to compute. */
export const inr = (n: number): string =>
  "₹" + Math.round(n).toLocaleString("en-IN");

// ---------------------------------------------------------------- V0 types

export type ProcedureHit = {
  code: string;
  name: string;
  cost: number;
  source: string;
  year: string;
};

export type EstimateOption = {
  room: string;
  room_rate_per_day: number;
  multiple_of_entitlement: number;
  bill: number;
  policy_pays: number;
  you_pay: number;
  steps: Step[];
  within_entitlement: boolean;
  proportionate_deduction: number;
};

export type Estimate = {
  procedure: {
    name: string; base_cost: number; city_tier: string;
    tier_multiplier: number; adjusted_cost: number; source: string; days: number;
  };
  policy: { sum_insured: number; eligible_room_per_day: number; room_cap_pct: number };
  options: EstimateOption[];
  best_for_you: string;
  upgrade_cost: number | null;
  assumptions: string[];
  disclaimer: string;
};

export async function searchProcedures(
  query: string, limit = 20,
): Promise<ProcedureHit[]> {
  if (__USE_FIXTURES__) {
    const f = await fixture<{ results: ProcedureHit[] }>("procedures");
    const q = query.toLowerCase();
    return f.results.filter((r) => r.name.toLowerCase().includes(q)).slice(0, limit);
  }
  const f = await call<{ results: ProcedureHit[] }>("/api/procedures", { query, limit });
  return f.results;
}

export async function estimate(payload: {
  policy: Record<string, unknown>;
  procedure_cost: number;
  procedure_name?: string;
  procedure_source?: string;
  procedure_year?: string;
  city_tier?: string;
  days?: number;
}): Promise<Estimate> {
  if (__USE_FIXTURES__) return fixture<Estimate>("estimate");
  return call<Estimate>("/api/estimate", payload);
}

// ---------------------------------------------------------------- W2 types

export type PreauthField = {
  section: string; label: string; value: string;
  source: string; fill_at_hospital: boolean;
};

export type PreauthFlag = {
  severity: "stop" | "warn" | "info";
  title: string; detail: string; clause_id: string | null;
};

export type Preauth = {
  source: {
    form: string; circular: string; dated: string;
    effective: string; retrieved: string; url: string;
  };
  fields: PreauthField[];
  flags: PreauthFlag[];
  checklist: { item: string; why: string }[];
  expected: {
    bill: number; policy_pays: number; you_pay: number; steps: Step[];
    room_rate_per_day: number; eligible_room_per_day: number; days: number;
    assumptions: string[]; disclaimer: string;
  };
  blank_count: number;
  filled_count: number;
};

export async function buildPreauth(payload: {
  policy: Record<string, unknown>;
  patient: Record<string, unknown>;
  admission: Record<string, unknown>;
  procedure_cost: number;
  procedure_name?: string;
}): Promise<Preauth> {
  if (__USE_FIXTURES__) return fixture<Preauth>("preauth");
  return call<Preauth>("/api/preauth", payload);
}

// ---------------------------------------------------------------- V1 types

export type PolicyFindings = {
  has_definitions_section?: boolean;
  dangling_references?: number;
  deep_chains?: number;
  undefined_terms?: number;
  discretion_by_kind?: Record<string, number>;
  duplicated_standard?: string[];
  standard_codes_cited?: number;
};

export type PolicyRow = {
  doc_id: string; insurer: string; product: string; uin: string | null;
  clarity: number | null; coverage: number | null;
  coverage_reason: string; n_defaults: number;
  findings: PolicyFindings;
};

export type PolicySummary = {
  available: boolean;
  reason?: string;
  summary?: {
    n_specs: number; n_clarity_scored: number; n_coverage_scored: number;
    n_no_room_rule: number; clarity_mean: number; coverage_mean: number;
    mean_defaults_used: number; distinct_coverage_scores: number;
    kendall_tau_b_vs_basket_b: number;
  };
  on_screen?: string;
  computed_at?: string;
};

export async function getPolicySummary(): Promise<PolicySummary> {
  if (__USE_FIXTURES__) return fixture<PolicySummary>("policies_summary");
  return call<PolicySummary>("/api/policies/summary");
}

export async function getPolicies(sort: string, insurer?: string): Promise<{
  available: boolean; policies: PolicyRow[]; count: number;
  insurers: string[]; on_screen: string;
}> {
  if (__USE_FIXTURES__) {
    const f = await fixture<{ available: boolean; policies: PolicyRow[];
      count: number; insurers: string[]; on_screen: string }>("policies");
    return f;
  }
  return call("/api/policies", { sort, insurer });
}
