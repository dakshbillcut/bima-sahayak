/**
 * W2 — the pre-authorisation pack.
 *
 * What the user prints and hands the hospital's insurance desk. The browser's
 * own print dialog produces the PDF: adding a PDF library to a demo whose
 * whole selling point is "one dependency, runs offline" would not earn its
 * place, and every machine already has a print-to-PDF.
 *
 * `@media print` in styles.css hides the controls and prints the pack alone.
 */
import { useEffect, useState } from "react";
import { buildPreauth, inr, type Preauth } from "../../lib/api";

export function PreauthScreen() {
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

  const sections = pack
    ? [...new Set(pack.fields.map((f) => f.section))]
    : [];

  return (
    <div className="screen">
      <p className="blurb no-print">
        Fill in what you know; everything else is left blank and marked for the
        hospital. Print this and hand it to the insurance desk before
        admission. Nothing here is guessed — a form with an invented policy
        number is worse than a blank one, because the desk will act on it.
      </p>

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
          {pack && (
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
          )}
        </section>
      </div>
    </div>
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
