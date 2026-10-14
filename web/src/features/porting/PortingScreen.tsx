/**
 * W4 — switching and porting advisor, no sale (Track B).
 *
 * The person picks the policy they hold and one they are considering, and
 * sees what they keep, what restarts, and the dates between which they must
 * apply. Every date and month count comes from the backend; this screen does
 * no arithmetic.
 *
 * Rules the redesign must keep (web/UI_BRIEF.md): the disclaimer stays; no
 * "best", "recommended" or ranking anywhere; every rule shows the clause it
 * came from; links go only to insurers' own sites.
 */
import { useEffect, useState } from "react";
import { compare, listPolicies, type PolicyRow, type PortingResult, type ScoreRow } from "./api";

const inr = (n: number) => `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;

function ScoreCell({ s }: { s: ScoreRow | null }) {
  if (!s) return <td>not scored</td>;
  return (
    <td>
      clarity <b>{s.clarity ?? "—"}</b>; coverage{" "}
      {s.coverage === null ? <i>{s.coverage_reason ?? "not available"}</i> : <b>{s.coverage}</b>}
      {s.defaults_note && <div className="note">{s.defaults_note}</div>}
    </td>
  );
}

const label = (p: PolicyRow) =>
  `${p.insurer.replaceAll("_", " ")} — ${p.document.replace(/\.pdf$/i, "").slice(0, 60)}`;

export function PortingScreen() {
  const [policies, setPolicies] = useState<PolicyRow[]>([]);
  const [current, setCurrent] = useState("");
  const [target, setTarget] = useState("");
  const [months, setMonths] = useState(30);
  const [oldSi, setOldSi] = useState(500000);
  const [newSi, setNewSi] = useState(500000);
  const [renewal, setRenewal] = useState("2026-12-31");
  const [result, setResult] = useState<PortingResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listPolicies()
      .then((r) => {
        setPolicies(r.policies);
        // Default to two policies that state a portability window and have a
        // coverage score, so the first view shows every section filled.
        const full = r.policies.filter((p) => p.portability_clause_found && p.scores?.coverage != null);
        const withClause = full.length >= 2 ? full : r.policies.filter((p) => p.portability_clause_found);
        setCurrent(withClause[0]?.spec ?? "");
        setTarget(withClause[1]?.spec ?? "");
      })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!current || !target) return;
    let live = true;
    compare({ current_spec: current, target_spec: target, continuous_months: months,
              old_sum_insured: oldSi, new_sum_insured: newSi, renewal_date: renewal })
      .then((r) => { if (live) { setResult(r); setError(null); } })
      .catch((e) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [current, target, months, oldSi, newSi, renewal]);

  const w = result?.window;

  return (
    <div className="screen">
      <p className="blurb">
        Thinking of moving your health policy to another insurer? See what you
        keep, what starts again, and by when you must apply.
      </p>
      {result && <div className="banner warn">{result.disclaimer}</div>}
      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <label className="field">Policy you hold
          <select id="porting-current" value={current} onChange={(e) => setCurrent(e.target.value)}>
            {policies.map((p) => <option key={p.spec} value={p.spec}>{label(p)}</option>)}
          </select>
        </label>
        <label className="field">Policy you are considering
          <select id="porting-target" value={target} onChange={(e) => setTarget(e.target.value)}>
            {policies.map((p) => <option key={p.spec} value={p.spec}>{label(p)}</option>)}
          </select>
        </label>
        <label className="field">Months of continuous cover so far
          <input id="porting-months" type="number" min={0} value={months}
                 onChange={(e) => setMonths(Number(e.target.value))} />
        </label>
        <label className="field">Sum insured now (₹)
          <input id="porting-old-si" type="number" min={0} step={50000} value={oldSi}
                 onChange={(e) => setOldSi(Number(e.target.value))} />
        </label>
        <label className="field">Sum insured on the new policy (₹)
          <input id="porting-new-si" type="number" min={0} step={50000} value={newSi}
                 onChange={(e) => setNewSi(Number(e.target.value))} />
        </label>
        <label className="field">Renewal date of your policy
          <input id="porting-renewal" type="date" value={renewal}
                 onChange={(e) => setRenewal(e.target.value)} />
        </label>
      </div>

      {result && w && (
        <>
          <section className="card">
            <h3>When to apply</h3>
            {"opens" in w ? (
              <>
                <p>
                  Apply to the new insurer between <b>{w.opens}</b> and <b>{w.closes}</b>
                  {" "}(renewal {w.renewal}).{" "}
                  {w.open_today ? "The window is open now." : `${w.days_until_close} days until it closes.`}
                </p>
                <div className="clause">p. {w.page}: “{w.quote}”</div>
              </>
            ) : (
              <p>{w.status}. {w.advice}.</p>
            )}
          </section>

          <section className="card">
            <h3>Checklist</h3>
            <ol>
              {result.checklist.map((s, i) => (
                <li key={i} className={s.status === "past" ? "note" : undefined}>
                  <b>{s.when === "now" ? "Now" : s.when}</b> — {s.what}{" "}
                  <span className="note">({s.basis}{s.page ? `, p. ${s.page}` : ""})</span>
                </li>
              ))}
            </ol>
          </section>

          <section className="card">
            <h3>The two policies on the standard claims</h3>
            {result.scores.note && <p className="note">{result.scores.note}</p>}
            <div className="scroll">
              <table>
                <thead><tr><th></th><th>Policy you hold</th><th>Policy you are considering</th></tr></thead>
                <tbody>
                  <tr><td>Scores</td><ScoreCell s={result.scores.current} /><ScoreCell s={result.scores.considered} /></tr>
                  {result.basket.map((c) => (
                    <tr key={c.key}>
                      <td>{c.claim} <span className="note">(bill {inr(c.bill)})</span></td>
                      <td className="r">you pay {inr(c.you_pay_current)}</td>
                      <td className="r">you pay {inr(c.you_pay_considered)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {result.basket.length === 0 && (
              <p className="note">Out-of-pocket amounts need a coverage score for both policies.</p>
            )}
          </section>

          <section className="card">
            <h3>Waiting periods on the new policy</h3>
            <div className="scroll">
              <table>
                <thead><tr><th>Waiting period</th><th>Length</th><th>Already served</th>
                  <th>Left on your current cover</th><th>Left on the increase</th></tr></thead>
                <tbody>
                  {result.waiting_periods_on_new_policy.map((r) => (
                    <tr key={r.kind}>
                      <td>{r.kind.replaceAll("_", " ")} {r.exclusion_code && <span className="mono">({r.exclusion_code})</span>}</td>
                      <td className="r">{r.new_policy_months} months</td>
                      <td className="r">{r.served_months}</td>
                      <td className="r">{r.remaining_on_ported_sum_insured}</td>
                      <td className="r">{r.remaining_on_increase ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {"quote" in result.increase_restarts_waits && result.increase_restarts_waits.quote && (
              <div className="clause">p. {result.increase_restarts_waits.page}: “{result.increase_restarts_waits.quote}”</div>
            )}
          </section>

          <section className="card">
            <h3>What carries over</h3>
            {result.credits_transferable.value ? (
              <>
                <p>{result.credits_transferable.value.map((c) => c.replaceAll("_", " ")).join(", ")}</p>
                <div className="clause">p. {result.credits_transferable.page}: “{result.credits_transferable.quote}”</div>
              </>
            ) : (
              <p className="note">{result.credits_transferable.status}</p>
            )}
          </section>

          <p className="note">
            Not shown, by design: {result.not_shown.join(", ")}. Insurer documents:{" "}
            {result.insurer_links.map((u) => <a key={u} href={u} target="_blank" rel="noreferrer">{new URL(u).hostname}</a>)}
          </p>
        </>
      )}
    </div>
  );
}
