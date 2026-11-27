/**
 * A4 — "My claim": from the hospital bill to what the policy should pay,
 * which of the insurer's deductions hold, and the claim form.
 *
 * What a redesign must keep:
 *
 * 1. **Confirmation is a real step.** Lines read from a bill, and deductions
 *    read from the insurer's letter, are drafts. The user checks and edits
 *    them and presses a button that says so; only then is anything computed.
 *    The API refuses unconfirmed input, so this cannot be skipped in the UI.
 * 2. A reconciliation mismatch is shown with its size and is never hidden.
 * 3. Deductions that belong to no one line (co-pay, deductible, sum insured)
 *    are listed under the table, not spread across its rows.
 * 4. The three verdicts keep their names: consistent with the policy, not
 *    supported by the policy, unclear. "Unclear" always shows the document
 *    that would settle it.
 * 5. The claim form shows its source and cautions, and marks every blank.
 *
 * No money is computed here.
 */
import { useState } from "react";
import { inr } from "../../lib/api";
import { setClaimRequest } from "../../lib/handoff";
import { searchLibrary, type LibraryHit } from "../mypolicy/api";
import {
  auditClaim,
  claimPack,
  EXAMPLE,
  EXAMPLE_ICU,
  fileToBase64,
  readBill,
  readSettlement,
  type Audit,
  type BillDraft,
  type BillLine,
  type InsurerDeduction,
  type Pack,
  type SettlementDraft,
  type Upload,
} from "./api";

const HEADS = ["room", "icu", "doctor", "ot", "investigation", "nursing",
  "pharmacy", "consumables", "implant", "procedure", "ambulance", "other"];

/** Which reader turned the bill into lines (``reading.reader``). */
const READERS: Record<string, string> = {
  text_rules: "the typed text, by rules",
  pdf_text_rules: "the PDF's text layer, by rules",
  vision_flashlite: "Gemini 2.5 Flash-Lite on the image (the default for photos and scans)",
  ocr_rules: "OCR on this computer, then rules (the offline fallback)",
};

const VERDICT: Record<string, { label: string; chip: string }> = {
  consistent: { label: "consistent with the policy", chip: "ok" },
  not_supported: { label: "not supported by the policy", chip: "stop" },
  unclear: { label: "unclear", chip: "" },
};

const PERSONAL: [string, string, string][] = [
  ["sum_insured", "Sum insured", "₹"],
  ["cumulative_bonus", "Cumulative bonus", "₹; 0 if none"],
  ["deductible", "Deductible", "₹; 0 if none"],
  ["co_pay_pct", "Co-pay on your schedule", "%; 0 if none"],
  ["claims_paid_this_year", "Claims already paid this year", "₹; 0 if none"],
];

export function ClaimScreen() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<LibraryHit[]>([]);
  const [policy, setPolicy] = useState<{ doc_id: string; label: string } | null>(null);
  const [personal, setPersonal] = useState<Record<string, string>>({});
  const [since, setSince] = useState("");
  const [policyNo, setPolicyNo] = useState("");

  const [billText, setBillText] = useState("");
  const [billFile, setBillFile] = useState<File | null>(null);
  const [localOnly, setLocalOnly] = useState(false);
  const [draft, setDraft] = useState<BillDraft | null>(null);
  const [lines, setLines] = useState<BillLine[]>([]);
  const [billOk, setBillOk] = useState(false);
  const [admission, setAdmission] = useState("");
  const [discharge, setDischarge] = useState("");
  const [diagnosis, setDiagnosis] = useState("");
  const [age, setAge] = useState<number | "">("");
  const [declared, setDeclared] = useState<"" | "yes" | "no">("");
  const [roomRate, setRoomRate] = useState<number | "">("");
  const [roomDays, setRoomDays] = useState<number | "">("");
  const [icuRate, setIcuRate] = useState<number | "">("");
  const [icuDays, setIcuDays] = useState<number | "">("");

  const [letterText, setLetterText] = useState("");
  const [letter, setLetter] = useState<SettlementDraft | null>(null);
  const [deductions, setDeductions] = useState<InsurerDeduction[]>([]);
  const [paid, setPaid] = useState<number | "">("");
  const [claimNo, setClaimNo] = useState("");
  const [letterOk, setLetterOk] = useState(false);

  const [names, setNames] = useState({ holder: "", patient: "", hospital: "" });
  const [audit, setAudit] = useState<Audit | null>(null);
  const [pack, setPack] = useState<Pack | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));

  function loadExample() {
    setPolicy({ doc_id: EXAMPLE.doc_id, label: EXAMPLE.policy_label });
    setPersonal(Object.fromEntries(PERSONAL.map(([k]) =>
      [k, String((EXAMPLE.personal as Record<string, unknown>)[k])])));
    setSince(EXAMPLE.personal.continuous_since);
    setPolicyNo(EXAMPLE.personal.policy_number);
    setBillText(EXAMPLE.bill); setBillFile(null);
    setLetterText(EXAMPLE.letter);
    setAdmission(EXAMPLE.admission); setDischarge(EXAMPLE.discharge);
    setDiagnosis(EXAMPLE.diagnosis); setAge(EXAMPLE.age); setDeclared("no");
    setDraft(null); setLines([]); setBillOk(false); setLetter(null);
    setDeductions([]); setLetterOk(false); setAudit(null); setPack(null); setError(null);
  }

  /** An ICU-only bill, no insurer letter: the ICU limit check. */
  function loadIcuExample() {
    setPolicy({ doc_id: EXAMPLE_ICU.doc_id, label: EXAMPLE_ICU.policy_label });
    setPersonal(Object.fromEntries(PERSONAL.map(([k]) =>
      [k, String((EXAMPLE_ICU.personal as Record<string, unknown>)[k] ?? "")])));
    setSince(EXAMPLE_ICU.personal.continuous_since); setPolicyNo("");
    setBillText(EXAMPLE_ICU.bill); setBillFile(null); setLetterText("");
    setAdmission(EXAMPLE_ICU.admission); setDischarge(EXAMPLE_ICU.discharge);
    setDiagnosis(EXAMPLE_ICU.diagnosis); setAge(EXAMPLE_ICU.age); setDeclared("no");
    setIcuRate(""); setIcuDays(""); setRoomRate(""); setRoomDays("");
    setDraft(null); setLines([]); setBillOk(false); setLetter(null);
    setDeductions([]); setLetterOk(false); setAudit(null); setPack(null); setError(null);
  }

  async function find() {
    try { setHits(await searchLibrary(query)); setError(null); } catch (e) { fail(e); }
  }

  async function upload(text: string, file: File | null): Promise<Upload> {
    if (file) return { file_base64: await fileToBase64(file) };
    return { text };
  }

  async function doReadBill() {
    try {
      const d = await readBill({ ...(await upload(billText, billFile)), local_only: localOnly });
      setDraft(d); setLines(d.lines); setBillOk(false); setAudit(null); setPack(null);
      if (d.room) { setRoomRate(d.room.rate_per_day); setRoomDays(d.room.days); }
      setError(null);
    } catch (e) { fail(e); }
  }

  async function doReadLetter() {
    try {
      const s = await readSettlement({ text: letterText });
      setLetter(s); setDeductions(s.deductions); setPaid(s.paid ?? "");
      setClaimNo(s.claim_number?.value ?? "");
      setLetterOk(false); setAudit(null); setError(null);
    } catch (e) { fail(e); }
  }

  function request(): Record<string, unknown> | null {
    if (!policy) { setError("Choose your policy first."); return null; }
    if (!billOk) { setError("Confirm the bill's lines first."); return null; }
    if (!admission || !discharge) { setError("Enter the admission and discharge dates."); return null; }
    // "No" means nothing declared applies here; otherwise leave it unsaid.
    const told: Record<string, unknown> = declared === "no" ? { declared_conditions: [] } : {};
    for (const [k] of PERSONAL) if ((personal[k] ?? "") !== "") told[k] = Number(personal[k]);
    if (since) told.continuous_since = since;
    if (policyNo) told.policy_number = policyNo;
    const req: Record<string, unknown> = {
      policy: { doc_id: policy.doc_id }, personal: told,
      bill: {
        lines, confirmed: true, admission_date: admission, discharge_date: discharge,
        diagnosis: diagnosis || "Hospitalisation",
        room_rate_per_day: roomRate === "" ? null : roomRate,
        room_days: roomDays === "" ? null : roomDays,
        icu_rate_per_day: icuRate === "" ? null : icuRate,
        icu_days: icuDays === "" ? null : icuDays,
        member_age: age === "" ? null : age,
        for_declared_condition: declared === "" ? null : declared === "yes",
      },
    };
    if (letter && letterOk) {
      req.settlement = { ...letter, deductions, paid: paid === "" ? null : paid,
                         claim_number: claimNo.trim() || null, confirmed: true };
    }
    return req;
  }

  async function run() {
    const req = request();
    if (!req) return;
    setBusy(true);
    try { setAudit(await auditClaim(req)); setPack(null); setError(null); }
    catch (e) { fail(e); } finally { setBusy(false); }
  }

  async function makePack() {
    const req = request();
    if (!req) return;
    try {
      const example = EXAMPLE.doc_id === policy?.doc_id && !names.holder && !names.patient;
      const who = example ? EXAMPLE.who : {
        policyholder: { name: names.holder }, patient: { name: names.patient },
        hospital: { name: names.hospital } };
      setPack(await claimPack({ ...req, who, documents_held: example ? EXAMPLE.held : [] }));
      setError(null);
    } catch (e) { fail(e); }
  }

  const editLine = (i: number, patch: Partial<BillLine>) => {
    setLines(lines.map((ln, j) => (j === i ? { ...ln, ...patch } : ln))); setBillOk(false);
  };
  const editDeduction = (i: number, patch: Partial<InsurerDeduction>) => {
    setDeductions(deductions.map((d, j) => (j === i ? { ...d, ...patch } : d))); setLetterOk(false);
  };

  const c = audit?.comparison ?? null;

  return (
    <div className="screen">
      <p className="blurb">
        After discharge: read your final bill, see what your policy should pay
        line by line, check each deduction your insurer made, and get the
        claim form filled from what is known.
        {" "}<button className="add" onClick={loadExample}>Load the worked example</button>
        {" "}<button className="add" onClick={loadIcuExample}>Load the ICU example</button>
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
                    <button onClick={() => { setPolicy({ doc_id: h.doc_id,
                      label: `${h.product_name} (${h.uin ?? "no UIN"})` }); setHits([]); }}>
                      <span>{h.product_name}</span><b>{h.uin ?? "no UIN read"}</b><i>{h.insurer}</i>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            {policy && <p className="sub">Using <b>{policy.label}</b>.</p>}
            {PERSONAL.map(([k, label, hint]) => (
              <label className="field" key={k}>
                <span>{label}<i>{hint}</i></span>
                <input type="number" value={personal[k] ?? ""}
                       onChange={(e) => setPersonal({ ...personal, [k]: e.target.value })} />
              </label>
            ))}
            <label className="field">
              <span>Continuous cover since</span>
              <input type="date" value={since} onChange={(e) => setSince(e.target.value)} />
            </label>
            <label className="field">
              <span>Policy number<i>for the claim form</i></span>
              <input type="text" value={policyNo} onChange={(e) => setPolicyNo(e.target.value)} />
            </label>
          </div>

          <div className="card">
            <h2>2 · The final hospital bill</h2>
            <p className="sub">Paste its text, or choose a PDF or a photo. It is read for this request only and not saved.</p>
            <textarea rows={7} value={billText} style={{ width: "100%" }}
                      onChange={(e) => { setBillText(e.target.value); setBillFile(null); setDraft(null); }} />
            <input type="file" accept=".pdf,image/*"
                   onChange={(e) => { setBillFile(e.target.files?.[0] ?? null); setDraft(null); }} />
            <label className="sub" style={{ display: "block" }}>
              <input type="checkbox" checked={localOnly}
                     onChange={(e) => { setLocalOnly(e.target.checked); setDraft(null); }} />
              {" "}Keep a photo or scan on this computer (slower and less accurate: it is then read
              by OCR here instead of being sent to Google's Gemini 2.5 Flash-Lite through OpenRouter)
            </label>
            <button className="add" onClick={doReadBill} disabled={!billText.trim() && !billFile}>
              Read the bill
            </button>
            {draft && (
              <>
                <div className={`note ${draft.reconciliation.status === "ok" ? "ok" : "stop"}`}>
                  {draft.reconciliation.message}
                </div>
                <p className="sub">
                  {draft.check} Read by: {READERS[draft.reading.reader] ?? draft.reading.method}.
                  {draft.reading.sent_outside &&
                    ` The image was sent to ${draft.reading.model} through OpenRouter to be read` +
                    ` (cost about US$${draft.reading.cost_usd.toFixed(5)}); nothing was saved.`}
                  {draft.reading.fallback_reason &&
                    ` The image model was not used: ${draft.reading.fallback_reason}.`}
                </p>
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Line</th><th>Head</th><th className="r">Amount ₹</th></tr></thead>
                    <tbody>
                      {lines.map((ln, i) => (
                        <tr key={i}>
                          <td><input type="text" value={ln.description}
                                     onChange={(e) => editLine(i, { description: e.target.value })} /></td>
                          <td><select value={ln.head} onChange={(e) => editLine(i, { head: e.target.value })}>
                            {HEADS.map((h) => <option key={h} value={h}>{h}</option>)}</select></td>
                          <td className="r"><input type="number" value={ln.amount}
                                     onChange={(e) => editLine(i, { amount: Number(e.target.value) })} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <label className="field"><span>Admitted</span>
                  <input type="date" value={admission} onChange={(e) => setAdmission(e.target.value)} /></label>
                <label className="field"><span>Discharged</span>
                  <input type="date" value={discharge} onChange={(e) => setDischarge(e.target.value)} /></label>
                <label className="field"><span>Diagnosis or procedure</span>
                  <input type="text" value={diagnosis} onChange={(e) => setDiagnosis(e.target.value)} /></label>
                <label className="field"><span>Room rate per day<i>₹; ward, not ICU</i></span>
                  <input type="number" value={roomRate}
                         onChange={(e) => setRoomRate(e.target.value === "" ? "" : Number(e.target.value))} /></label>
                <label className="field"><span>Days at that rate</span>
                  <input type="number" value={roomDays}
                         onChange={(e) => setRoomDays(e.target.value === "" ? "" : Number(e.target.value))} /></label>
                <label className="field"><span>ICU rate per day<i>₹; only if the ICU lines do not show it</i></span>
                  <input type="number" value={icuRate}
                         onChange={(e) => setIcuRate(e.target.value === "" ? "" : Number(e.target.value))} /></label>
                <label className="field"><span>Days in ICU</span>
                  <input type="number" value={icuDays}
                         onChange={(e) => setIcuDays(e.target.value === "" ? "" : Number(e.target.value))} /></label>
                <label className="field"><span>Age of the patient</span>
                  <input type="number" value={age}
                         onChange={(e) => setAge(e.target.value === "" ? "" : Number(e.target.value))} /></label>
                <label className="field"><span>For a condition you declared as pre-existing?</span>
                  <select value={declared} onChange={(e) => setDeclared(e.target.value as "" | "yes" | "no")}>
                    <option value="">not answered</option><option value="no">No</option>
                    <option value="yes">Yes</option></select></label>
                <button className="add" onClick={() => setBillOk(true)} disabled={billOk}>
                  {billOk ? "Bill confirmed" : "I have checked these lines against the bill"}
                </button>
              </>
            )}
          </div>

          <div className="card">
            <h2>3 · The insurer's settlement letter <i>(optional)</i></h2>
            <textarea rows={6} value={letterText} style={{ width: "100%" }}
                      onChange={(e) => { setLetterText(e.target.value); setLetter(null); setLetterOk(false); }} />
            <button className="add" onClick={doReadLetter} disabled={!letterText.trim()}>
              Read the letter
            </button>
            {letter && (
              <>
                <div className={`note ${letter.reconciliation.status === "ok" ? "ok" : "stop"}`}>
                  {letter.reconciliation.message}
                </div>
                {letter.repudiated && <div className="note stop">
                  The insurer rejected the whole claim: {letter.repudiation_text}</div>}
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Deduction</th><th className="r">Amount ₹</th></tr></thead>
                    <tbody>
                      {deductions.map((d, i) => (
                        <tr key={i}>
                          <td><input type="text" value={d.description}
                                     onChange={(e) => editDeduction(i, { description: e.target.value })} /></td>
                          <td className="r"><input type="number" value={d.amount}
                                     onChange={(e) => editDeduction(i, { amount: Number(e.target.value) })} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <label className="field"><span>Claim number<i>
                  {letter.claim_number?.status === "found" ? "read from the letter"
                    : letter.claim_number?.status === "ambiguous"
                      ? `more than one in the letter: ${letter.claim_number.candidates.join(" or ")}`
                      : "not found; type it if the letter has one"}</i></span>
                  <input type="text" value={claimNo} maxLength={40}
                         placeholder="not found"
                         onChange={(e) => { setClaimNo(e.target.value); setLetterOk(false); }} /></label>
                <label className="field"><span>Amount the insurer paid<i>₹</i></span>
                  <input type="number" value={paid}
                         onChange={(e) => { setPaid(e.target.value === "" ? "" : Number(e.target.value)); setLetterOk(false); }} /></label>
                <button className="add" onClick={() => setLetterOk(true)} disabled={letterOk}>
                  {letterOk ? "Letter confirmed" : "I have checked these against the letter"}
                </button>
              </>
            )}
          </div>

          <div className="card">
            <button className="add" onClick={run} disabled={busy || !billOk}>
              {busy ? "Working…" : "Check my claim"}
            </button>
            {!billOk && <p className="sub">Read and confirm the bill first.</p>}
          </div>
        </section>

        <section>
          {audit && (
            <>
              {audit.flags.map((f, i) => (
                <div key={i} className={`note ${f.severity === "stop" ? "stop" : f.severity === "warn" ? "warn" : ""}`}>
                  <b>{f.title}</b>{f.clause_id && <span className="clause">{f.clause_id}</span>}
                  <p>{f.detail}</p>
                </div>
              ))}
              {audit.grounds.map((g, i) => <div key={i} className="note stop"><b>Not covered:</b> {g}</div>)}

              <div className="headline">
                <div className="fig"><b>{inr(audit.bill.gross)}</b><span>the bill</span></div>
                <div className="fig pay"><b>{inr(audit.policy_should_pay)}</b>
                  <span>your policy should pay</span></div>
                {c && c.insurer_paid !== null && (
                  <div className="fig"><b>{inr(c.insurer_paid)}</b><span>the insurer paid</span></div>)}
                {c && c.amount_you_may_be_owed !== null && (
                  <div className="fig cut"><b>{inr(c.amount_you_may_be_owed)}</b>
                    <span>you may be owed
                      {c.owed_range && ` (checked range ${inr(c.owed_range.low)} – ${inr(c.owed_range.high)})`}
                    </span></div>)}
              </div>

              {c && (
                <div className="card">
                  <h2>The insurer's deductions, one by one</h2>
                  <p className="sub">{c.explanation}</p>
                  {c.repudiation && (
                    <div className="note stop">
                      <b>Rejection: {VERDICT[c.repudiation.verdict]?.label ?? c.repudiation.verdict}</b>
                      <p>{c.repudiation.why}</p>
                      {c.repudiation.needs_document && <p>Needs: {c.repudiation.needs_document}</p>}
                    </div>
                  )}
                  <div className="scroll">
                    <table className="bill">
                      <thead><tr><th>Insurer's deduction</th><th className="r">Deducted</th>
                        <th>Verdict</th><th className="r">Not supported</th><th>Why</th></tr></thead>
                      <tbody>
                        {c.items.map((it, i) => (
                          <tr key={i}>
                            <td>{it.description}{it.bill_line && <i> · bill line: {it.bill_line}</i>}</td>
                            <td className="r mono">{inr(it.amount)}</td>
                            <td><span className={`chip ${VERDICT[it.verdict].chip}`}>{VERDICT[it.verdict].label}</span></td>
                            <td className="r mono">{it.unsupported_amount > 0
                              ? <b className="bad">{inr(it.unsupported_amount)}</b> : "—"}</td>
                            <td>{it.why}
                              {it.clause_id && <span className="clause">{it.clause_id}{it.page ? `, p. ${it.page}` : ""}</span>}
                              {it.needs_document && <><br /><i>Would settle it: {it.needs_document}</i></>}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="sub">
                    Not supported, added up: {inr(c.not_supported_total)}. Unclear: {inr(c.unclear_total)}.
                    {" "}{c.letter_reconciliation.message}
                  </p>
                  {audit.regulatory_notes.map((n, i) => (
                    <div key={i} className="note">
                      <b>What the regulator has said about {n.about}</b>
                      <p>{n.text}</p>
                      <p>"{n.quote}" "{n.quote_icu}"</p>
                      <p>{n.document}, {n.reference}, {n.dated} (retrieved {n.retrieved}).{" "}
                        <a href={n.url} target="_blank" rel="noreferrer">Source</a></p>
                      <p><i>{n.status}</i></p>
                    </div>
                  ))}
                  {audit.offer_appeal && (
                    <div className="note stop">
                      <b>{audit.disputed_items.length} deduction(s) are not supported by your policy as parsed.</b>
                      <p>These go to the appeal letter as the disputed items:
                        {" "}{audit.disputed_items.map((d) => `${d.label} (${inr(d.amount)})`).join("; ")}.</p>
                      <button className="scn" onClick={() => {
                        const req = request();
                        if (req) { setClaimRequest(req); window.location.hash = "appeal"; }
                      }}>Write the appeal letter</button>
                    </div>
                  )}
                </div>
              )}

              <div className="card">
                <h2>Your bill, line by line</h2>
                <p className="sub">
                  Room: {audit.bill.room_rate_per_day !== null ? `${inr(audit.bill.room_rate_per_day)} a day` : "rate not known"}
                  {audit.bill.eligible_room_per_day !== null && `, against a limit of ${inr(audit.bill.eligible_room_per_day)}`}.
                  {audit.bill.stay !== "ward" && audit.bill.stay !== "none" && (
                    <> ICU: {audit.bill.icu_days ?? "?"} day(s) at{" "}
                      {audit.bill.icu_rate_per_day !== null ? `${inr(audit.bill.icu_rate_per_day)} a day` : "a rate not known"}
                      {audit.bill.eligible_icu_per_day !== null && `, against an ICU limit of ${inr(audit.bill.eligible_icu_per_day)}`}
                      {audit.bill.icu_checked ? " (checked)." : " (not checked: see the notes below)."}</>
                  )}
                </p>
                <div className="scroll">
                  <table className="bill">
                    <thead><tr><th>Line</th><th className="r">Billed</th><th className="r">Deducted</th>
                      <th className="r">Left</th><th>Why</th></tr></thead>
                    <tbody>
                      {audit.bill.lines.map((ln, i) => (
                        <tr key={i}>
                          <td>{ln.description} <i>{ln.head}</i></td>
                          <td className="r mono">{inr(ln.billed)}</td>
                          <td className="r mono">{ln.deducted > 0 ? <span className="bad">−{inr(ln.deducted)}</span> : "—"}</td>
                          <td className="r mono">{inr(ln.payable_before_claim_level)}</td>
                          <td>{ln.reasons.map((r, j) => (
                            <span key={j}>{r.label}{r.clause_id && <span className="clause">{r.clause_id}{r.page ? `, p. ${r.page}` : ""}</span>} </span>))}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {audit.claim_level.length > 0 && <h3>On the claim as a whole</h3>}
                {audit.claim_level.map((s, i) => (
                  <p key={i}><b>{s.label}</b> <span className="mono bad">−{inr(s.amount)}</span>
                    {s.clause_id && <span className="clause">{s.clause_id}{s.page ? `, p. ${s.page}` : ""}</span>}
                    <br />{s.because}</p>
                ))}
                {audit.notes.map((n, i) => <div key={i} className="note">{n}</div>)}
                {audit.assumptions.length > 0 && (
                  <div className="note stop">
                    <b>Not given, so assumed:</b>
                    {audit.assumptions.map((a) => (
                      <p key={a.field}>{a.question} Used: {a.assumed}. If instead {a.alternative},
                        the policy would pay {inr(a.policy_pays_alternative)} rather than {inr(a.policy_pays_assumed)}.</p>
                    ))}
                  </div>
                )}
                <div className="note">{audit.disclaimer}</div>
              </div>

              <div className="card">
                <h2>The claim form, checklist and cover letter</h2>
                <p className="sub">Names for the form (optional; anything left out stays blank on the form).</p>
                <label className="field"><span>Policyholder's name</span>
                  <input type="text" value={names.holder}
                         onChange={(e) => setNames({ ...names, holder: e.target.value })} /></label>
                <label className="field"><span>Patient's name</span>
                  <input type="text" value={names.patient}
                         onChange={(e) => setNames({ ...names, patient: e.target.value })} /></label>
                <label className="field"><span>Hospital's name</span>
                  <input type="text" value={names.hospital}
                         onChange={(e) => setNames({ ...names, hospital: e.target.value })} /></label>
                <button className="add" onClick={makePack}>Prepare my claim pack</button>
                {pack && (
                  <>
                    <p className="sub">
                      {pack.source.form}. {pack.source.document}, {pack.source.reference}, {pack.source.annexure}
                      {" "}(retrieved {pack.source.retrieved}). <a href={pack.source.url} target="_blank" rel="noreferrer">Source</a>
                    </p>
                    {pack.source.cautions.map((x, i) => <div key={i} className="note">{x}</div>)}
                    <p className="sub">{pack.filled_count} fields filled, {pack.blank_count} left for you. {pack.written_by}.</p>
                    <div className="scroll">
                      <table className="bill">
                        <thead><tr><th>Section</th><th>Field</th><th>Value</th><th>From</th></tr></thead>
                        <tbody>
                          {pack.form.map((f, i) => (
                            <tr key={i} className={f.blank ? "" : "best"}>
                              <td>{f.section}</td><td>{f.label}</td>
                              <td className="mono">{f.blank ? "________" : f.value}</td>
                              <td>{f.source}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <h3>Documents</h3>
                    <ul className="assumptions">
                      {pack.checklist.filter((x) => x.needed).map((x, i) => (
                        <li key={i}>{x.you_have_it ? "☑" : "☐"} {x.item} <i>({x.why})</i></li>
                      ))}
                    </ul>
                    <h3>Cover letter</h3>
                    <pre style={{ whiteSpace: "pre-wrap" }}>{pack.cover_letter}</pre>
                  </>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
