/**
 * W1 — insurer scorecard (Track B).
 *
 * One card per insurer, in alphabetical order: the backend refuses to rank,
 * and this screen does not sort by any rate either. Every figure shows its
 * volume, its interval and its source; what nobody publishes is shown as
 * "not published", with the source that says so.
 *
 * Rules the redesign must keep (web/UI_BRIEF.md):
 * - the Ombudsman warning stays beside the award figures;
 * - a rate is never shown without its volume and interval;
 * - no ordering, colouring or badge that turns the cards into a ranking.
 */
import { useEffect, useState } from "react";
import { getScorecard, type AwardLine, type Scorecard } from "./api";

const SECTORS = [
  ["", "All insurers"],
  ["health", "Standalone health insurers"],
  ["general", "General insurers"],
  ["life", "Life insurers"],
] as const;

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

function AwardsRow({ line, a }: { line: string; a: AwardLine }) {
  return (
    <div className="field">
      <div className="sub">
        {line === "health" ? "Health" : "Life"} awards: {a.awards.toLocaleString("en-IN")}
        {a.years && ` (${a.years[0]}–${a.years[1]})`}
      </div>
      {a.share_for_policyholder === null || !a.wilson_95 ? (
        <div className="note">No award with a determined outcome.</div>
      ) : (
        <div>
          Decided for the policyholder in <b>{pct(a.share_for_policyholder)}</b> of{" "}
          {a.determined.toLocaleString("en-IN")} decided awards
          <span className="mono"> (95% interval {pct(a.wilson_95[0])}–{pct(a.wilson_95[1])})</span>
          <div className="interval" aria-hidden="true">
            <div
              className="band"
              style={{ marginLeft: `${a.wilson_95[0] * 100}%`,
                       width: `${(a.wilson_95[1] - a.wilson_95[0]) * 100}%` }}
            />
          </div>
        </div>
      )}
      <div className="note">
        Outcomes: {Object.entries(a.outcomes).map(([k, v]) => `${k.replace("_", " ")} ${v}`).join(" · ")}
      </div>
      {a.top_grounds.length > 0 && (
        <div className="note">
          Most-cited grounds: {a.top_grounds.map(([g, n]) => `${g.replaceAll("_", " ")} (${n})`).join(", ")}
        </div>
      )}
    </div>
  );
}

export function ScorecardScreen() {
  const [sector, setSector] = useState<string>("health");
  const [data, setData] = useState<Scorecard | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    getScorecard(sector || undefined)
      .then((d) => { if (live) { setData(d); setError(null); } })
      .catch((e) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [sector]);

  return (
    <div className="screen">
      <p className="blurb">
        What can be known about an insurer from what is published, and from the
        Ombudsman decisions in our corpus. Each figure shows where it came from.
        Insurers are listed alphabetically; this is not a ranking.
      </p>
      <label className="field">
        Show{" "}
        <select id="scorecard-sector" value={sector} onChange={(e) => setSector(e.target.value)}>
          {SECTORS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </label>

      {error && <div className="error" role="alert">{error}</div>}
      {data && (
        <>
          <div className="banner warn"><b>Read this first:</b> {data.warning}</div>
          {data.insurers.map((c) => (
            <section className="card" key={c.entity}>
              <h3>{c.entity}</h3>
              {c.successor_note && (
                <div className="note">
                  {c.successor_note}
                  {c.successor_verified === "no" && " (not yet verified against the IRDAI register)"}
                </div>
              )}
              {Object.entries(c.ombudsman_awards).map(([line, a]) => (
                <AwardsRow key={line} line={line} a={a} />
              ))}
              <div className="field">
                <div className="sub">Published by the insurer</div>
                {c.published.length === 0 ? (
                  <div className="note">No disclosure figures extracted yet.</div>
                ) : (
                  c.published.map((p, i) => (
                    <div key={i} className="note">
                      {String(p.metric ?? "")}: <b>{String(p.value ?? "")}</b>{" "}
                      ({String(p.form ?? "")}, {String(p.period ?? "")})
                    </div>
                  ))
                )}
              </div>
              <div className="field">
                <div className="sub">Not published by anyone</div>
                {Object.keys(c.not_published).map((k) => (
                  <div key={k} className="note">{k.replaceAll("_", " ")}: not published by IRDAI or insurers</div>
                ))}
              </div>
            </section>
          ))}
          <p className="note">
            {data.corpus.awards_after_text_dedup.toLocaleString("en-IN")} distinct awards
            ({data.corpus.duplicates_dropped.toLocaleString("en-IN")} duplicate copies removed). {data.order}.
          </p>
        </>
      )}
    </div>
  );
}
