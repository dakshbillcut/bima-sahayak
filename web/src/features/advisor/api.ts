/**
 * A1 advisor: the fit report and conversation turns, with fixture mode.
 * Nothing is computed here; every figure comes from the server's tools.
 */
import { ApiError } from "../../lib/api";
import type { Answer } from "../assistant/api";

export type SlotValue = { value: unknown; source: "user" | "chat" | "assumed" | "not_provided";
                          note: string | null };
export type Profile = Record<string, SlotValue>;
export type ProfileRow = { slot: string; value: unknown; source: string; source_label: string;
                           note: string | null; required: boolean };

export type Condition = { condition: string; status: "met" | "not_met" | "not_stated";
                          detail: string; note: string | null; date: string | null;
                          citation: { page: number | null; quote: string | null } | null };
export type ClaimRun = { key: string; name: string; member_index: number; bill: number;
                         policy_pays: number; you_pay: number; admission_date: string;
                         repudiated: boolean; grounds: string[];
                         steps: { label: string; amount: number; clause_id: string | null;
                                  page: number | null; because: string }[] };
export type Term = { label: string; display: string; reason: string; page: number | null;
                     quote: string };
export type PolicyFit = {
  position?: number; doc_id: string; product: string; insurer: string; uin: string | null;
  eligibility: { status: "eligible" | "unconfirmed" | "not_eligible"; conditions: Condition[];
                 never_checked: string[] };
  claims: ClaimRun[]; total_bill: number; total_you_pay: number;
  expected_you_pay_per_year: number;
  premium: { known: boolean; amount: number | null; source: string; reason: string | null };
  terms_to_watch: Term[];
  ped_waiting_period: { months: number | null; ends: string | null; note: string | null };
  scorecard: { available: boolean; entity?: string; reason?: string; warning?: string;
               published?: { display: string; definition: string; period: string }[] };
  porting: null | { same_policy: boolean; window?: { opens: string; closes: string } | null;
                    waiting_periods?: { kind: string; remaining_months: number;
                                        new_policy_months: number }[] | null };
  tradeoff: null | { next_product: string; difference_you_pay: number;
                     difference_premium: number | null; tied_on_criterion: boolean;
                     driven_by: null | { claim: string; you_pay: number; next_you_pay: number } };
};
export type FitReport = {
  ready: boolean; missing: string[]; criterion?: string; criterion_label?: string;
  price_level?: number; room_rate_per_day?: number; assumptions?: string[];
  basket?: { claims: { name: string; member_index: number; bill: number;
                       citation: { row: string; page: number; rate: number } }[];
             total_bill: number; notes: string[]; price_note: string };
  policies?: PolicyFit[]; not_eligible?: PolicyFit[];
  sensitivity?: { variants: { price_level: number; room_rate_per_day: number;
                              positions_changed: number }[] };
  counts?: Record<string, number>; notice: string; notice_hi: string;
  profile_table?: ProfileRow[];
};
export type Turn = {
  reply: { text: string; lang: "en" | "hi"; source: "template" | "model"; fell_back: boolean;
           fallback_reason: string | null;
           lock: { passed: boolean; violations: { kind: string; raw: string }[] } };
  intent: string; understood: string[]; profile: Profile; profile_table: ProfileRow[];
  missing: string[]; next_question: string | null; fit: unknown; answer: Answer | null;
  notice: string;
};

async function post<T>(path: string, body: object, fixture: string): Promise<T> {
  if (__USE_FIXTURES__) {
    const r = await fetch(`./fixtures/${fixture}.json`);
    if (!r.ok) throw new ApiError(`fixture ${fixture} missing`, r.status);
    return (await r.json()) as T;
  }
  const r = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const reply = await r.json();
  if (!r.ok) throw new ApiError(reply.error ?? `${path} failed`, r.status, reply.kind);
  return reply as T;
}

export function fit(profile: Profile): Promise<FitReport> {
  return post<FitReport>("/api/advisor/fit", { profile }, "advisor_fit");
}

let fixtureTurn = 0;
export function turn(body: { message: string; profile: Profile; asking: string | null;
                             lang: string; use_model: boolean; policy?: { doc_id: string };
                             history: { role: string; text: string }[] }): Promise<Turn> {
  // Fixture mode replays the recorded turns in order.
  const names = ["assistant_turn", "assistant_turn_fit", "assistant_turn_hi",
                 "assistant_turn_explain"];
  const name = /[ऀ-ॿ]/.test(body.message) ? "assistant_turn_hi"
    : body.policy ? "assistant_turn_explain" : names[Math.min(fixtureTurn++, 1)];
  return post<Turn>("/api/assistant/turn", body, name);
}
