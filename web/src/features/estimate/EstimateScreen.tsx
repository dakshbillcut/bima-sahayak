/**
 * V0 — pre-admission estimate.
 *
 * The screen exists for one number: what a room upgrade will actually cost
 * you, before you take the room. Everything else is context for it.
 *
 * As everywhere, no money is computed here. The table renders what
 * /api/estimate returned, and the "cost of going one category up" is a figure
 * the backend produced, not a subtraction done in the browser.
 */
import { useEffect, useState } from "react";
import {
  estimate,
  inr,
  searchProcedures,
  type Estimate,
  type ProcedureHit,
} from "../../lib/api";

const TIERS = [
  ["metro", "Metro (Delhi, Mumbai, Bengaluru…)"],
  ["tier1", "Tier 1 city"],
  ["tier2", "Tier 2 city"],
  ["tier3", "Tier 3 / town"],
] as const;

export function EstimateScreen() {
  const [query, setQuery] = useState("cataract");
  const [hits, setHits] = useState<ProcedureHit[]>([]);
  const [chosen, setChosen] = useState<ProcedureHit | null>(null);
  const [cost, setCost] = useState(150000);
  const [tier, setTier] = useState<string>("tier1");
  const [days, setDays] = useState(4);
  const [sumInsured, setSumInsured] = useState(500000);
  const [capPct, setCapPct] = useState(1);
  const [copay, setCopay] = useState(10);
  const [result, setResult] = useState<Estimate | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function find() {
    try {
      setHits(await searchProcedures(query, 8));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  useEffect(() => {
    let live = true;
    estimate({
      policy: {
        sum_insured: sumInsured, room_cap_pct: capPct, copay_pct: copay,
        deductible: 0, proportionate: true, exclude_pharmacy: true,
        exclude_consumables: true, exclude_implant: true,
      },
      procedure_cost: cost,
      procedure_name: chosen?.name ?? "Planned procedure",
      procedure_source: chosen?.source ?? "",
      procedure_year: chosen?.year ?? "",
      city_tier: tier,
      days,
    })
      .then((r) => { if (live) { setResult(r); setError(null); } })
      .catch((e) => { if (live) setError(e instanceof Error ? e.message : String(e)); });
    return () => { live = false; };
  }, [cost, tier, days, sumInsured, capPct, copay, chosen]);

  const best = result?.options.find((o) => o.room === result.best_for_you);

  return (
    <div className="screen">
      <p className="blurb">
        Before you are admitted, see what this policy would pay and what you
        would pay — and above all, what choosing a room above your entitlement
        would cost. That is knowable in advance, and almost nobody is told.
      </p>

      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <section className="card">
          <h2>What and where</h2>

          <h3>Procedure</h3>
          <div className="tamper" style={{ gridTemplateColumns: "1fr auto" }}>
            <input type="text" value={query}
                   placeholder="e.g. cataract, hernia, angioplasty"
                   onChange={(e) => setQuery(e.target.value)}
                   onKeyDown={(e) => e.key === "Enter" && find()} />
            <button className="add" onClick={find}>Search</button>
          </div>
          {hits.length > 0 && (
            <ul className="hits">
              {hits.map((h, i) => (
                <li key={i}>
                  <button onClick={() => { setChosen(h); setCost(h.cost); setHits([]); }}>
                    <span>{h.name}</span>
                    <b>{inr(h.cost)}</b>
                    <i>{h.source} {h.year}</i>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {chosen && (
            <p className="sub">
              Using <b>{chosen.name}</b> at {inr(chosen.cost)} from{" "}
              {chosen.source} ({chosen.year}). Hospitals are not bound by these
              schedules and routinely charge more — adjust below.
            </p>
          )}

          <label className="field">
            <span>Procedure cost<i>₹, before city adjustment</i></span>
            <input type="number" step={5000} value={cost}
                   onChange={(e) => setCost(Number(e.target.value))} />
          </label>
          <label className="field">
            <span>City</span>
            <select value={tier} onChange={(e) => setTier(e.target.value)}>
              {TIERS.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </select>
          </label>
          <label className="field">
            <span>Expected stay<i>nights</i></span>
            <input type="number" min={1} max={60} value={days}
                   onChange={(e) => setDays(Number(e.target.value))} />
          </label>

          <h3>Your policy</h3>
          <label className="field">
            <span>Sum insured<i>₹</i></span>
            <input type="number" step={50000} value={sumInsured}
                   onChange={(e) => setSumInsured(Number(e.target.value))} />
          </label>
          <label className="field">
            <span>Room cap
              <i>% of sum insured{result &&
                ` — ${inr(result.policy.eligible_room_per_day)}/day`}</i></span>
            <input type="number" step={0.25} value={capPct}
                   onChange={(e) => setCapPct(Number(e.target.value))} />
          </label>
          <label className="field">
            <span>Co-pay<i>%</i></span>
            <input type="number" step={5} value={copay}
                   onChange={(e) => setCopay(Number(e.target.value))} />
          </label>
        </section>

        <section>
          {result && (
            <>
              {result.upgrade_cost !== null && result.upgrade_cost > 0 && (
                <div className="note stop">
                  <b>Taking a room one category above your entitlement would
                  cost you {inr(result.upgrade_cost)} extra.</b>
                  <p>
                    Not because the room costs that much more — it does not.
                    Going above your entitlement makes clause 4.3 re-price the
                    whole bill in the ratio of what you are entitled to over
                    what you are charged.
                  </p>
                </div>
              )}

              <div className="headline">
                <div className="fig">
                  <b>{inr(result.procedure.adjusted_cost)}</b>
                  <span>estimated procedure cost</span>
                </div>
                <div className="fig">
                  <b>{inr(result.policy.eligible_room_per_day)}</b>
                  <span>room you are entitled to, per day</span>
                </div>
                {best && (
                  <div className="fig pay">
                    <b>{inr(best.you_pay)}</b>
                    <span>you pay, at {best.room.toLowerCase()}</span>
                  </div>
                )}
              </div>

              <div className="card">
                <h2>Every room choice, priced</h2>
                <p className="sub">
                  The cheapest room is not always the cheapest outcome, and the
                  dearest is almost never worth it.
                </p>
                <div className="scroll">
                  <table className="bill">
                    <thead>
                      <tr>
                        <th>Room</th><th className="r">Rate / day</th>
                        <th className="r">Bill</th><th className="r">Policy pays</th>
                        <th className="r">You pay</th>
                        <th className="r">Proportionate deduction</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.options.map((o) => (
                        <tr key={o.room}
                            className={o.room === result.best_for_you ? "best" : ""}>
                          <td>
                            {o.room}
                            {o.within_entitlement && <span className="chip ok">within</span>}
                          </td>
                          <td className="r mono">{inr(o.room_rate_per_day)}</td>
                          <td className="r mono">{inr(o.bill)}</td>
                          <td className="r mono">{inr(o.policy_pays)}</td>
                          <td className="r mono"><b>{inr(o.you_pay)}</b></td>
                          <td className="r mono">
                            {o.proportionate_deduction > 0
                              ? <span className="bad">−{inr(o.proportionate_deduction)}</span>
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="card">
                <h2>What this assumes</h2>
                <ul className="assumptions">
                  {result.assumptions.map((a, i) => <li key={i}>{a}</li>)}
                </ul>
                <div className="note">{result.disclaimer}</div>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
