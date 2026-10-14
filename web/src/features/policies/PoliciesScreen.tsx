/**
 * V1 — policy issues and scores.
 *
 * Two scores, side by side, never merged. A missing coverage score is shown as
 * "not available" with its reason, never as 0: a policy that does not state a
 * room-rent rule is unknown, not worst-in-market.
 */
import { useEffect, useState } from "react";
import {
  getPolicies,
  getPolicySummary,
  type PolicyRow,
  type PolicySummary,
} from "../../lib/api";

type Sort = "clarity" | "coverage" | "insurer";

export function PoliciesScreen() {
  const [rows, setRows] = useState<PolicyRow[]>([]);
  const [summary, setSummary] = useState<PolicySummary | null>(null);
  const [sort, setSort] = useState<Sort>("clarity");
  const [insurer, setInsurer] = useState<string>("");
  const [insurers, setInsurers] = useState<string[]>([]);
  const [onScreen, setOnScreen] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getPolicySummary().then(setSummary).catch(() => setSummary(null));
  }, []);

  useEffect(() => {
    let live = true;
    getPolicies(sort, insurer || undefined)
      .then((r) => {
        if (!live) return;
        setRows(r.policies);
        setInsurers(r.insurers ?? []);
        setOnScreen(r.on_screen ?? "");
        setError(null);
      })
      .catch((e) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [sort, insurer]);

  const s = summary?.summary;

  return (
    <div className="screen">
      <p className="blurb">
        Every health policy wording we could parse, scored two ways. The scores
        describe the <em>document</em> and the <em>money paid on a standard set
        of claims</em>. They are not a recommendation.
      </p>

      {error && <div className="error" role="alert">{error}</div>}

      {summary && !summary.available && (
        <div className="note warn">
          <b>Scores have not been computed on this machine.</b>
          <p>{summary.reason}</p>
        </div>
      )}

      {s && (
        <>
          <div className="headline">
            <div className="fig"><b>{s.n_specs}</b><span>policies parsed</span></div>
            <div className="fig"><b>{s.n_clarity_scored}</b><span>clarity scored</span></div>
            <div className="fig"><b>{s.n_coverage_scored}</b><span>coverage scored</span></div>
            <div className="fig cut"><b>{s.n_no_room_rule}</b>
              <span>state no room rule</span></div>
          </div>

          <div className="note stop">
            <b>{s.n_no_room_rule} of {s.n_specs} wordings never state the room-rent
            entitlement.</b>
            <p>
              That is the clause which most often decides what a claim pays, and
              in most products it lives on the policy schedule, which insurers do
              not publish. Those policies get no coverage score — not a zero.
              Scoring silence as zero would be as wrong as scoring it as perfect.
            </p>
          </div>

          <div className="note warn">
            <b>Read the coverage score cautiously.</b>
            <p>
              There are only {s.distinct_coverage_scores} distinct coverage
              scores across {s.n_coverage_scored} policies, because{" "}
              {s.mean_defaults_used} of roughly five engine-relevant fields are
              assumed on average. On this data the score mostly compares room
              caps. The per-claim rupee figures carry more information than the
              score does.
            </p>
          </div>
        </>
      )}

      <div className="scenarios">
        {(["clarity", "coverage", "insurer"] as Sort[]).map((k) => (
          <button key={k} className={sort === k ? "scn on" : "scn"}
                  aria-pressed={sort === k} onClick={() => setSort(k)}>
            sort by {k}
          </button>
        ))}
        <select value={insurer} onChange={(e) => setInsurer(e.target.value)}
                style={{ marginLeft: 8 }}>
          <option value="">all insurers</option>
          {insurers.map((i) => <option key={i} value={i}>{i}</option>)}
        </select>
      </div>

      <div className="card">
        <h2>{rows.length} policies</h2>
        <div className="scroll">
          <table className="bill">
            <thead>
              <tr>
                <th>Insurer</th><th>Product</th>
                <th className="r">Clarity</th><th className="r">Coverage</th>
                <th>Main findings</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.doc_id}>
                  <td>{r.insurer}</td>
                  <td title={r.uin ?? ""}>{(r.product ?? "").slice(0, 46)}</td>
                  <td className="r mono">
                    {r.clarity === null ? "—" : <Bar v={r.clarity} />}
                  </td>
                  <td className="r mono">
                    {r.coverage === null
                      ? <span className="chip" title={r.coverage_reason}
                              style={{ background: "var(--sunk)",
                                       color: "var(--ink-3)" }}>
                          not available
                        </span>
                      : <>
                          <Bar v={r.coverage} />
                          {r.n_defaults > 0 && (
                            <i className="defaults" title={`${r.n_defaults} field(s) assumed`}>
                              {" "}·{r.n_defaults} assumed
                            </i>
                          )}
                        </>}
                  </td>
                  <td className="findings">
                    {!r.findings.has_definitions_section &&
                      <span className="chip stop">no definitions</span>}
                    {(r.findings.dangling_references ?? 0) > 0 &&
                      <span className="chip stop">{r.findings.dangling_references} dangling</span>}
                    {Object.keys(r.findings.discretion_by_kind ?? {}).length > 0 &&
                      <span className="chip stop">discretionary</span>}
                    {(r.findings.duplicated_standard ?? []).length > 0 &&
                      <span className="chip stop">exclusion uncoded</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {onScreen && <div className="note">{onScreen}</div>}
    </div>
  );
}

function Bar({ v }: { v: number }) {
  const tone = v >= 75 ? "var(--ok)" : v >= 50 ? "var(--warn)" : "var(--stop)";
  return (
    <span className="scorebar">
      <i style={{ width: `${v}%`, background: tone }} />
      <b>{v.toFixed(0)}</b>
    </span>
  );
}
