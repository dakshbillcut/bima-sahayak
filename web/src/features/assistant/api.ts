/**
 * A1 — the policy explainer: API calls, with fixture mode. Nothing computed here.
 */
import { ApiError } from "../../lib/api";

export type Citation = {
  doc_id?: string; product_name?: string; clause_id?: string; section: string | null;
  page: number; quote: string; source?: string; url?: string;
};

export type ClauseShown = {
  clause_id: string; page: number; section: string | null; text: string;
  score: number; query_coverage: number;
};

export type Answer = {
  question: string; lang: "en" | "hi"; route: string; text: string;
  citations: Citation[]; clauses: ClauseShown[];
  facts: Record<string, string[]>; tool_calls: { tool: string; args: object; ok: boolean }[];
  abstained: boolean; needs: string[]; source: "template" | "model";
  lock: { passed: boolean; violations: { kind: string; raw: string; reason: string }[] };
};

export type AskReply = {
  policy: { doc_id: string; insurer: string; product_name: string; uin: string | null };
  answer: Answer;
  disclaimer: string;
  result?: { options: { room: string; bill: number; policy_pays: number; you_pay: number;
                        steps: { label: string; amount: number; clause_id: string | null;
                                 because: string }[] }[] } | null;
};

/** Fixture mode serves one recorded answer per kind of question. */
function fixtureFor(question: string): string {
  if (/[ऀ-ॿ]/.test(question)) return "assistant_ask_hi";
  if (/mean|define|matlab/i.test(question)) return "assistant_ask_define";
  if (/space|travel/i.test(question)) return "assistant_ask_abstain";
  if (/would i pay|will i pay|how much/i.test(question)) return "assistant_ask_scenario";
  return "assistant_ask";
}

async function post(path: string, body: object, fixture: string): Promise<AskReply> {
  if (__USE_FIXTURES__) {
    const r = await fetch(`./fixtures/${fixture}.json`);
    if (!r.ok) throw new ApiError(`fixture ${fixture} missing`, r.status);
    return (await r.json()) as AskReply;
  }
  const r = await fetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  const reply = await r.json();
  if (!r.ok) throw new ApiError(reply.error ?? `${path} failed`, r.status, reply.kind);
  return reply as AskReply;
}

export function ask(docId: string, question: string, lang: string): Promise<AskReply> {
  return post("/api/assistant/ask", { policy: { doc_id: docId }, question, lang },
              fixtureFor(question));
}

/** "What would I pay?": `bill_total` is the total, room included (28 Nov). */
export function scenario(docId: string, p: { bill_total: number; sum_insured: number;
                                             days: number; room_rate?: number }
                         ): Promise<AskReply> {
  return post("/api/assistant/scenario", { policy: { doc_id: docId }, ...p },
              "assistant_scenario");
}
