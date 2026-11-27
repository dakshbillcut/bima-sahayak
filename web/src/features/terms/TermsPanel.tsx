/**
 * A3 — "Terms to watch" for one policy: three kinds of flag, each with the
 * clause, the reason in plain words, and evidence. Used on its own screen and
 * inside "My policy". Shows nothing it did not receive from /api/terms.
 */
import { useEffect, useState } from "react";
import { getTerms, type Terms } from "./api";

const FLAG_NAMES: Record<string, string> = {
  ambiguous: "Can be read two ways",
  discretionary: "Left to the insurer's opinion",
  undefined_term: "Key word not defined",
  hidden_limitation: "Limit placed where you would not look",
};

const GROUND_NAMES: Record<string, string> = {
  policy_exclusion: "an exclusion", pre_existing_disease: "pre-existing disease",
  non_disclosure: "non-disclosure", waiting_period: "a waiting period",
  not_medically_necessary: "'not medically necessary'", late_submission: "late submission",
  non_payable_items: "non-payable items", late_intimation: "late intimation",
  sub_limit: "a sub-limit", outside_scope: "outside the policy's scope",
  room_rent_proportionate: "room rent or proportionate deduction",
};

const pct = (x: number) => `${Math.round(x * 100)}%`;

export function TermsPanel({ docId }: { docId: string }) {
  const [terms, setTerms] = useState<Terms | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setTerms(null);
    getTerms(docId).then((t) => { setTerms(t); setError(null); })
      .catch((e) => setError(String((e as Error).message ?? e)));
  }, [docId]);

  if (error) return <div className="error">{error}</div>;
  if (!terms) return <p className="sub">Reading the terms…</p>;
  const w = terms.wording;
  const grounds = Object.entries(terms.evidence.grounds ?? {});

  return (
    <div className="terms">
      <div className="card">
        <h2>Terms to watch: {terms.policy.product_name}</h2>
        <p className="sub">{terms.policy.insurer.replace(/_/g, " ")}
          {terms.policy.uin ? ` · ${terms.policy.uin}` : ""}</p>

        <h3>1 · Worse than most of the market</h3>
        <p className="sub">{terms.market.rule} Compared against {terms.market.population} parsed
          policies.</p>
        {terms.market.flags.length === 0
          ? <p className="sub">No term here is in the worst quarter of the policies we have.</p>
          : <ul className="wf">{terms.market.flags.map((f) => (
              <li key={f.term}>
                <div className="wfhead"><b>{f.label}</b>
                  <span className="clause">worse than {Math.floor(f.worse_than_pct)}% of {f.n}</span></div>
                <p className="why">{f.reason}</p>
                {f.quote && <p className="why"><i>Page {f.page}: "{f.quote}"</i></p>}
              </li>))}</ul>}
        {terms.market.not_stated.length > 0 && (
          <p className="sub">Not stated in this wording, so not compared:{" "}
            {terms.market.not_stated.join(", ")}.</p>)}
      </div>

      <div className="card">
        <h3>2 · Wording that can be read against you</h3>
        {!w.available ? <p className="sub">{w.reason}</p> : (
          <>
            {Object.values(w.flags ?? {}).some((f) => f.provisional) && (
              <div className="banner warn">
                <b>Provisional.</b> These come from a trained model, checked against clauses
                labelled by two people. Where a kind of flag is marked provisional, the model
                could not be shown to be right {pct(w.precision_target ?? 0.8)} of the time,
                so its clauses are shown only as "possible".
              </div>)}
            {Object.entries(w.flags ?? {}).map(([name, f]) => (
              (f.flagged.length + f.possible.length) > 0 && (
                <div key={name} className="note">
                  <b>{FLAG_NAMES[name] ?? name}</b>
                  {f.provisional
                    ? <span className="clause"> · provisional</span>
                    : f.precision && <span className="clause"> · right about {pct(f.precision.out_of_fold)} of
                        the time on clauses people labelled ({pct(f.precision.ci95[0])}–{pct(f.precision.ci95[1])})</span>}
                  <p>{f.why}</p>
                  <ul className="wf">
                    {f.flagged.map((c) => (
                      <li key={c.clause_id}>
                        <div className="wfhead"><span>Page {c.page}{c.heading ? ` · ${c.heading}` : ""}</span>
                          <span className="clause">flag · {c.probability.toFixed(2)}</span></div>
                        <p className="why">"{c.text.slice(0, 420)}{c.text.length > 420 ? "…" : ""}"</p>
                      </li>))}
                    {f.possible.map((c) => (
                      <li key={c.clause_id}>
                        <div className="wfhead"><span>Page {c.page}{c.heading ? ` · ${c.heading}` : ""}</span>
                          <span className="clause">possible · {c.probability.toFixed(2)}</span></div>
                        <p className="why">"{c.text.slice(0, 300)}{c.text.length > 300 ? "…" : ""}"</p>
                      </li>))}
                  </ul>
                  {f.flagged_total > f.flagged.length &&
                    <p className="sub">Showing the {f.flagged.length} strongest of {f.flagged_total} flagged clauses.</p>}
                  {f.possible_not_listed > 0 &&
                    <p className="sub">{f.possible_not_listed} more possible clause(s) not listed.</p>}
                </div>)))}
          </>)}
      </div>

      <div className="card">
        <h3>3 · What happens in disputes</h3>
        {grounds.length === 0 ? <p className="sub">No dispute evidence attaches to these flags.</p> : (
          <>
            <p className="sub">Health complaints to the Insurance Ombudsman that mention each ground,
              and how often the policyholder won. Across all decided health complaints the
              policyholder won {pct(terms.evidence.baseline?.share_for_policyholder ?? 0)}.</p>
            <ul className="wf">{grounds.map(([g, v]) => (
              <li key={g}>
                <div className="wfhead"><b>Complaints mentioning {GROUND_NAMES[g] ?? g}</b>
                  <span className="clause">{v.decided} decided</span></div>
                <p className="why">Policyholder won {pct(v.share_for_policyholder)} (95% interval{" "}
                  {pct(v.ci95[0])} to {pct(v.ci95[1])}), of {v.complaints} complaints.</p>
                {v.examples.slice(0, 1).map((e) => (
                  <p key={e.award_id} className="why"><i>{e.case_no ?? e.award_id}: {e.excerpt}</i></p>))}
              </li>))}</ul>
            <p className="sub">{terms.evidence.award_text_note}{" "}
              {(terms.evidence.caveats ?? []).join("; ")}.</p>
          </>)}
      </div>
      <div className="note">{terms.disclaimer}</div>
    </div>
  );
}
