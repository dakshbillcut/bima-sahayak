/**
 * A2 — "My policy" and the personalised pre-hospitalisation estimate.
 *
 * Four steps down the left: find the policy, add the schedule, describe the
 * admission, answer what is still open. The result on the right.
 *
 * Three things a redesign must keep:
 *
 * 1. Every personal value is shown with where it came from ("from your
 *    schedule, page 1", "you told us", "not provided").
 * 2. The assumptions table is never hidden or collapsed by default. A
 *    personal estimate with a silent assumption is what this screen exists to
 *    prevent.
 * 3. The hospital estimate's lines are confirmed by the user before they are
 *    used, and a reconciliation mismatch is shown, not smoothed over.
 *
 * No money is computed here.
 */
import { useState } from "react";
import { TermsPanel } from "../terms/TermsPanel";
import { inr, searchProcedures, type ProcedureHit } from "../../lib/api";
import { setMyPolicy } from "../../lib/handoff";
import {
  EXAMPLE,
  personalEstimate,
  readHospitalEstimate,
  readSchedule,
  searchLibrary,
  type EstimateLine,
  type HospitalEstimate,
  type LibraryHit,
  type PersonalEstimate,
  type RoomOption,
  type ScheduleReading,
} from "./api";

const TIERS = [
  ["metro", "Metro (Delhi, Mumbai, Bengaluru…)"],
  ["tier1", "Tier 1 city"],
  ["tier2", "Tier 2 city"],
  ["tier3", "Tier 3 / town"],
] as const;

const HEADS = ["room", "icu", "doctor", "ot", "investigation", "nursing",
  "pharmacy", "consumables", "implant", "procedure", "ambulance", "other"];

/** Questions the screen can put, keyed by the field the API says is open. */
const ASKABLE: Record<string, { label: string; hint: string; type: "number" | "date" }> = {
  sum_insured: { label: "Sum insured", hint: "₹, from your schedule", type: "number" },
  cumulative_bonus: { label: "Cumulative bonus", hint: "₹ accrued; 0 if none", type: "number" },
  deductible: { label: "Deductible", hint: "₹; 0 if none", type: "number" },
  co_pay_pct: { label: "Co-pay", hint: "%; 0 if none", type: "number" },
  room_limit_per_day: { label: "Room limit per day", hint: "₹, or the hospital's tariff for your category", type: "number" },
  claims_paid_this_year: { label: "Claims already paid this policy year", hint: "₹; 0 if none", type: "number" },
  continuous_since: { label: "Continuous cover since", hint: "your first policy without a break", type: "date" },
};

function show(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (Array.isArray(value)) {
    if (value.length === 0) return "none";
    return value.map((v) =>
      typeof v === "object" && v !== null
        ? Object.values(v as Record<string, unknown>).filter((x) => x !== null).join(", ")
        : String(v)).join("; ");
  }
  return String(value);
}

export function MyPolicyScreen() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<LibraryHit[]>([]);
  const [policy, setPolicy] = useState<LibraryHit | null>(null);

  const [scheduleText, setScheduleText] = useState("");
  const [reading, setReading] = useState<ScheduleReading | null>(null);

  const [procedure, setProcedure] = useState("");
  const [admission, setAdmission] = useState("");
  const [days, setDays] = useState(3);
  const [age, setAge] = useState<number | "">("");
  const [declared, setDeclared] = useState<"" | "yes" | "no">("");
  const [network, setNetwork] = useState<"" | "yes" | "no">("");
  const [cost, setCost] = useState<number | "">("");
  const [tier, setTier] = useState<string>("tier1");
  const [procQuery, setProcQuery] = useState("");
  const [procHits, setProcHits] = useState<ProcedureHit[]>([]);
  const [picked, setPicked] = useState<ProcedureHit | null>(null);
  const [estimateText, setEstimateText] = useState("");
  const [parsed, setParsed] = useState<HospitalEstimate | null>(null);
  const [lines, setLines] = useState<EstimateLine[]>([]);
  const [confirmed, setConfirmed] = useState(false);

  const [told, setTold] = useState<Record<string, string>>({});
  const [result, setResult] = useState<PersonalEstimate | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));

  async function find() {
    try { setHits(await searchLibrary(query)); setError(null); } catch (e) { fail(e); }
  }

  async function findProcedure() {
    try { setProcHits(await searchProcedures(procQuery, 8)); setError(null); } catch (e) { fail(e); }
  }

  function pickProcedure(h: ProcedureHit) {
    setPicked(h); setCost(h.cost); setProcHits([]);
    if (!procedure) setProcedure(h.name);
  }

  async function doReadSchedule() {
    try { setReading(await readSchedule(scheduleText)); setError(null); } catch (e) { fail(e); }
  }

  async function doReadEstimate() {
    try {
      const r = await readHospitalEstimate(estimateText);
      setParsed(r); setLines(r.lines); setConfirmed(false); setError(null);
      if (r.room) setDays(r.room.days);
    } catch (e) { fail(e); }
  }

  function loadExample() {
    setQuery(EXAMPLE.query);
    setPolicy({ doc_id: EXAMPLE.doc_id, uin: "SHAHLIP26048V032526",
                insurer: "star_health", product_name: "Star Health Assure (parsed wording)" });
    setScheduleText(EXAMPLE.schedule);
    setEstimateText(EXAMPLE.estimate);
    setProcedure(EXAMPLE.procedure);
    setAdmission(EXAMPLE.admission);
    setDays(EXAMPLE.days);
    setAge(EXAMPLE.age);
    setDeclared("no");
    setNetwork("yes");
    setTold({ claims_paid_this_year: "0" });
    setReading(null); setParsed(null); setLines([]); setConfirmed(false); setResult(null);
    setPicked(null); setProcHits([]); setTier("tier1");
  }

  async function run() {
    if (!policy) { setError("Choose your policy first."); return; }
    if (!admission) { setError("Enter the planned admission date."); return; }
    const personal: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(told)) if (v !== "") personal[k] = ASKABLE[k]?.type === "date" ? v : Number(v);
    setBusy(true);
    try {
      const usePick = !confirmed && picked !== null;
      const req = {
        policy: { doc_id: policy.doc_id },
        schedule_text: scheduleText.trim() ? scheduleText : undefined,
        personal,
        admission: {
          date: admission,
          procedure_name: usePick ? picked.name : (procedure || "Planned procedure"),
          days, member_age: age === "" ? null : age,
          for_declared_condition: declared === "" ? null : declared === "yes",
          network: network === "" ? null : network === "yes",
          procedure_cost: confirmed ? null : (cost === "" ? null : cost),
          // the server looks the rate up from these; it never trusts a rate sent
          procedure_source: usePick ? picked.source : null,
          procedure_code: usePick ? picked.code : null,
          city_tier: tier,
          lines: confirmed ? lines : null,
        },
      };
      const r = await personalEstimate(req);
      setResult(r); setError(null); setOpen(null);
      // In memory only, for the pre-authorisation pack (no retyping).
      setMyPolicy({ request: req, label: `${policy.product_name ?? policy.doc_id} (${policy.uin ?? "no UIN"})` });
    } catch (e) { fail(e); } finally { setBusy(false); }
  }

  const editLine = (i: number, patch: Partial<EstimateLine>) => {
    setLines(lines.map((ln, j) => (j === i ? { ...ln, ...patch } : ln)));
    setConfirmed(false);
  };

  const opened: RoomOption | undefined = result?.options.find((o) => o.room === open);

  return (
    <div className="screen">
      <p className="blurb">
        An estimate for a planned admission that uses <b>your</b> policy: your
        sum insured, bonus, deductible, co-pay, room limit, dates and claims
        already made. Anything you have not told us is asked for, and where
        you skip it, you see what was assumed and what it changes.
        {" "}<button className="add" onClick={loadExample}>Load the worked example</button>
      </p>

      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <section>
          <div className="card">
            <h2>1 · Your policy</h2>
            <div className="tamper" style={{ gridTemplateColumns: "1fr auto" }}>
              <input type="text" value={query} placeholder="UIN, insurer or product name"
                     onChange={(e) => setQuery(e.target.value)}
                     onKeyDown={(e) => e.key === "Enter" && find()} />
              <button className="add" onClick={find}>Search</button>
            </div>
            {hits.length > 0 && (
              <ul className="hits">
                {hits.map((h) => (
                  <li key={h.doc_id}>
                    <button onClick={() => { setPolicy(h); setHits([]); }}>
                      <span>{h.product_name}</span>
                      <b>{h.uin ?? "no UIN read"}</b>
                      <i>{h.insurer}</i>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {policy
              ? <p className="sub">Using <b>{policy.product_name}</b> ({policy.uin ?? "no UIN"}),
                  {" "}{policy.insurer}. The rules come from this parsed wording.</p>
              : <p className="sub">The library holds the wordings parsed so far, not every product.</p>}
          </div>

          <div className="card">
            <h2>2 · Your schedule, renewal notice or e-card</h2>
            <p className="sub">Paste its text. It is read for this request only and not saved.</p>
            <textarea rows={7} value={scheduleText} style={{ width: "100%" }}
                      onChange={(e) => { setScheduleText(e.target.value); setReading(null); }} />
            <button className="add" onClick={doReadSchedule} disabled={!scheduleText.trim()}>
              Show what was read
            </button>
            {reading && (
              <>
                <p className="sub">{reading.check}</p>
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Field</th><th>Value</th><th>Page</th><th>Read from</th></tr></thead>
                    <tbody>
                      {reading.fields.map((f, i) => (
                        <tr key={i} className={f.conflict ? "bad" : ""}>
                          <td>{f.field}{f.conflict && <span className="chip stop">conflict</span>}</td>
                          <td className="mono">{show(f.value)}</td>
                          <td className="mono">{f.page}</td>
                          <td>{f.quote}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {reading.notes.map((n, i) => <div key={i} className="note stop">{n}</div>)}
              </>
            )}
          </div>

          <div className="card">
            <h2>3 · The planned admission</h2>
            <label className="field">
              <span>Procedure or diagnosis</span>
              <input type="text" value={procedure} onChange={(e) => setProcedure(e.target.value)} />
            </label>
            <label className="field">
              <span>Admission date</span>
              <input type="date" value={admission} onChange={(e) => setAdmission(e.target.value)} />
            </label>
            <label className="field">
              <span>Expected stay<i>nights</i></span>
              <input type="number" min={1} max={60} value={days}
                     onChange={(e) => setDays(Number(e.target.value))} />
            </label>
            <label className="field">
              <span>Age of the person admitted</span>
              <input type="number" min={0} max={120} value={age}
                     onChange={(e) => setAge(e.target.value === "" ? "" : Number(e.target.value))} />
            </label>
            <label className="field">
              <span>Is it for a condition you declared as pre-existing?</span>
              <select value={declared} onChange={(e) => setDeclared(e.target.value as "" | "yes" | "no")}>
                <option value="">not answered</option><option value="no">No</option>
                <option value="yes">Yes</option>
              </select>
            </label>
            <label className="field">
              <span>Network hospital?</span>
              <select value={network} onChange={(e) => setNetwork(e.target.value as "" | "yes" | "no")}>
                <option value="">not answered</option><option value="yes">Yes</option>
                <option value="no">No</option>
              </select>
            </label>

            <h3>The hospital's written estimate</h3>
            <p className="sub">Paste it, check the lines, confirm. Or enter one cost below instead.</p>
            <textarea rows={6} value={estimateText} style={{ width: "100%" }}
                      onChange={(e) => { setEstimateText(e.target.value); setParsed(null); setConfirmed(false); }} />
            <button className="add" onClick={doReadEstimate} disabled={!estimateText.trim()}>
              Read the lines
            </button>
            {parsed && (
              <>
                <div className={`note ${parsed.reconciliation.status === "ok" ? "ok" : "stop"}`}>
                  {parsed.reconciliation.message}
                </div>
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Line</th><th>Head</th><th className="r">Amount ₹</th></tr></thead>
                    <tbody>
                      {lines.map((ln, i) => (
                        <tr key={i}>
                          <td><input type="text" value={ln.description}
                                     onChange={(e) => editLine(i, { description: e.target.value })} /></td>
                          <td>
                            <select value={ln.head} onChange={(e) => editLine(i, { head: e.target.value })}>
                              {HEADS.map((h) => <option key={h} value={h}>{h}</option>)}
                            </select>
                          </td>
                          <td className="r"><input type="number" value={ln.amount}
                                     onChange={(e) => editLine(i, { amount: Number(e.target.value) })} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="sub">The room line is not used: each room choice is priced separately.</p>
                <button className="add" onClick={() => setConfirmed(true)} disabled={confirmed}>
                  {confirmed ? "Lines confirmed" : "These lines are right — use them"}
                </button>
              </>
            )}
            {!confirmed && (
              <>
                <h3>Or a procedure from the published schedules</h3>
                <div className="tamper" style={{ gridTemplateColumns: "1fr auto" }}>
                  <input type="text" value={procQuery}
                         placeholder="e.g. cataract, hernia, angioplasty"
                         onChange={(e) => setProcQuery(e.target.value)}
                         onKeyDown={(e) => e.key === "Enter" && findProcedure()} />
                  <button className="add" onClick={findProcedure}
                          disabled={procQuery.trim().length < 2}>Search</button>
                </div>
                {procHits.length > 0 && (
                  <ul className="hits">
                    {procHits.map((h, i) => (
                      <li key={i}>
                        <button onClick={() => pickProcedure(h)}>
                          <span>{h.name}</span>
                          <b>{inr(h.cost)}</b>
                          <i>{h.source} {h.year}</i>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {picked && (
                  <p className="sub">
                    Using <b>{picked.name}</b> at {inr(picked.cost)} from {picked.source}{" "}
                    ({picked.year}). Hospitals are not bound by these rates; change the
                    cost below if yours quoted more.{" "}
                    <button className="add" onClick={() => setPicked(null)}>Clear</button>
                  </p>
                )}
                <label className="field">
                  <span>{picked ? "Procedure cost" : "Or one procedure cost"}<i>₹, without the room</i></span>
                  <input type="number" step={5000} value={cost}
                         onChange={(e) => setCost(e.target.value === "" ? "" : Number(e.target.value))} />
                </label>
                <label className="field">
                  <span>City<i>scales the cost; an assumption</i></span>
                  <select value={tier} onChange={(e) => setTier(e.target.value)}>
                    {TIERS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
                  </select>
                </label>
              </>
            )}
          </div>

          <div className="card">
            <h2>4 · Anything the schedule did not say</h2>
            <p className="sub">Leave one blank to skip it: the estimate will show what it assumed.</p>
            {Object.entries(ASKABLE).map(([k, q]) => (
              <label className="field" key={k}>
                <span>{q.label}<i>{q.hint}</i></span>
                <input type={q.type} value={told[k] ?? ""}
                       onChange={(e) => setTold({ ...told, [k]: e.target.value })} />
              </label>
            ))}
            <button className="add" onClick={run} disabled={busy}>
              {busy ? "Working…" : "Estimate on my policy"}
            </button>
          </div>
        </section>

        <section>
          {result && (
            <>
              {result.flags.map((f, i) => (
                <div key={i} className={`note ${f.severity === "stop" ? "stop" : f.severity === "warn" ? "warn" : ""}`}>
                  <b>{f.title}</b>{f.clause_id && <span className="clause">{f.clause_id}</span>}
                  <p>{f.detail}</p>
                </div>
              ))}

              <div className="headline">
                <div className="fig">
                  <b>{result.eligible_room_per_day !== null ? inr(result.eligible_room_per_day) : "no cap read"}</b>
                  <span>room you are entitled to, per day</span>
                </div>
                <div className="fig">
                  <b>{inr(result.sum_insured.available_before)}</b>
                  <span>cover left this year, before this admission</span>
                </div>
                <div className="fig">
                  <b>{inr(result.sum_insured.available_after)}</b>
                  <span>left after it ({result.sum_insured.at_room.toLowerCase()})</span>
                </div>
              </div>

              <div className="card">
                <h2>Every room choice, on your policy</h2>
                <p className="sub">{result.admission.bill_source}. Click a row for the deductions.</p>
                <div className="scroll">
                  <table className="bill">
                    <thead>
                      <tr><th>Room</th><th className="r">Rate / day</th><th className="r">Bill</th>
                        <th className="r">Policy pays</th><th className="r">You pay</th>
                        <th className="r">Checked range</th></tr>
                    </thead>
                    <tbody>
                      {result.options.map((o) => (
                        <tr key={o.room} onClick={() => setOpen(open === o.room ? null : o.room)}
                            className={o.room === result.best_for_you ? "best" : ""}
                            style={{ cursor: "pointer" }}>
                          <td>{o.room}
                            {o.within_entitlement && <span className="chip ok">within</span>}
                            {o.repudiated && <span className="chip stop">not covered</span>}</td>
                          <td className="r mono">{inr(o.room_rate_per_day)}</td>
                          <td className="r mono">{inr(o.bill)}</td>
                          <td className="r mono">{inr(o.policy_pays)}</td>
                          <td className="r mono"><b>{inr(o.you_pay)}</b></td>
                          <td className="r mono">
                            {o.gate.p_lo === null || o.gate.p_hi === null ? "—"
                              : (o.gate.relative_width ?? 1) < 0.0001 ? "exact"
                              : `${inr(o.gate.p_lo)} – ${inr(o.gate.p_hi)}`}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {opened && (
                  <div className="note">
                    <b>{opened.room}: how the {inr(opened.bill)} bill becomes {inr(opened.policy_pays)}</b>
                    {opened.grounds.map((g, i) => <p key={i} className="bad">{g}</p>)}
                    {opened.steps.length === 0 && opened.grounds.length === 0 && <p>Nothing is deducted.</p>}
                    {opened.steps.map((s, i) => (
                      <p key={i}>
                        <b>{s.label}</b> <span className="mono bad">−{inr(s.amount)}</span>
                        {s.clause_id && <span className="clause">{s.clause_id}{s.page ? `, p. ${s.page}` : ""}</span>}
                        <br />{s.because}
                      </p>
                    ))}
                    {opened.warnings.map((w, i) => <p key={i}><i>{w}</i></p>)}
                  </div>
                )}
              </div>

              <div className="card">
                <h2>What we assumed, and what it changes</h2>
                {result.assumptions.length === 0
                  ? <p className="sub">Nothing. Every value that affects this estimate came from your schedule or from you.</p>
                  : (
                    <>
                      <p className="sub">
                        You did not give these. Each row shows what was used and,
                        as an illustration only, what you would pay if it were
                        otherwise. Answer them in step 4 to remove the row.
                      </p>
                      <div className="scroll">
                        <table className="bill">
                          <thead><tr><th>Not given</th><th>We assumed</th><th>If instead…</th>
                            <th className="r">You pay (assumed)</th><th className="r">You pay (if instead)</th>
                            <th className="r">Moves by</th></tr></thead>
                          <tbody>
                            {result.assumptions.map((a) => (
                              <tr key={a.field}>
                                <td>{a.question}</td><td>{a.assumed}</td><td>{a.alternative}</td>
                                <td className="r mono">{inr(a.you_pay_assumed)}</td>
                                <td className="r mono">{inr(a.you_pay_alternative)}</td>
                                <td className="r mono">{a.moves_by === 0 ? "no change"
                                  : <b className="bad">{inr(a.moves_by)}</b>}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </>
                  )}
              </div>

              <div className="card">
                <h2>Your details, and where each came from</h2>
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Field</th><th>Value</th><th>Source</th></tr></thead>
                    <tbody>
                      {result.fields.map((f) => (
                        <tr key={f.field}>
                          <td>{f.field}</td>
                          <td className="mono">{show(f.value)}</td>
                          <td>{f.source_label}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="note">{result.disclaimer} {result.privacy}</div>
              </div>

              {policy && <TermsPanel docId={policy.doc_id} />}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
