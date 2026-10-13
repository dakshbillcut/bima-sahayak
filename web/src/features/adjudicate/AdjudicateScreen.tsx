/**
 * The claim screen: policy dials, the bill, the deduction waterfall, the gate.
 *
 * Styling here is deliberately plain. The owner redesigns this with their own
 * coding agent; `web/UI_BRIEF.md` lists what may change and what must not.
 *
 * The rules this screen keeps, which a redesign must also keep:
 *  - no money, score or date is computed here; every figure is rendered from
 *    the API response exactly as returned
 *  - every deduction shows its clause id
 *  - the gate's interval and its width stay visible, including when wide
 *  - offline mode is visibly indicated
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  adjudicate,
  getScenarios,
  inr,
  type Adjudication,
  type Scenario,
} from "../../lib/api";

const HEADS = [
  "room", "doctor", "ot", "investigation", "nursing",
  "pharmacy", "implant", "consumables", "other",
];

type Line = { description: string; head: string; amount: number };

export function AdjudicateScreen({ offline }: { offline: boolean }) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [picked, setPicked] = useState(0);
  const [policy, setPolicy] = useState<Record<string, number | boolean>>({});
  const [claim, setClaim] = useState<Record<string, unknown>>({});
  const [lines, setLines] = useState<Line[]>([]);
  const [result, setResult] = useState<Adjudication | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tamper, setTamper] = useState(100);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getScenarios()
      .then((s) => { setScenarios(s); load(s[0]); })
      .catch((e) => setError(String(e)));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function load(s: Scenario) {
    setPolicy({ ...s.policy });
    const c = { ...(s.claim as Record<string, unknown>) };
    setLines(((c.lines as Line[]) ?? []).map((l) => ({ ...l })));
    delete c.lines;
    setClaim(c);
    setTamper(100);
  }

  const run = useCallback(
    async (candidate?: number) => {
      if (!Object.keys(policy).length) return;
      setBusy(true);
      try {
        const r = await adjudicate({
          policy,
          claim: { ...claim, lines },
          ...(candidate === undefined ? {} : { candidate }),
        });
        setResult(r);
        setError(null);
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setBusy(false);
      }
    },
    [policy, claim, lines],
  );

  useEffect(() => { void run(); }, [run]);

  const eligibleRoom = result?.eligible_room_per_day ?? 0;
  const biggest = useMemo(
    () => (result?.steps.length
      ? result.steps.reduce((a, b) => (a.amount > b.amount ? a : b))
      : null),
    [result],
  );

  return (
    <div className="screen">
      <nav className="scenarios">
        {scenarios.map((s, i) => (
          <button
            key={s.id}
            className={i === picked ? "scn on" : "scn"}
            aria-pressed={i === picked}
            onClick={() => { setPicked(i); load(s); }}
          >
            {s.name}
          </button>
        ))}
      </nav>
      {scenarios[picked] && <p className="blurb">{scenarios[picked].blurb}</p>}

      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <section className="card">
          <h2>Policy</h2>
          <p className="sub">
            Shaped like a Customer Information Sheet. A field a real CIS omits
            stays <em>unknown</em> rather than becoming zero.
          </p>
          <Num label="Sum insured" unit="₹" v={policy.sum_insured as number}
               step={50000} onChange={(v) => setPolicy({ ...policy, sum_insured: v })} />
          <Num label="Room cap" unit={`% of SI — ${inr(eligibleRoom)}/day eligible`}
               v={policy.room_cap_pct as number} step={0.25}
               onChange={(v) => setPolicy({ ...policy, room_cap_pct: v })} />
          <Num label="Co-pay" unit="% of the admissible amount"
               v={policy.copay_pct as number} step={5}
               onChange={(v) => setPolicy({ ...policy, copay_pct: v })} />
          <Num label="Deductible" unit="₹, 0 = none"
               v={policy.deductible as number} step={5000}
               onChange={(v) => setPolicy({ ...policy, deductible: v })} />

          <h3>Proportionate deduction</h3>
          <Check label="Clause applies" v={policy.proportionate as boolean}
                 onChange={(v) => setPolicy({ ...policy, proportionate: v })} />
          {(["pharmacy", "consumables", "implant"] as const).map((h) => (
            <Check key={h} label={`${h} exempt from it`}
                   v={policy[`exclude_${h}`] as boolean}
                   onChange={(v) => setPolicy({ ...policy, [`exclude_${h}`]: v })} />
          ))}

          <h3>Admission</h3>
          <Num label="Room charged" unit="₹ per day"
               v={claim.room_charged_per_day as number} step={500}
               onChange={(v) => setClaim({ ...claim, room_charged_per_day: v })} />
          <Check label="Declared pre-existing" v={claim.is_pre_existing as boolean}
                 onChange={(v) => setClaim({ ...claim, is_pre_existing: v })} />
          <Check label="ICU admission" v={claim.is_icu as boolean}
                 onChange={(v) => setClaim({ ...claim, is_icu: v })} />
        </section>

        <section>
          {result && (
            <>
              <div className="headline">
                <Fig b={inr(result.gross)} s="billed" />
                <Fig b={inr(result.total_deducted)} s="deducted" tone="cut" />
                <Fig b={inr(result.payable)} s="payable" tone="pay" />
                <Fig b={`${Math.round((result.payable / result.gross) * 100)}%`}
                     s="of the bill recovered" />
              </div>

              <div className="card">
                <h2>Where the money went</h2>
                {result.repudiation_grounds.length > 0 ? (
                  <div className="note stop">
                    <b>Repudiated — nothing payable</b>
                    {result.repudiation_grounds.map((g) => <p key={g}>{g}</p>)}
                  </div>
                ) : (
                  <>
                    {biggest && (
                      <p className="sub">
                        The largest single deduction is{" "}
                        <b>{biggest.label.toLowerCase()}</b> at{" "}
                        <b>{inr(biggest.amount)}</b>.
                      </p>
                    )}
                    <ul className="wf">
                      {result.steps.map((s) => (
                        <li key={s.rule + s.label}>
                          <div className="wfhead">
                            <span>
                              <b>{s.label}</b>
                              {s.clause_id && <code className="clause">{s.clause_id}</code>}
                            </span>
                            <span className="amt">−{inr(s.amount)}</span>
                            <span className="run">{inr(s.running_total)}</span>
                          </div>
                          <div className="bar">
                            <i style={{
                              width: `${biggest ? (s.amount / biggest.amount) * 100 : 0}%`,
                            }} />
                          </div>
                          <p className="why">{s.because}</p>
                        </li>
                      ))}
                    </ul>
                  </>
                )}
              </div>

              <GatePanel result={result} tamper={tamper} offline={offline}
                         onTamper={(t) => {
                           setTamper(t);
                           void run((t / 100) * result.payable);
                         }} />

              <div className="card">
                <h2>Audit trail</h2>
                <p className="sub">
                  Exactly what <code>adjudicate().explain()</code> returns — the
                  text a claimant or an ombudsman would be handed.
                </p>
                <pre>{result.explain}</pre>
              </div>
            </>
          )}
          {busy && !result && <p className="sub">computing…</p>}
        </section>
      </div>

      <section className="card">
        <h2>The bill</h2>
        <p className="sub">
          Non-payable status is resolved against the IRDAI Annexure I table from
          the description text, never taken from the request.
        </p>
        <div className="scroll">
          <table className="bill">
            <thead>
              <tr><th>Item</th><th>Head</th><th className="r">Amount ₹</th>
                  <th>IRDAI status</th><th /></tr>
            </thead>
            <tbody>
              {lines.map((l, i) => {
                const seen = result?.lines.find((x) => x.description === l.description);
                return (
                  <tr key={i}>
                    <td><input value={l.description} onChange={(e) => {
                      const n = [...lines]; n[i] = { ...l, description: e.target.value };
                      setLines(n);
                    }} /></td>
                    <td>
                      <select value={l.head} onChange={(e) => {
                        const n = [...lines]; n[i] = { ...l, head: e.target.value };
                        setLines(n);
                      }}>
                        {HEADS.map((h) => <option key={h} value={h}>{h}</option>)}
                      </select>
                    </td>
                    <td className="r"><input type="number" value={l.amount}
                      onChange={(e) => {
                        const n = [...lines];
                        n[i] = { ...l, amount: Number(e.target.value) };
                        setLines(n);
                      }} /></td>
                    <td>
                      {seen && (
                        <span className={seen.non_payable ? "chip stop" : "chip ok"}
                              title={seen.reason ?? ""}>
                          {seen.non_payable ? "not payable" : "payable"}
                        </span>
                      )}
                    </td>
                    <td><button className="del"
                      onClick={() => setLines(lines.filter((_, j) => j !== i))}>×</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <button className="add" onClick={() =>
          setLines([...lines, { description: "New item", head: "other", amount: 0 }])}>
          + Add a line
        </button>
      </section>
    </div>
  );
}

function GatePanel({ result, tamper, onTamper, offline }: {
  result: Adjudication; tamper: number; onTamper: (t: number) => void;
  offline: boolean;
}) {
  const g = result.gate;
  if (g.repudiated) {
    return (
      <div className="card">
        <h2>The verification gate</h2>
        <div className={Math.abs(g.checked) < 0.5 ? "note ok" : "note stop"}>
          <b>Repudiated — the gate requires exactly ₹0</b>
          <p>{g.grounds.join("; ")}</p>
          <p>
            The two-sided interval is not applied to an inadmissible claim, so
            it is not shown.
          </p>
        </div>
      </div>
    );
  }
  const span = result.gross || 1;
  const lo = Math.max(0, g.p_lo ?? 0) / span * 100;
  const hi = Math.min(span, g.p_hi ?? span) / span * 100;
  const at = Math.min(100, Math.max(0, (g.checked / span) * 100));
  return (
    <div className="card">
      <h2>The verification gate</h2>
      <p className="sub">
        Independently of the engine, the gate proves bounds on what the payable
        <em> must</em> be, from the policy and the bill alone — no model calls.
        {offline && " This works identically offline."}
      </p>
      <div className="tamper">
        <input type="range" min={0} max={200} value={tamper}
               onChange={(e) => onTamper(Number(e.target.value))} />
        <span>{tamper === 100 ? "engine's answer" : `${tamper > 100 ? "+" : ""}${tamper - 100}%`}</span>
      </div>
      <div className="interval">
        <div className="band" style={{ left: `${lo}%`, width: `${Math.max(hi - lo, 0.4)}%` }} />
        <div className={g.flagged ? "mark bad" : "mark"} style={{ left: `${at}%` }}>
          <b>{inr(g.checked)}</b>
        </div>
      </div>
      <div className="scale"><span>₹0</span><span>{inr(result.gross)} billed</span></div>
      <p className="sub">
        Proven interval <b>[{inr(g.p_lo ?? 0)}, {inr(g.p_hi ?? 0)}]</b>
        {g.relative_width !== null &&
          ` — a window ${(g.relative_width * 100).toFixed(1)}% of the bill wide`}.
      </p>
      {g.flagged ? (
        <div className="note stop">
          <b>Flagged — {g.violations.length} condition(s) violated</b>
          <ul>{g.violations.map((v) => <li key={v}>{v}</li>)}</ul>
        </div>
      ) : (
        <div className="note ok">
          <b>Passes every check</b>
          <p>
            {g.is_engine_answer
              ? "As it must: a gate that flagged the engine's own answer would be a false alarm."
              : "Inside the proven interval, so the gate cannot rule it out."}
          </p>
        </div>
      )}
    </div>
  );
}

function Fig({ b, s, tone }: { b: string; s: string; tone?: "pay" | "cut" }) {
  return <div className={`fig ${tone ?? ""}`}><b>{b}</b><span>{s}</span></div>;
}

function Num({ label, unit, v, step, onChange }: {
  label: string; unit: string; v: number; step: number;
  onChange: (v: number) => void;
}) {
  return (
    <label className="field">
      <span>{label}<i>{unit}</i></span>
      <input type="number" step={step} value={v ?? 0}
             onChange={(e) => onChange(Number(e.target.value))} />
    </label>
  );
}

function Check({ label, v, onChange }: {
  label: string; v: boolean; onChange: (v: boolean) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type="checkbox" checked={!!v} onChange={(e) => onChange(e.target.checked)} />
    </label>
  );
}
