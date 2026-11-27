/**
 * A6 — My policies.
 *
 * The household's health and life policies on one page: renewals, premiums as
 * the schedules print them, overlaps, gaps, health underinsurance in rupees on
 * the advisor's basket of likely claims, and life cover in years of income.
 * Documents are uploaded or pasted (in place of an account aggregator or ABHA
 * pull); nothing is fetched from any account and nothing is stored.
 *
 * Rules the redesign must keep (web/UI_BRIEF.md): the notice stays on screen;
 * policies are listed in the order the user added them, never ranked; every
 * figure is the backend's; a range is shown as a range; the life multiple is
 * labelled as the user's own assumption and has no default; synthetic examples
 * are labelled as synthetic.
 */
import { useState } from "react";
import {
  checkPortfolio, getExample, readDocument, searchLibrary,
  type CheckRequest, type ClaimRow, type HealthIn, type LifeIn, type Member, type Portfolio,
  type ReadResult,
} from "./api";

const inr = (n: number | null | undefined) =>
  n === null || n === undefined ? "—"
    : `₹${n.toLocaleString("en-IN", { maximumFractionDigits: 0 })}`;
const range = (lo: number, hi: number) => (lo === hi ? inr(lo) : `${inr(lo)} to ${inr(hi)}`);
const num = (s: string) => (s.trim() === "" ? undefined : Number(s));
const FREQ = ["annual", "half_yearly", "quarterly", "monthly", "single"];
const PLANS = ["term", "ulip", "endowment", "whole_life", "money_back", "other"];

const emptyRequest = (): CheckRequest => ({
  household: { members: [{ name: "", age: 35, relation: "self" }] }, health: [], life: [],
});

function toBase64(file: File): Promise<string> {
  return new Promise((ok, bad) => {
    const r = new FileReader();
    r.onload = () => ok(String(r.result).split(",")[1] ?? "");
    r.onerror = () => bad(r.error);
    r.readAsDataURL(file);
  });
}

function Readings({ r }: { r: ReadResult }) {
  return (
    <div className="note">
      <div>{r.check} {r.privacy}</div>
      <table><tbody>{r.fields.map((f, i) => (
        <tr key={f.field + i}><td>{f.field.replace(/_/g, " ")}</td>
          <td>{typeof f.value === "object" ? JSON.stringify(f.value) : String(f.value)}
            {f.conflict && <span className="chip stop">conflict: pick one</span>}</td>
          <td className="mono">p.{f.page}: {f.quote}</td></tr>))}</tbody></table>
      {r.notes.map((n) => <div key={n}>{n}</div>)}
    </div>
  );
}

function HealthCard({ h, members, set, remove }: {
  h: HealthIn; members: Member[]; set: (h: HealthIn) => void; remove: () => void;
}) {
  const [read, setRead] = useState<ReadResult | null>(null);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<{ doc_id: string; insurer: string; product_name: string }[]>([]);
  const typed = h.policy?.typed;
  const mode = typed ? "typed" : "library";
  const setTyped = (k: string, v: number | boolean | string | undefined) =>
    set({ ...h, policy: { typed: { ...(typed ?? {}), [k]: v as never } } });
  const readIt = (body: { text?: string; pdf_base64?: string }) =>
    readDocument({ ...body, kind: "health" }).then((r) => {
      setRead(r);
      if (r.library_matches?.[0] && !h.policy?.doc_id && !typed)
        set({ ...h, ...body.text ? { schedule_text: body.text } : {},
              policy: { doc_id: r.library_matches[0].doc_id } });
    });
  return (
    <div className="card">
      <div className="sub"><b>{h.id}</b> health policy{" "}
        <button onClick={remove}>Remove</button></div>
      <label className="field">Label (optional)
        <input value={h.label ?? ""} onChange={(e) => set({ ...h, label: e.target.value })} /></label>
      <label className="field">How we know its rules
        <select value={mode} onChange={(e) => set({ ...h, policy: e.target.value === "typed"
          ? { typed: { sum_insured: 0 } } : {} })}>
          <option value="library">Its wording is in the library</option>
          <option value="typed">Type its main values in by hand</option>
        </select></label>
      <label className="field">Schedule, renewal notice or e-card (paste the text)
        <textarea rows={4} value={h.schedule_text ?? ""}
                  onChange={(e) => set({ ...h, schedule_text: e.target.value })} /></label>
      <label className="field">…or upload it as a PDF (read in memory, not stored)
        <input type="file" accept="application/pdf" onChange={async (e) => {
          const f = e.target.files?.[0]; if (!f) return;
          const b64 = await toBase64(f);
          set({ ...h, schedule_pdf_base64: b64 }); readIt({ pdf_base64: b64 });
        }} /></label>
      <button disabled={!h.schedule_text?.trim()} onClick={() => readIt({ text: h.schedule_text })}>
        Read the schedule</button>
      {read && <Readings r={read} />}
      {mode === "library" ? (
        <div>
          <div className="note">Policy wording: {h.policy?.doc_id ?? "not picked yet"}
            {read?.library_matches?.map((m) => (
              <button key={m.doc_id} onClick={() => set({ ...h, policy: { doc_id: m.doc_id } })}>
                Use {m.product_name} ({m.matched_on})</button>))}</div>
          <label className="field">Search the library by UIN or name
            <input value={q} onChange={(e) => setQ(e.target.value)} /></label>
          <button disabled={q.trim().length < 2}
                  onClick={() => searchLibrary(q).then((r) => setHits(r.results))}>Search</button>
          {hits.map((x) => (
            <button key={x.doc_id} onClick={() => set({ ...h, policy: { doc_id: x.doc_id } })}>
              {x.insurer} · {x.product_name}</button>))}
        </div>
      ) : (
        <div className="field-grid">
          {([["sum_insured", "Sum insured (₹)"], ["room_limit_per_day", "Room limit (₹ a day)"],
             ["room_cap_pct", "or room limit (% of sum insured a day)"],
             ["co_pay_pct", "Co-pay (%)"], ["deductible", "Deductible (₹)"]] as const).map(([k, l]) => (
            <label className="field" key={k}>{l}
              <input inputMode="decimal" value={typed?.[k] === undefined ? "" : String(typed[k])}
                     onChange={(e) => setTyped(k, num(e.target.value))} /></label>))}
          <label className="field">Proportionate deduction
            <select value={typed?.proportionate === undefined ? "" : String(typed.proportionate)}
                    onChange={(e) => setTyped("proportionate",
                      e.target.value === "" ? undefined : e.target.value === "true")}>
              <option value="">not known</option><option value="true">applies</option>
              <option value="false">does not apply</option></select></label>
        </div>
      )}
      <div className="field">Covers{" "}
        {members.map((m, i) => (
          <label key={i}><input type="checkbox" checked={h.covers.includes(i)}
            onChange={(e) => set({ ...h, covers: e.target.checked ? [...h.covers, i].sort()
              : h.covers.filter((x) => x !== i) })} /> {m.name || m.relation || `member ${i + 1}`}{" "}
          </label>))}</div>
      <label className="field">Family floater (one sum insured shared)
        <select value={h.floater === undefined ? "" : String(h.floater)}
                onChange={(e) => set({ ...h, floater: e.target.value === "" ? undefined
                  : e.target.value === "true" })}>
          <option value="">as the schedule says</option><option value="true">yes</option>
          <option value="false">no, each member has their own</option></select></label>
      <label className="field">Premium (₹, if the schedule does not show it)
        <input inputMode="decimal" value={h.premium ?? ""}
               onChange={(e) => set({ ...h, premium: num(e.target.value) })} /></label>
      <label className="field">Premium frequency
        <select value={h.premium_frequency ?? ""}
                onChange={(e) => set({ ...h, premium_frequency: e.target.value || undefined })}>
          <option value="">as the schedule says</option>
          {FREQ.map((f) => <option key={f} value={f}>{f.replace("_", "-")}</option>)}</select></label>
    </div>
  );
}

function LifeCard({ p, members, set, remove }: {
  p: LifeIn; members: Member[]; set: (p: LifeIn) => void; remove: () => void;
}) {
  const [read, setRead] = useState<ReadResult | null>(null);
  const readIt = (body: { text?: string; pdf_base64?: string }) =>
    readDocument({ ...body, kind: "life" }).then(setRead);
  return (
    <div className="card">
      <div className="sub"><b>{p.id}</b> life policy <button onClick={remove}>Remove</button></div>
      <label className="field">Schedule or policy bond (paste the text)
        <textarea rows={4} value={p.schedule_text ?? ""}
                  onChange={(e) => set({ ...p, schedule_text: e.target.value })} /></label>
      <label className="field">…or upload it as a PDF (read in memory, not stored)
        <input type="file" accept="application/pdf" onChange={async (e) => {
          const f = e.target.files?.[0]; if (!f) return;
          const b64 = await toBase64(f);
          set({ ...p, schedule_pdf_base64: b64 }); readIt({ pdf_base64: b64 });
        }} /></label>
      <button disabled={!p.schedule_text?.trim()} onClick={() => readIt({ text: p.schedule_text })}>
        Read the schedule</button>
      {read && <><Readings r={read} />
        {read.plan_type && <div className="note">Plan type: {read.plan_type.value ?? "not stated"} ({read.plan_type.from})</div>}</>}
      <label className="field">Whose life
        <select value={p.life_assured ?? ""} onChange={(e) => set({ ...p,
          life_assured: e.target.value === "" ? null : Number(e.target.value) })}>
          <option value="">not said</option>
          {members.map((m, i) => <option key={i} value={i}>{m.name || m.relation || `member ${i + 1}`}</option>)}
        </select></label>
      <label className="field">Plan type
        <select value={p.plan_type ?? ""} onChange={(e) => set({ ...p, plan_type: e.target.value || undefined })}>
          <option value="">as read</option>{PLANS.map((x) => <option key={x}>{x}</option>)}</select></label>
      {([["sum_assured", "Sum assured (₹)"], ["premium", "Premium (₹)"]] as const).map(([k, l]) => (
        <label className="field" key={k}>{l} (if not on the schedule)
          <input inputMode="decimal" value={p[k] ?? ""} onChange={(e) => set({ ...p, [k]: num(e.target.value) })} /></label>))}
      <label className="field">Premium frequency
        <select value={p.premium_frequency ?? ""}
                onChange={(e) => set({ ...p, premium_frequency: e.target.value || undefined })}>
          <option value="">as the schedule says</option>
          {FREQ.map((f) => <option key={f} value={f}>{f.replace("_", "-")}</option>)}</select></label>
      <label className="field">Next premium due (YYYY-MM-DD)
        <input value={p.next_due ?? ""} onChange={(e) => set({ ...p, next_due: e.target.value || undefined })} /></label>
    </div>
  );
}

function ClaimTable({ rows }: { rows: ClaimRow[] }) {
  return (
    <div className="scroll"><table>
      <thead><tr><th>Member</th><th>Claim</th><th>Bill</th><th>Each policy alone</th>
        <th>You pay</th><th>Why</th></tr></thead>
      <tbody>{rows.map((c) => (
        <tr key={c.member_index + c.key} data-claim={`${c.member_index}-${c.key}`}>
          <td>{c.member}</td><td>{c.name}</td><td className="r">{inr(c.bill)}</td>
          <td>{c.policies.length === 0 ? "no policy covers" : c.policies.map((p) => (
            <div key={p.id}>{p.id}: {inr(p.pays)}</div>))}</td>
          <td className="r"><b>{range(c.you_pay_low, c.you_pay_high)}</b>
            {!c.exact && <div className="note">{c.basis}</div>}</td>
          <td>{c.policies.map((p) => (
            <div key={p.id}>{p.steps.map((s) => (
              <div className="clause" key={s.rule + s.label}>{p.id}: {s.label} {inr(s.amount)}
                {s.clause_id && <> (clause {s.clause_id}{s.page ? `, page ${s.page}` : ""})</>}</div>))}
              {p.grounds.map((g) => <div className="clause" key={g}>{p.id}: {g}</div>)}</div>))}</td>
        </tr>))}</tbody></table></div>
  );
}

function Results({ r }: { r: Portfolio }) {
  const u = r.underinsurance;
  return (
    <div className="portfolio-result">
      <div className="banner warn">{r.synthetic_note} {r.privacy}</div>
      {r.assumptions.map((a) => <div className="note" key={a}>{a}</div>)}

      <div className="card"><p className="sub">Your policies (in the order you added them)</p>
        <table><tbody>{r.policies.map((p) => (
          <tr key={p.policy}><td><b>{p.policy}</b></td><td>{p.name}</td>
            <td>{p.kind === "health" ? `covers ${p.covers?.join(", ")}` : `life of ${p.life_assured ?? "not said"}`}</td>
            <td className="r">{p.kind === "health" ? inr(p.sum_insured) : inr(p.sum_assured)}</td>
            <td>{p.kind === "health" ? p.sum_insured_source : p.sum_assured_source}
              {p.not_run_because && <div className="note">Not in the rupee figures: {p.not_run_because}</div>}
              {p.notes.map((n) => <div className="note" key={n}>{n}</div>)}
              {p.see_also && <div className="note">See also: {p.see_also}</div>}</td></tr>))}</tbody></table></div>

      <div className="card"><p className="sub">Gaps</p>
        {r.gaps.length === 0 ? <p>None found.</p> : r.gaps.map((g, i) => (
          <div className="note warn" key={i} data-gap={g.kind}>{g.detail}</div>))}</div>

      <div className="card"><p className="sub">Health: what you would pay on your basket of likely claims</p>
        <div className="fig"><span>Basket of claims (each once, synthetic bills)</span><b>{inr(u.totals.basket_bill)}</b></div>
        <div className="fig"><span>You would pay</span>
          <b id="portfolio-shortfall">{range(u.totals.basket_you_pay_low, u.totals.basket_you_pay_high)}</b></div>
        <div className="fig"><span>Expected a year (NSS admission rates)</span>
          <b>{range(u.totals.expected_you_pay_per_year_low, u.totals.expected_you_pay_per_year_high)}</b></div>
        <div className="note">At {u.price_level}× the CGHS rate, room {inr(u.room_rate_per_day)} a day. {r.method.when}</div>
        <table><thead><tr><th>Member</th><th>Policies</th><th>Basket bill</th><th>You pay</th><th>Expected a year</th></tr></thead>
          <tbody>{u.members.map((m) => (
            <tr key={m.member_index}><td>{m.member}</td><td>{m.policies.join(", ") || "none"}</td>
              <td className="r">{inr(m.basket_bill)}</td>
              <td className="r">{range(m.basket_you_pay_low, m.basket_you_pay_high)}</td>
              <td className="r">{range(m.expected_you_pay_per_year_low, m.expected_you_pay_per_year_high)}</td></tr>))}</tbody></table>
        <ClaimTable rows={u.claims} />
        {r.sensitivity.length > 0 && (
          <table><thead><tr><th>Price level</th><th>Basket bill</th><th>You would pay</th></tr></thead>
            <tbody>{r.sensitivity.map((s) => (
              <tr key={s.price_level}><td>{s.price_level}×</td><td className="r">{inr(s.basket_bill)}</td>
                <td className="r">{range(s.basket_you_pay_low, s.basket_you_pay_high)}</td></tr>))}</tbody></table>)}
        {u.floaters.map((f) => (
          <div className="note" key={f.policy}>{f.policy} ({f.floater_source}): one claim per member in the same
            year, the shared sum insured drawn down claim by claim, leaves you {inr(f.you_pay_same_year)} to pay
            against {inr(f.you_pay_separate_years)} in separate years ({inr(f.extra_from_sharing)} more from sharing).</div>))}
        {u.waiting_periods.filter((w) => w.known).map((w, i) => (
          <div className="note" key={i}>{w.policy}: {w.kind?.replace("_", " ")} waiting period of {w.months} months
            runs until {w.ends}{w.clause_id && ` (clause ${w.clause_id}${w.page ? `, page ${w.page}` : ""})`}.</div>))}
        {u.waiting_periods.filter((w) => !w.known).map((w, i) => <div className="note" key={"u" + i}>{w.policy}: {w.note}</div>)}
      </div>

      {r.overlaps.length > 0 && (
        <div className="card"><p className="sub">Overlaps: two policies on one person</p>
          {r.overlaps.map((o, i) => (
            <div key={i}><p>{o.member}: {o.policies.join(" and ")} ({o.risk}). {o.what_it_means}</p>
              <div className="clause">{o.rule.document} ({o.rule.ref}), {o.rule.clause}, page {o.rule.page}: “{o.rule.quote}”</div></div>))}
        </div>)}

      <div className="card"><p className="sub">Life cover</p>
        <div className="note">{r.life_cover.multiple_note}</div>
        <table><thead><tr><th>Life</th><th>Income</th><th>Cover</th><th>Years of income</th>
          <th>Your multiple</th><th>Short of it by</th></tr></thead>
          <tbody>{r.life_cover.members.map((m) => (
            <tr key={m.member}><td>{m.member}</td><td className="r">{inr(m.annual_income)}</td>
              <td className="r">{inr(m.cover)}</td>
              <td className="r">{m.cover_years_of_income ?? "—"}</td>
              <td className="r">{m.multiple ?? "not set"}</td>
              <td className="r">{m.shortfall === null ? "—" : inr(m.shortfall)}</td></tr>))}</tbody></table>
        <div className="note">{r.life_cover.note}</div></div>

      <div className="card"><p className="sub">Renewals and premiums due</p>
        <table><tbody>{r.renewals.map((x, i) => (
          <tr key={i} className={x.within_window ? "bad" : ""}><td>{x.policy}</td><td>{x.what ?? ""}</td>
            <td>{x.date ?? x.note}</td>
            <td>{x.days_left === undefined ? "" : x.past ? `${-x.days_left} days ago` : `in ${x.days_left} days`}</td>
            <td>{x.grace_note}</td></tr>))}</tbody></table>
        {r.renewals.find((x) => x.rule)?.rule && (() => {
          const g = r.renewals.find((x) => x.rule)!.rule!;
          return <div className="clause">{g.document} ({g.ref}), {g.clause}, page {g.page}: “{g.quote}”</div>;
        })()}</div>

      <div className="card"><p className="sub">Premiums (as your schedules print them)</p>
        <table><tbody>{r.premiums.policies.map((p) => (
          <tr key={p.policy}><td>{p.policy}</td><td>{p.name}</td><td className="r">{inr(p.premium)}</td>
            <td>{p.frequency ?? "frequency not stated"}</td><td>{p.source_label}</td></tr>))}</tbody></table>
        <div className="fig"><span>A year, where the frequency is known</span><b>{inr(r.premiums.per_year_known)}</b></div>
        <div className="note">{r.premiums.note}</div></div>

      <div className="banner warn" id="portfolio-notice">{r.notice}</div>
    </div>
  );
}

export function PortfolioScreen() {
  const [req, setReq] = useState<CheckRequest>(emptyRequest);
  const [result, setResult] = useState<Portfolio | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  const hh = req.household;
  const setHh = (k: keyof CheckRequest["household"], v: unknown) =>
    setReq({ ...req, household: { ...hh, [k]: v } });
  const setMember = (i: number, m: Member) =>
    setHh("members", hh.members.map((x, j) => (j === i ? m : x)));
  const nextId = (p: string, n: number) => `${p}${n + 1}`;

  return (
    <div className="screen">
      <p className="blurb">
        All your family's health and life policies on one page: when each renews, what you pay,
        where two policies overlap, who is not covered, and what a likely hospital bill would
        still leave you to pay. Upload or paste your own schedules: nothing is fetched from any
        account, and nothing is stored.
      </p>
      <div className="banner warn">This lists your own policies. It is not a recommendation by a
        licensed adviser, and it does not rank or recommend any policy.</div>
      {error && <div className="error" role="alert">{error}</div>}
      {note && <div className="banner warn">{note}</div>}
      <button id="portfolio-example" onClick={() => getExample().then((ex) => {
        setReq(ex.request); setNote(ex.synthetic_note); setResult(null);
      }).catch(fail)}>Load the synthetic example household</button>

      <div className="card"><p className="sub">Your household</p>
        <table><thead><tr><th>Name</th><th>Age</th><th>Sex</th><th>Relation</th>
          <th>Income (₹ a year, optional)</th><th>Dependant</th><th></th></tr></thead>
          <tbody>{hh.members.map((m, i) => (
            <tr key={i}>
              <td><input value={m.name ?? ""} onChange={(e) => setMember(i, { ...m, name: e.target.value })} /></td>
              <td><input inputMode="numeric" value={m.age} onChange={(e) => setMember(i, { ...m, age: Number(e.target.value) })} /></td>
              <td><select value={m.sex ?? ""} onChange={(e) => setMember(i, { ...m, sex: (e.target.value || null) as Member["sex"] })}>
                <option value="">not said</option><option value="male">male</option><option value="female">female</option></select></td>
              <td><input value={m.relation ?? ""} onChange={(e) => setMember(i, { ...m, relation: e.target.value })} /></td>
              <td><input inputMode="decimal" value={m.annual_income ?? ""}
                         onChange={(e) => setMember(i, { ...m, annual_income: num(e.target.value) ?? null })} /></td>
              <td><input type="checkbox" checked={!!m.dependant}
                         onChange={(e) => setMember(i, { ...m, dependant: e.target.checked })} /></td>
              <td><button onClick={() => setHh("members", hh.members.filter((_, j) => j !== i))}>Remove</button></td>
            </tr>))}</tbody></table>
        <button onClick={() => setHh("members", [...hh.members, { age: 30 }])}>Add a member</button>
        <div className="field-grid">
          <label className="field">Hospital price level (× the CGHS rate; blank: 1×, 2× and 3× are shown)
            <input inputMode="decimal" value={hh.price_level ?? ""} onChange={(e) => setHh("price_level", num(e.target.value))} /></label>
          <label className="field">Room rate at your hospital (₹ a day; blank: ₹5,000 assumed)
            <input inputMode="decimal" value={hh.room_rate ?? ""} onChange={(e) => setHh("room_rate", num(e.target.value))} /></label>
          <label className="field">Planning a child
            <select value={hh.plans_child === undefined ? "" : String(hh.plans_child)}
                    onChange={(e) => setHh("plans_child", e.target.value === "" ? undefined : e.target.value === "true")}>
              <option value="">not said</option><option value="true">yes</option><option value="false">no</option></select></label>
          <label className="field">Years of income life cover should replace (your own assumption; no default)
            <input id="portfolio-multiple" inputMode="decimal" value={hh.life_multiple ?? ""}
                   onChange={(e) => setHh("life_multiple", num(e.target.value))} /></label>
        </div>
      </div>

      {req.health.map((h, i) => (
        <HealthCard key={h.id} h={h} members={hh.members}
                    set={(x) => setReq({ ...req, health: req.health.map((y, j) => (j === i ? x : y)) })}
                    remove={() => setReq({ ...req, health: req.health.filter((_, j) => j !== i) })} />))}
      {req.life.map((p, i) => (
        <LifeCard key={p.id} p={p} members={hh.members}
                  set={(x) => setReq({ ...req, life: req.life.map((y, j) => (j === i ? x : y)) })}
                  remove={() => setReq({ ...req, life: req.life.filter((_, j) => j !== i) })} />))}
      <button onClick={() => setReq({ ...req, health: [...req.health,
        { id: nextId("H", req.health.length), covers: [] }] })}>Add a health policy</button>{" "}
      <button onClick={() => setReq({ ...req, life: [...req.life,
        { id: nextId("L", req.life.length), life_assured: null }] })}>Add a life policy</button>{" "}
      <button id="portfolio-check" className="run" onClick={() => checkPortfolio(req).then((r) => {
        setResult(r); setError(null);
      }).catch(fail)}>Check my policies</button>

      {result && <Results r={result} />}
    </div>
  );
}
