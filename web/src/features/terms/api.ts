/**
 * A3 — terms to watch: API call, with fixture mode. Nothing computed here.
 */
import { ApiError } from "../../lib/api";

export type MarketFlag = {
  term: string; label: string; display: string; worse_than: number; n: number;
  worse_than_pct: number; reason: string; page: number | null; quote: string;
  clause_id: string | null; ground: string | null;
};

export type ClauseHit = {
  clause_id: string; page: number; heading: string | null; text: string;
  probability: number; status: "flag" | "possible";
};

export type FlagPrecision = {
  out_of_fold: number; ci95: [number, number]; weighted: number | null;
  weighted_ci95: [number, number] | null;
};

export type WordingFlag = {
  why: string; threshold: number | null; precision: FlagPrecision | null;
  threshold_basis: "human_cv" | "silver_dev"; provisional: boolean; flagged: ClauseHit[]; flagged_total: number; possible: ClauseHit[];
  possible_not_listed: number;
};

export type Ground = {
  complaints: number; decided: number; for_policyholder: number;
  share_for_policyholder: number; ci95: [number, number]; flags: string[];
  examples: { award_id: string; case_no: string | null; year: string | null;
              outcome: string; excerpt: string; names_removed: boolean }[];
};

export type Terms = {
  policy: { doc_id: string; insurer: string; product_name: string; uin: string | null };
  market: { flags: MarketFlag[]; not_stated: string[]; population: number; rule: string;
            not_compared: string[] };
  wording: { available: boolean; reason?: string; flags?: Record<string, WordingFlag>;
             threshold_status?: string; precision_target?: number };
  evidence: { available: boolean; grounds: Record<string, Ground>;
              baseline?: { share_for_policyholder: number; decided: number };
              caveats?: string[]; award_text_note?: string };
  disclaimer: string;
};

export async function getTerms(docId: string): Promise<Terms> {
  if (__USE_FIXTURES__) {
    const r = await fetch("./fixtures/terms.json");
    if (!r.ok) throw new ApiError("fixture terms missing", r.status);
    return (await r.json()) as Terms;
  }
  const r = await fetch("/api/terms", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ policy: { doc_id: docId } }),
  });
  const body = await r.json();
  if (!r.ok) throw new ApiError(body.error ?? "/api/terms failed", r.status, body.kind);
  return body as Terms;
}
