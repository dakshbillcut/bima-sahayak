/**
 * A7 — ULIP and endowment true cost.
 *
 * Three steps: get the illustration in (paste its text, or type the figures),
 * check what was read, then see the IRR in each illustrated scenario, the
 * charges, term cover plus an index fund, and the red flags with their
 * sources. Every figure comes from the backend; this screen only arranges
 * inputs and shows results.
 *
 * Rules the redesign must keep (web/UI_BRIEF.md): the disclaimer stays on
 * screen; every assumption is shown and editable; judgement thresholds are
 * labelled as judgement; each flag shows its rule or its award evidence; a
 * synthetic illustration is always labelled as one.
 */
import { useState } from "react";
import {
  analyse, getExample, parseText,
  type Analysis, type Assumptions, type Flag, type Illustration, type Parsed,
} from "./api";

const inr = (n: number | null | undefined) =>
  n === null || n === undefined ? "—"
    : `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
const pct = (n: number | null | undefined) => (n === null || n === undefined ? "—" : `${n.toFixed(2)}%`);
const num = (s: string) => (s.trim() === "" ? null : Number(s));

type Manual = {
  kind: "linked" | "non_linked"; guaranteed: boolean; age: string; term: string; ppt: string;
  premium: string; sum_assured: string; at4: string; at8: string; net8: string;
};

/** The typed-in figures as an illustration: premium rows and the final year's value. */
function fromManual(m: Manual): Illustration {
  const term = Number(m.term), ppt = Number(m.ppt), premium = Number(m.premium);
  const rows = (final: number | null) => Array.from({ length: term }, (_, i) => ({
    year: i + 1, premium: i < ppt ? premium : 0, mortality: null, other_charges: null, gst: null,
    fund_end: m.kind === "linked" && i === term - 1 ? final : null, surrender: null,
    death_benefit: null, survival_benefit: null,
    maturity_benefit: m.kind === "non_linked" && i === term - 1 ? final : null,
    premium_allocation: null, policy_admin: null, guarantee: null, fmc: null, line: null, page: null,
  }));
  const scenarios = m.kind === "non_linked" && m.guaranteed
    ? [{ label: "guaranteed" as const, gross_pct: null, rows: rows(num(m.at8)), printed_net_yield_pct: null }]
    : [{ label: "4%" as const, gross_pct: 4, rows: rows(num(m.at4)), printed_net_yield_pct: null },
       { label: "8%" as const, gross_pct: 8, rows: rows(num(m.at8)), printed_net_yield_pct: num(m.net8) }];
  return {
    kind: m.kind, participating: m.kind === "non_linked" ? !m.guaranteed : null, annexure: null,
    product_name: null, insurer: null, uin: null, age: num(m.age), policy_term: term,
    premium_term: ppt, sum_assured: num(m.sum_assured), annual_premium: premium,
    premium_paid_year1: null, premium_paid_later: null, scenarios,
    source: { kind: "manual", file: null, note: "typed into the form", synthetic: false },
  };
}

function Basis({ f }: { f: Flag }) {
  return <>{f.basis.map((b) => <span key={b} className={`chip ${b === "judgement" ? "" : "ok"}`}>{b}</span>)}</>;
}

function FlagCard({ f }: { f: Flag }) {
  return (
    <div className={`card flag-${f.status}`}>
      <div className="sub">
        <b>{f.title}</b>{" "}
        <span className={`chip ${f.status === "raised" ? "stop" : f.status === "clear" ? "ok" : ""}`}>
          {f.status === "not_checked" ? "not checked" : f.status}
        </span>{" "}<Basis f={f} />
      </div>
      <p>{f.detail}</p>
      {f.threshold && (
        <div className="note">Threshold: {f.threshold.value} {f.threshold.label} — a judgement,
          not a regulation. Change it under Assumptions.</div>
      )}
      {f.rules.map((r) => (
        <div className="clause" key={r.clause + r.page}>
          {r.document} ({r.ref}), {r.clause}, page {r.page}: “{r.quote}”
        </div>
      ))}
      {f.w5 && (
        <div className="note">
          Ombudsman life awards that mention “{f.w5.phrase_family}”: {f.w5.mis_selling.share_pct}%
          [{f.w5.mis_selling.wilson95_pct.join(", ")}] of {f.w5.mis_selling.of.toLocaleString("en-IN")} mis-selling
          complaints against {f.w5.other_life.share_pct}% of {f.w5.other_life.of.toLocaleString("en-IN")} other
          life complaints ({f.w5.ratio}×). {f.w5.caveat} Source: <code>{f.w5.source}</code>.
        </div>
      )}
    </div>
  );
}

export function UlipScreen() {
  const [mode, setMode] = useState<"paste" | "form">("paste");
  const [text, setText] = useState("");
  const [parsed, setParsed] = useState<Parsed | null>(null);
  const [checked, setChecked] = useState(false);
  const [manual, setManual] = useState<Manual>({ kind: "linked", guaranteed: false, age: "", term: "",
    ppt: "", premium: "", sum_assured: "", at4: "", at8: "", net8: "" });
  const [a, setA] = useState<Assumptions>({});
  const [result, setResult] = useState<Analysis | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  const loadExample = () => getExample().then((ex) => { setText(ex.ulip_text); setParsed(null); setResult(null); }).catch(fail);
  const read = () => parseText(text).then((p) => { setParsed(p); setChecked(false); setError(null); }).catch(fail);
  const illustration = (): Illustration | null =>
    mode === "form" ? fromManual(manual) : parsed?.illustration ?? null;
  const run = (next: Assumptions = a) => {
    const ill = illustration();
    if (!ill) return;
    analyse(ill, next).then((r) => { setResult(r); setError(null); }).catch(fail);
  };
  const setNum = (k: keyof Assumptions) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setA({ ...a, [k]: num(e.target.value) });
  const setYes = (k: keyof Assumptions) => (e: React.ChangeEvent<HTMLSelectElement>) =>
    setA({ ...a, [k]: e.target.value === "" ? null : e.target.value === "yes" });

  return (
    <div className="screen">
      <p className="blurb">
        Sold a ULIP or an endowment plan? Put in its benefit illustration and see what it really
        returns, where the money goes, and how it compares with term cover plus an index fund.
      </p>
      <div className="banner warn">This compares cash flows under stated assumptions. It is not financial advice.</div>
      {error && <div className="error" role="alert">{error}</div>}

      <div className="cols">
        <button className={mode === "paste" ? "on" : ""} onClick={() => setMode("paste")}>Paste the illustration</button>
        <button className={mode === "form" ? "on" : ""} onClick={() => setMode("form")}>Type the figures in</button>
      </div>

      {mode === "paste" ? (
        <div className="card">
          <label className="field">The illustration's text (IRDAI Annexure 1 or 6 layout)
            <textarea id="ulip-text" rows={10} value={text} onChange={(e) => setText(e.target.value)} />
          </label>
          <button onClick={loadExample}>Load the synthetic example</button>{" "}
          <button id="ulip-read" onClick={read} disabled={!text.trim()}>Read it</button>
          {parsed && (
            <>
              {parsed.unread.map((u) => <div className="note" key={u}>Not read: {u}</div>)}
              {parsed.warnings.map((w) => <div className="note warn" key={w}>{w}</div>)}
              {parsed.illustration && (
                <>
                  {parsed.illustration.source.synthetic && (
                    <div className="banner warn">Synthetic illustration built for the demo: not a real policy's figures.</div>)}
                  <p className="sub">Check every row against your illustration ({parsed.privacy})</p>
                  <div className="scroll"><table>
                    <thead><tr><th>Year</th><th>Premium</th>
                      {parsed.illustration.scenarios.map((s) => <th key={s.label}>Fund / value at end ({s.label})</th>)}
                      {parsed.illustration.scenarios.map((s) => <th key={s.label + "sv"}>Surrender ({s.label})</th>)}
                    </tr></thead>
                    <tbody>{parsed.illustration.scenarios[0].rows.map((r, i) => (
                      <tr key={r.year}><td>{r.year}</td><td className="r">{inr(r.premium)}</td>
                        {parsed.illustration!.scenarios.map((s) => <td className="r" key={s.label}>{inr(s.rows[i]?.fund_end ?? s.rows[i]?.maturity_benefit)}</td>)}
                        {parsed.illustration!.scenarios.map((s) => <td className="r" key={s.label + "sv"}>{inr(s.rows[i]?.surrender)}</td>)}
                      </tr>))}
                    </tbody></table></div>
                  <label><input id="ulip-checked" type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
                    {" "}I have checked these figures against my illustration</label>
                </>
              )}
            </>
          )}
        </div>
      ) : (
        <div className="card">
          <label className="field">Kind of plan
            <select value={manual.kind} onChange={(e) => setManual({ ...manual, kind: e.target.value as Manual["kind"] })}>
              <option value="linked">Unit-linked (ULIP)</option><option value="non_linked">Endowment / traditional</option>
            </select></label>
          {manual.kind === "non_linked" && (
            <label><input type="checkbox" checked={manual.guaranteed} onChange={(e) => setManual({ ...manual, guaranteed: e.target.checked })} />
              {" "}Every benefit is guaranteed (non-par)</label>)}
          {([["age", "Age of the life assured"], ["term", "Policy term (years)"], ["ppt", "Premium payment term (years)"],
             ["premium", "Annualised premium (₹)"], ["sum_assured", "Sum assured (₹)"]] as const).map(([k, l]) => (
            <label className="field" key={k}>{l}
              <input inputMode="decimal" value={manual[k]} onChange={(e) => setManual({ ...manual, [k]: e.target.value })} /></label>))}
          {manual.kind === "non_linked" && manual.guaranteed ? (
            <label className="field">Guaranteed maturity benefit (₹)
              <input inputMode="decimal" value={manual.at8} onChange={(e) => setManual({ ...manual, at8: e.target.value })} /></label>
          ) : (<>
            <label className="field">{manual.kind === "linked" ? "Fund value at maturity at 4%" : "Total maturity benefit at 4%"} (₹)
              <input inputMode="decimal" value={manual.at4} onChange={(e) => setManual({ ...manual, at4: e.target.value })} /></label>
            <label className="field">{manual.kind === "linked" ? "Fund value at maturity at 8%" : "Total maturity benefit at 8%"} (₹)
              <input inputMode="decimal" value={manual.at8} onChange={(e) => setManual({ ...manual, at8: e.target.value })} /></label>
            <label className="field">Net yield printed at 8% (%), if shown
              <input inputMode="decimal" value={manual.net8} onChange={(e) => setManual({ ...manual, net8: e.target.value })} /></label>
          </>)}
        </div>
      )}

      <div className="card assumptions">
        <p className="sub">Assumptions and your answers (all editable)</p>
        <label className="field">Term plan premium you were quoted (₹ a year)
          <input id="ulip-term-premium" inputMode="decimal" onChange={setNum("term_premium")} /></label>
        <label className="field">Term cover (₹; default the sum assured)<input inputMode="decimal" onChange={setNum("term_cover")} /></label>
        <label className="field">Index fund expense ratio (% a year; assumed 1)<input inputMode="decimal" onChange={setNum("expense_ratio_pct")} /></label>
        <label className="field">Your yearly income (₹; optional, not stored)<input id="ulip-income" inputMode="decimal" onChange={setNum("income")} /></label>
        <label className="field">Were you told the returns were guaranteed?
          <select id="ulip-told-guaranteed" onChange={setYes("told_guaranteed")}><option value="">not answered</option><option value="yes">yes</option><option value="no">no</option></select></label>
        <label className="field">Was it presented as a deposit or a one-time payment?
          <select onChange={setYes("told_deposit")}><option value="">not answered</option><option value="yes">yes</option><option value="no">no</option></select></label>
        <label className="field">Was it sold at a bank branch?
          <select onChange={setYes("sold_at_bank")}><option value="">not answered</option><option value="yes">yes</option><option value="no">no</option></select></label>
        <p className="note">Judgement thresholds (not regulations):</p>
        <label className="field">Age at maturity (60)<input inputMode="decimal" onChange={setNum("max_age_at_maturity")} /></label>
        <label className="field">Retirement age (60)<input inputMode="decimal" onChange={setNum("retirement_age")} /></label>
        <label className="field">Premium as % of income (10)<input inputMode="decimal" onChange={setNum("premium_income_max_pct")} /></label>
        <label className="field">IRR gap to the alternative, points (1)<input inputMode="decimal" onChange={setNum("irr_gap_pp")} /></label>
        <button id="ulip-analyse" onClick={() => run()}
                disabled={mode === "paste" ? !(parsed?.illustration && checked) : !(manual.term && manual.ppt && manual.premium)}>
          Work out the true cost</button>
      </div>

      {result && (
        <div className="ulip-result">
          {result.synthetic_note && <div className="banner warn">{result.synthetic_note}</div>}
          {result.illustrative_only && <div className="note">{result.illustrative_only}</div>}
          {result.warnings.map((w) => <div className="note warn" key={w}>{w}</div>)}

          <div className="scenarios">
            {result.scenarios.map((s) => (
              <div className="card scn" key={s.label} data-scenario={s.label}>
                <div className="sub">{s.label === "guaranteed" ? "Guaranteed benefits" : `At ${s.label} gross a year`}</div>
                <div className="fig"><span>Your real return (IRR)</span><b className="irr">{pct(s.irr_pct)}</b></div>
                {s.irr_note && <div className="note">{s.irr_note}</div>}
                <div className="fig"><span>Paid in</span><b>{inr(result.premiums_total)}</b></div>
                <div className="fig"><span>Back at maturity ({s.maturity_from})</span><b>{inr(s.maturity_value)}</b></div>
                {s.printed_net_yield_pct !== null && (
                  <div className="note">The illustration prints a net yield of {pct(s.printed_net_yield_pct)}; over your
                    actual cash flows it is {pct(s.irr_pct)}. {result.net_yield_rule &&
                    <>The printed figure leaves out mortality charges by definition ({result.net_yield_rule.clause}, page {result.net_yield_rule.page}).</>}</div>)}
                {s.reduction_in_yield_pp !== null && <div className="note">Charges and cover take {s.reduction_in_yield_pp.toFixed(2)} points a year off the gross return.</div>}

                <p className="sub">Where the money goes</p>
                {s.charges.available ? (
                  <table><tbody>
                    {Object.entries(s.charges.totals ?? {}).filter(([, v]) => v !== null).map(([k, v]) => (
                      <tr key={k}><td>{k.replace(/_/g, " ")}</td><td className="r">{inr(v)}</td></tr>))}
                    <tr><td><b>Total charges (Part A)</b></td><td className="r"><b>{inr(s.charges.total)}</b> ({s.charges.total_pct_of_premiums}% of premiums)</td></tr>
                  </tbody></table>
                ) : <div className="note">{s.charges.reason}</div>}
                {s.charges.reason && s.charges.available && <div className="note">{s.charges.reason}</div>}
                {s.charges.cost_note && <div className="note">{s.charges.cost_note}</div>}

                <p className="sub">Term cover plus an index fund</p>
                {s.alternatives.map((alt) => (
                  <div key={alt.gross_pct} className="alt">
                    <div className="note">Index fund at {alt.gross_pct}% gross less {alt.expense_pct}% expenses;
                      cover {inr(alt.term_cover)} for {alt.term_years} years.</div>
                    {alt.break_even_note && <div className="note">{alt.break_even_note}</div>}
                    {alt.final_value !== null && (
                      <div className="fig"><span>Alternative at maturity (term premium {inr(alt.term_premium)})</span>
                        <b>{inr(alt.final_value)}</b> ({alt.difference! >= 0 ? "+" : ""}{inr(alt.difference)} vs the policy; IRR {pct(alt.alternative_irr_pct)})</div>)}
                    {alt.shortfall_years.length > 0 && <div className="note stop">The fund runs short in years {alt.shortfall_years.join(", ")}.</div>}
                  </div>))}

                {s.surrender.length > 0 && (<>
                  <p className="sub">If you surrender early</p>
                  <table><thead><tr><th>End of year</th><th>Paid in</th><th>Surrender value</th><th>IRR</th></tr></thead>
                    <tbody>{s.surrender.map((r) => (
                      <tr key={r.year}><td>{r.year}</td><td className="r">{inr(r.paid_in)}</td><td className="r">{inr(r.value)}</td><td className="r">{pct(r.irr_pct)}</td></tr>))}</tbody></table>
                </>)}
              </div>))}
          </div>

          <p className="sub">Red flags</p>
          {result.flags.map((f) => <FlagCard key={f.id} f={f} />)}

          {result.product && (
            <div className="card">
              <p className="sub">Product {result.product.uin}</p>
              {result.product.listed ? <p>IRDAI's list: {result.product.listed.product_name} ({result.product.listed.insurer}), {result.product.listed.status}.</p>
                : <p>Not on IRDAI's list of life products as downloaded on 15 Nov 2026.</p>}
              {result.product.lifespec.map((d) => (
                <div className="note" key={d.file}>Policy document {d.file}: fund management charge{" "}
                  {d.charges.fund_management_pct_pa.value !== null ? `${d.charges.fund_management_pct_pa.value}% a year (page ${d.charges.fund_management_pct_pa.page})` : "not stated"};
                  free look {d.free_look_days.value !== null ? `${d.free_look_days.value} days (page ${d.free_look_days.page})` : "not stated"}.</div>))}
              {result.product.lifespec_note && <div className="note">{result.product.lifespec_note}</div>}
            </div>)}

          <div className="card">
            <p className="sub">Every assumption</p>
            <table><thead><tr><th>Assumption</th><th>Value</th><th>Default</th><th>Kind</th><th>Basis</th></tr></thead>
              <tbody>{result.assumptions.map((r) => (
                <tr key={r.key}><td>{r.key.replace(/_/g, " ")}</td><td>{String(r.value ?? "—")}</td><td>{String(r.default ?? "—")}</td><td>{r.kind}</td><td>{r.basis}</td></tr>))}</tbody></table>
            {result.conventions.map((c) => <div className="note" key={c}>{c}</div>)}
          </div>
          <div className="banner warn">{result.disclaimer}</div>
        </div>
      )}
    </div>
  );
}
