/**
 * W1 — the scorecard's own API call (Track B).
 *
 * Kept in the feature folder so the shared `lib/api.ts` stays Track A's.
 * Fixture mode reads `web/fixtures/scorecard.json`, recorded from the real
 * endpoint, so the screen works with no backend running.
 */
export type AwardLine = {
  awards: number;
  outcomes: Record<string, number>;
  determined: number;
  decided_for_policyholder: number;
  share_for_policyholder: number | null;
  wilson_95: [number, number] | null;
  years: [number, number] | null;
  dated: number;
  top_grounds: [string, number][];
};

export type PublishedFigure = {
  figure: "repudiated_share" | "paid_within_1_month" | "ombudsman_awards_for_complainant";
  display: string;
  value: number;
  k: number;
  n: number;
  ci95: [number, number] | null;
  definition: string;
  form: string;
  period: string;
  period_basis: string;
  page: number | null;
  check_status: string;
  source_url: string | null;
  other_closures?: { count: number; label_as_printed: string } | null;
  [k: string]: unknown;
};

export type HeldBack = { figure: string; form: string; reason: string };

export type ScorecardCard = {
  entity: string;
  sector: "life" | "general" | "health";
  successor_note: string;
  successor_verified: string;
  ombudsman_awards: Record<string, AwardLine>;
  published: PublishedFigure[];
  held_back?: HeldBack[];
  clarity: unknown;
  not_published: Record<string, { status: string; source: unknown }>;
};

export type Scorecard = {
  warning: string;
  rules: string[];
  order: string;
  sources_available: Record<string, boolean>;
  corpus: { awards_after_text_dedup: number; duplicates_dropped: number };
  insurers: ScorecardCard[];
};

export async function getScorecard(sector?: string): Promise<Scorecard> {
  if (__USE_FIXTURES__) {
    const r = await fetch("./fixtures/scorecard.json");
    if (!r.ok) throw new Error("fixture scorecard missing");
    const all = (await r.json()) as Scorecard;
    return sector ? { ...all, insurers: all.insurers.filter((c) => c.sector === sector) } : all;
  }
  const r = await fetch("/api/scorecard", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(sector ? { sector } : {}),
  });
  const body = await r.json();
  if (!r.ok) throw new Error(body.error ?? `HTTP ${r.status}`);
  return body as Scorecard;
}
