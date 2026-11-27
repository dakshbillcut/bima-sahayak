/**
 * W2 — the pre-authorisation pack.
 *
 * What the user prints and hands the hospital's insurance desk. The browser's
 * own print dialog produces the PDF: adding a PDF library to a demo whose
 * whole selling point is "one dependency, runs offline" would not earn its
 * place, and every machine already has a print-to-PDF.
 *
 * `@media print` in styles.css hides the controls and prints the pack alone.
 *
 * Two ways in. **My policy** (the default when "My policy" has been used in
 * this session) builds the pack on the user's own parsed policy and schedule
 * through `/api/mypolicy/preauth`, so the expected amount and the flags are
 * the personalised estimate's at the room the user intends to take. **Typed
 * in** is the original W2 path: the user types the policy's terms and the
 * pack comes from `/api/preauth`.
 */
import { useEffect, useState } from "react";
import { buildPreauth, inr, type Preauth } from "../../lib/api";
import { getMyPolicy } from "../../lib/handoff";
import {
  EXAMPLE, myPolicyPreauth, searchLibrary, type LibraryHit, type MyPolicyPreauth,
} from "../mypolicy/api";

export function PreauthScreen() {
  const carried = getMyPolicy();
  const [mode, setMode] = useState<"mine" | "typed">(carried ? "mine" : "typed");
  return (
    <div className="screen">
      <p className="blurb no-print">
        Fill in what you know; everything else is left blank and marked for the
        hospital. Print this and hand it to the insurance desk before
        admission. Nothing here is guessed — a form with an invented policy
        number is worse than a blank one, because the desk will act on it.
      </p>
      <div className="no-print" role="tablist" style={{ marginBottom: 12 }}>
        <button className={`add ${mode === "mine" ? "on" : ""}`} role="tab"
                aria-selected={mode === "mine"} onClick={() => setMode("mine")}>
          On my policy
        </button>{" "}
        <button className={`add ${mode === "typed" ? "on" : ""}`} role="tab"
                aria-selected={mode === "typed"} onClick={() => setMode("typed")}>
          Type the policy's terms
        </button>
      </div>
      {mode === "mine" ? <MinePack /> : <TypedPack />}
    </div>
  );
}

/** The pack on the user's own policy: from "My policy", or chosen here. */
function MinePack() {
  const carried = getMyPolicy();
  const base = carried?.request as {
    policy?: { doc_id: string }; schedule_text?: string;
    personal?: Record<string, unknown>; admission?: Record<string, unknown>;
  } | undefined;
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<LibraryHit[]>([]);
  const [policy, setPolicy] = useState<{ doc_id: string; label: string } | null>(
    base?.policy ? { doc_id: base.policy.doc_id, label: carried!.label } : null);
  const [scheduleText, setScheduleText] = useState(base?.schedule_text ?? "");
  const [date, setDate] = useState(String(base?.admission?.date ?? ""));
  const [procedure, setProcedure] = useState(String(base?.admission?.procedure_name ?? ""));
  const [cost, setCost] = useState<number | "">(
    typeof base?.admission?.procedure_cost === "number" ? base.admission.procedure_cost : "");
  const [days, setDays] = useState(Number(base?.admission?.days ?? 3));
  const [roomRate, setRoomRate] = useState<number | "">("");
  const [roomType, setRoomType] = useState("Room as chosen");
  const [name, setName] = useState("");
  const [cardId, setCardId] = useState("");
  const [pack, setPack] = useState<MyPolicyPreauth | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fromMyPolicy = Boolean(base?.policy) && policy?.doc_id === base?.policy?.doc_id;

  async function find() {
    try { setHits(await searchLibrary(query)); setError(null); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }

  function loadExample() {
    setPolicy({ doc_id: EXAMPLE.doc_id, label: "Star Health Assure (parsed wording)" });
    setScheduleText(EXAMPLE.schedule);
    setDate(EXAMPLE.admission); setDays(EXAMPLE.days); setProcedure(EXAMPLE.procedure);
    setCost(131000); setRoomRate(12000); setRoomType("Deluxe room"); setName("Rohan Mehta");
  }

  async function run() {
    if (!policy) { setError("Choose your policy first, or build the estimate on My policy."); return; }
    if (!date) { setError("Enter the planned admission date."); return; }
    if (roomRate === "") { setError("Enter the room rate the hospital offered, per day."); return; }
    const admission: Record<string, unknown> = fromMyPolicy
      ? { ...base!.admission, date, days }
      : { date, days, procedure_name: procedure || "Planned procedure",
          procedure_cost: cost === "" ? null : cost };
    setBusy(true);
    try {
      const p = await myPolicyPreauth({
        policy: { doc_id: policy.doc_id },
        schedule_text: scheduleText.trim() ? scheduleText : undefined,
        personal: fromMyPolicy ? base!.personal ?? {} : {},
        patient: { name, card_id: cardId },
        admission: { ...admission, room_rate_per_day: roomRate, room_type: roomType },
      });
      setPack(p); setError(null);
    } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  return (
    <>
      {error && <div className="error" role="alert">{error}</div>}
      <div className="cols">
        <section className="card no-print">
          <h2>Your policy</h2>
          {fromMyPolicy
            ? <p className="sub">From <b>My policy</b>: {policy!.label}, with the
                schedule, the details you gave and the admission you described there.</p>
            : (
              <>
                <p className="sub">
                  Pick it from the library and paste your schedule, or build the
                  estimate on <b>My policy</b> first and come back.{" "}
                  <button className="add" onClick={loadExample}>Load the worked example</button>
                </p>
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
                        <button onClick={() => {
                          setPolicy({ doc_id: h.doc_id, label: `${h.product_name} (${h.uin ?? "no UIN"})` });
                          setHits([]);
                        }}>
                          <span>{h.product_name}</span><b>{h.uin ?? "no UIN read"}</b><i>{h.insurer}</i>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {policy && <p className="sub">Using <b>{policy.label}</b>.</p>}
                <h3>Schedule, renewal notice or e-card</h3>
                <textarea rows={5} value={scheduleText} style={{ width: "100%" }}
                          onChange={(e) => setScheduleText(e.target.value)} />
                <Txt label="Procedure" v={procedure} set={setProcedure} />
                <label className="field">
                  <span>Expected cost<i>₹, without the room</i></span>
                  <input type="number" step={5000} value={cost}
                         onChange={(e) => setCost(e.target.value === "" ? "" : Number(e.target.value))} />
                </label>
              </>
            )}

          <h3>The admission</h3>
          <label className="field"><span>Admission date</span>
            <input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></label>
          <Num label="Nights" unit="" v={days} step={1} set={setDays} />
          <label className="field">
            <span>Room rate offered<i>₹ per day</i></span>
            <input type="number" step={500} value={roomRate}
                   onChange={(e) => setRoomRate(e.target.value === "" ? "" : Number(e.target.value))} />
          </label>
          <Txt label="Room type" v={roomType} set={setRoomType} />

          <h3>Patient</h3>
          <Txt label="Name" v={name} set={setName} />
          <Txt label="Insured card ID" v={cardId} set={setCardId} />

          <button className="add" style={{ marginTop: 16 }} onClick={run} disabled={busy}>
            {busy ? "Working…" : "Build the pack on my policy"}
          </button>{" "}
          {pack && <button className="add" onClick={() => window.print()}>Print this pack</button>}
          <p className="sub">Read in memory for this request; nothing is saved on the server.</p>
        </section>

        <section className="printable">
          {pack && (
            <>
              <p className="sub no-print">
                {pack.bill_source}. Sum insured left before this admission:{" "}
                {inr(pack.sum_insured.available_before)}.
              </p>
              <PackBody pack={pack} />
            </>
          )}
        </section>
      </div>
    </>
  );
}

/** The original W2 path: the policy's terms typed in. */
function TypedPack() {
  const [sumInsured, setSumInsured] = useState(500000);
  const [capPct, setCapPct] = useState(1);
  const [copay, setCopay] = useState(10);
  const [policyNo, setPolicyNo] = useState("");
  const [insurer, setInsurer] = useState("");
  const [name, setName] = useState("");
  const [cardId, setCardId] = useState("");
  const [cost, setCost] = useState(150000);
  const [procedure, setProcedure] = useState("Planned surgery");
  const [days, setDays] = useState(4);
  const [roomRate, setRoomRate] = useState(10000);
  const [ped, setPed] = useState(false);
  const [accident, setAccident] = useState(false);
  const [pack, setPack] = useState<Preauth | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    buildPreauth({
      policy: {
        sum_insured: sumInsured, room_cap_pct: capPct, copay_pct: copay,
        deductible: 0, proportionate: true, exclude_pharmacy: true,
        exclude_consumables: true, exclude_implant: true,
        insurer, policy_number: policyNo,
      },
      patient: { name, card_id: cardId },
      admission: {
        days, room_rate_per_day: roomRate, planned: true,
        is_pre_existing: ped, is_accident: accident,
        room_type: roomRate > (sumInsured * capPct) / 100 ? "Above entitlement" : "Within entitlement",
      },
      procedure_cost: cost,
      procedure_name: procedure,
    })
      .then((p) => { if (live) { setPack(p); setError(null); } })
      .catch((e) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [sumInsured, capPct, copay, policyNo, insurer, name, cardId, cost,
      procedure, days, roomRate, ped, accident]);

  return (
    <>
      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <section className="card no-print">
          <h2>What we know</h2>

          <h3>Your policy</h3>
          <Txt label="Insurer" v={insurer} set={setInsurer} />
          <Txt label="Policy number" v={policyNo} set={setPolicyNo} />
          <Num label="Sum insured" unit="₹" v={sumInsured} step={50000} set={setSumInsured} />
          <Num label="Room cap" unit={`% — ${inr((sumInsured * capPct) / 100)}/day`}
               v={capPct} step={0.25} set={setCapPct} />
          <Num label="Co-pay" unit="%" v={copay} step={5} set={setCopay} />

          <h3>Patient</h3>
          <Txt label="Name" v={name} set={setName} />
          <Txt label="Insured card ID" v={cardId} set={setCardId} />

          <h3>The admission</h3>
          <Txt label="Procedure" v={procedure} set={setProcedure} />
          <Num label="Expected cost" unit="₹" v={cost} step={10000} set={setCost} />
          <Num label="Nights" unit="" v={days} step={1} set={setDays} />
          <Num label="Room rate offered" unit="₹ per day" v={roomRate} step={1000} set={setRoomRate} />
          <Chk label="Declared pre-existing condition" v={ped} set={setPed} />
          <Chk label="This is an accident case" v={accident} set={setAccident} />

          <button className="add" style={{ marginTop: 16 }}
                  onClick={() => window.print()}>
            Print this pack
          </button>
          <p className="sub">
            Use your browser's "Save as PDF" in the print dialog.
          </p>
        </section>

        <section className="printable">
          {pack && <PackBody pack={pack} />}
        </section>
      </div>
    </>
  );
}

/** Flags, expected amount, checklist and Part C: the same for both paths. */
function PackBody({ pack }: { pack: Preauth }) {
  const sections = [...new Set(pack.fields.map((f) => f.section))];
  return (
            <>
              {pack.flags.length > 0 && (
                <div className="card">
                  <h2>Before you go in</h2>
                  {pack.flags.map((f, i) => (
                    <div key={i} className={`note ${f.severity === "stop" ? "stop"
                      : f.severity === "warn" ? "warn" : ""}`}>
                      <b>{f.title}</b>
                      {f.clause_id && <code className="clause">{f.clause_id}</code>}
                      <p>{f.detail}</p>
                    </div>
                  ))}
                </div>
              )}

              <div className="card">
                <h2>What the policy should pay</h2>
                <div className="headline">
                  <div className="fig"><b>{inr(pack.expected.bill)}</b>
                    <span>expected bill</span></div>
                  <div className="fig pay"><b>{inr(pack.expected.policy_pays)}</b>
                    <span>policy should pay</span></div>
                  <div className="fig cut"><b>{inr(pack.expected.you_pay)}</b>
                    <span>you should pay</span></div>
                </div>
                <ul className="wf">
                  {pack.expected.steps.map((s) => (
                    <li key={s.rule + s.label}>
                      <div className="wfhead">
                        <span><b>{s.label}</b>
                          {s.clause_id && <code className="clause">{s.clause_id}</code>}
                        </span>
                        <span className="amt">−{inr(s.amount)}</span>
                        <span className="run">{inr(s.running_total)}</span>
                      </div>
                      <p className="why">{s.because}</p>
                    </li>
                  ))}
                </ul>
                <div className="note">{pack.expected.disclaimer}</div>
              </div>

              <div className="card">
                <h2>Documents to carry</h2>
                <ul className="assumptions">
                  {pack.checklist.map((c, i) => (
                    <li key={i}><b>{c.item}</b> — {c.why}</li>
                  ))}
                </ul>
              </div>

              <div className="card">
                <h2>Request for Cashless Hospitalisation (Part C)</h2>
                <p className="sub">
                  {pack.filled_count} field(s) filled from what you gave us;{" "}
                  {pack.blank_count} left blank for the hospital. Prescribed by
                  IRDAI circular {pack.source.circular} dated {pack.source.dated},
                  effective {pack.source.effective}.
                </p>
                {sections.map((sec) => (
                  <div key={sec}>
                    <h3>{sec}</h3>
                    <table className="form">
                      <tbody>
                        {pack.fields.filter((f) => f.section === sec).map((f, i) => (
                          <tr key={i}>
                            <td className="flabel">{f.label}</td>
                            <td className="fvalue">
                              {f.value
                                ? <b>{f.value}</b>
                                : <span className="blank">
                                    ____________________
                                    <i>{f.source}</i>
                                  </span>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            </>
  );
}

function Txt({ label, v, set }: { label: string; v: string; set: (s: string) => void }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type="text" value={v} onChange={(e) => set(e.target.value)}
             style={{ width: 140 }} />
    </label>
  );
}

function Num({ label, unit, v, step, set }: {
  label: string; unit: string; v: number; step: number; set: (n: number) => void;
}) {
  return (
    <label className="field">
      <span>{label}{unit && <i>{unit}</i>}</span>
      <input type="number" step={step} value={v}
             onChange={(e) => set(Number(e.target.value))} />
    </label>
  );
}

function Chk({ label, v, set }: { label: string; v: boolean; set: (b: boolean) => void }) {
  return (
    <label className="field">
      <span>{label}</span>
      <input type="checkbox" checked={v} onChange={(e) => set(e.target.checked)} />
    </label>
  );
}
