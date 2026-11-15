/**
 * A5 — the appeal writer.
 *
 * Two steps, in the order the Insurance Ombudsman Rules require: a written
 * complaint to the insurer's grievance cell first (rule 14(3)(a)), then, if
 * that fails, the Ombudsman. The screen shows three things side by side: the
 * letter (the user may edit its wording), the fact sheet every figure in it
 * comes from, and the eligibility result in plain words with its rules.
 *
 * The facts come from "My claim": nothing is typed twice. The letter is a
 * template unless a model was asked for and reachable; either way the fact
 * lock has checked it, and an edited letter is checked again on download.
 */
import { useEffect, useState } from "react";
import { inr } from "../../lib/api";
import { setClaimRequest, takeClaimRequest } from "../../lib/handoff";
import { EXAMPLE, readBill, readSettlement } from "../claim/api";
import {
  claimAppeal, download, exportLetter,
  type AppealResponse, type Eligibility, type Exported, type Suggestion,
} from "./api";

type Step = "grievance" | "ombudsman";

/** What each eligibility state means for the person, in plain words. */
const PLAIN: Record<Eligibility["status"], { tone: string; say: string }> = {
  eligible: { tone: "ok", say: "You can take this to the Insurance Ombudsman now." },
  eligible_capped: { tone: "warn", say:
    "You can complain to the Ombudsman, but the amount is above what the Ombudsman can award; the excess is not recoverable there." },
  representation_first: { tone: "warn", say:
    "First write to your insurer's grievance cell (step 1). The Ombudsman cannot take the complaint until you have." },
  not_yet: { tone: "warn", say:
    "Too early: the insurer still has time to reply. You can go to the Ombudsman from the date shown." },
  out_of_time: { tone: "stop", say:
    "The one-year limit for the Ombudsman has passed. Other routes (consumer forum, court) may still be open." },
  barred: { tone: "stop", say:
    "The Ombudsman cannot take this complaint, for the rule shown." },
};

const REPLIES = [
  ["none", "No reply yet"],
  ["rejected", "They rejected it"],
  ["partial", "They paid part of it"],
] as const;

async function exampleRequest(): Promise<Record<string, unknown>> {
  const bill = await readBill({ text: EXAMPLE.bill });
  const letter = await readSettlement({ text: EXAMPLE.letter });
  return {
    policy: { doc_id: EXAMPLE.doc_id }, personal: EXAMPLE.personal,
    bill: { lines: bill.lines, confirmed: true, admission_date: EXAMPLE.admission,
            discharge_date: EXAMPLE.discharge, diagnosis: EXAMPLE.diagnosis,
            member_age: EXAMPLE.age, room_rate_per_day: bill.room?.rate_per_day ?? null,
            room_days: bill.room?.days ?? null },
    settlement: { ...letter, confirmed: true },
    settlement_date: EXAMPLE.today,
  };
}

export function AppealScreen() {
  const [base, setBase] = useState<Record<string, unknown> | null>(() => takeClaimRequest());
  const [step, setStep] = useState<Step>("grievance");
  const [sent, setSent] = useState("");
  const [reply, setReply] = useState<(typeof REPLIES)[number][0]>("none");
  const [replied, setReplied] = useState("");
  const [result, setResult] = useState<AppealResponse | null>(null);
  const [text, setText] = useState("");
  const [file, setFile] = useState<Exported | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [cited, setCited] = useState<Suggestion[]>([]);

  function request(kind: Step): Record<string, unknown> | null {
    if (!base) return null;
    const req: Record<string, unknown> = { ...base, kind, precedents: cited };
    if (kind === "ombudsman") {
      if (sent) req.representation_sent = sent;
      req.insurer_reply = reply;
      if (replied && reply !== "none") req.reply_received = replied;
    }
    return req;
  }

  async function draft(kind: Step) {
    const req = request(kind);
    if (!req) return;
    setBusy(true);
    try {
      const r = await claimAppeal(req);
      setResult(r); setText(r.letter.text); setFile(null); setError(null);
    } catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  useEffect(() => { if (base) void draft(step); /* eslint-disable-line */ }, [base, step, cited]);

  function toggle(s: Suggestion) {
    setCited((c) => c.some((x) => x.case_no === s.case_no)
      ? c.filter((x) => x.case_no !== s.case_no) : [...c, s]);
  }

  async function save(format: "docx" | "pdf") {
    const req = request(step);
    if (!req || !result) return;
    const body: Record<string, unknown> = { ...req, format };
    if (text !== result.letter.text) body.edited_text = text;
    setBusy(true);
    try { const f = await exportLetter(body); setFile(f); download(f); setError(null); }
    catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  async function useExample() {
    setBusy(true);
    try { const r = await exampleRequest(); setClaimRequest(r); setBase(r); }
    catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  if (!base) {
    return (
      <div className="cols">
        <div className="card">
          <h2>Appeal a claim decision</h2>
          <p className="sub">
            Start in <b>My claim</b>: confirm your bill and the insurer's settlement
            letter. When a deduction is not supported by your policy, use
            <b> Write the appeal letter</b> there and the facts come here, checked.
          </p>
          <div className="scenarios">
            <button className="scn" onClick={useExample} disabled={busy}>
              Use the worked example
            </button>
          </div>
          {error && <div className="error">{error}</div>}
        </div>
      </div>
    );
  }

  const sheet = result?.fact_sheet;
  const elig = result?.eligibility;
  const plain = elig ? PLAIN[elig.status] : null;

  return (
    <>
    <div className="cols">
      <div className="card">
        <h2>Appeal a claim decision</h2>
        <div className="scenarios" role="tablist">
          <button className={`scn ${step === "grievance" ? "on" : ""}`}
                  onClick={() => setStep("grievance")}>
            1 · Complaint to your insurer
          </button>
          <button className={`scn ${step === "ombudsman" ? "on" : ""}`}
                  onClick={() => setStep("ombudsman")}>
            2 · Insurance Ombudsman
          </button>
        </div>
        <p className="blurb">
          The Ombudsman Rules require the written complaint to the insurer first.
          Send step 1, wait for the reply (or one month), then come back for step 2.
        </p>
        {step === "ombudsman" && (
          <div className="field-grid">
            <label className="field">Date you wrote to the insurer
              <input type="date" value={sent} onChange={(e) => setSent(e.target.value)} />
            </label>
            <label className="field">Their reply
              <select value={reply} onChange={(e) => setReply(e.target.value as typeof reply)}>
                {REPLIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </select>
            </label>
            {reply !== "none" && (
              <label className="field">Date of their reply
                <input type="date" value={replied} onChange={(e) => setReplied(e.target.value)} />
              </label>
            )}
            <div className="scenarios">
              <button className="scn" onClick={() => draft("ombudsman")} disabled={busy}>
                Check and draft
              </button>
            </div>
          </div>
        )}
        {error && <div className="error">{error}</div>}
      </div>
    </div>

      {result && sheet && elig && plain && (
        <div className="appeal-grid">
          <div className="card">
            <h3>The letter</h3>
            <p className="sub">
              {result.letter.source === "template"
                ? "Written from a template: every figure is filled in from the fact sheet."
                : result.letter.source === "model"
                  ? `Drafted by ${result.letter.model} and passed the fact check.`
                  : "A model's draft failed the fact check twice; the template was used instead."}
              {" "}You may change the wording. On download, an edited letter is checked
              against the fact sheet again.
            </p>
            <textarea className="letter" value={text} rows={30}
                      onChange={(e) => setText(e.target.value)}
                      aria-label="Letter text" />
            <div className="scenarios">
              <button className="scn" onClick={() => save("docx")} disabled={busy}>
                Download as Word
              </button>
              <button className="scn" onClick={() => save("pdf")} disabled={busy}>
                Download as PDF
              </button>
            </div>
            {file && file.violations.length > 0 && (
              <div className="note stop">
                <b>Your edit has figures the fact sheet does not support:</b>
                <ul>{file.violations.map((v, i) =>
                  <li key={i}>{v.raw}: {v.reason}</li>)}</ul>
              </div>
            )}
            {file && file.note && <div className="note">{file.note}</div>}
            <p className="sub">{result.letter.disclaimer}</p>
          </div>

          <div className="card">
            <h3>The facts in the letter</h3>
            <div className="headline">
              <div className="fig"><b>{inr(sheet.gross_billed)}</b><span>billed</span></div>
              <div className="fig pay"><b>{inr(sheet.engine_payable)}</b>
                <span>your policy pays (engine)</span></div>
              <div className="fig"><b>{inr(sheet.insurer_paid)}</b><span>insurer paid</span></div>
              <div className="fig cut"><b>{inr(sheet.disputed)}</b><span>shortfall</span></div>
            </div>
            <h3>Disputed: not supported by your policy</h3>
            <ul className="wf">
              {sheet.deductions_disputed.map((d, i) => (
                <li key={i}><div className="wfhead"><span>{d.label}</span>
                  <span className="amt">{inr(d.amount)}</span></div>
                  <p className="why">{d.because}</p></li>
              ))}
            </ul>
            <h3>Conceded: the policy supports these</h3>
            <ul className="wf">
              {sheet.deductions_supported.length === 0 && <li>None.</li>}
              {sheet.deductions_supported.map((d, i) => (
                <li key={i}><div className="wfhead"><span>{d.label}</span>
                  <span className="amt">{inr(d.amount)}</span></div>
                  {d.clause_id && <p className="why">Clause: <span className="clause">{d.clause_id}</span></p>}</li>
              ))}
            </ul>
            {sheet.notes.map((n, i) => <div key={i} className="note">{n}</div>)}
            {result.precedent_suggestions?.available && result.precedent_suggestions.awards.length > 0 && (
              <>
                <h3>Possibly comparable Ombudsman decisions</h3>
                <p className="sub">{result.precedent_suggestions.caution}</p>
                <ul className="wf">{result.precedent_suggestions.awards.map((a) => (
                  <li key={a.case_no}>
                    <label>
                      <input type="checkbox" checked={cited.some((x) => x.case_no === a.case_no)}
                             onChange={() => toggle(a)} />{" "}
                      Case {a.case_no}{a.centre ? `, ${a.centre}` : ""}{a.award_year ? `, ${a.award_year}` : ""}:
                      decided for the policyholder; grounds {a.denial_grounds.join(", ") || "not recorded"}.
                    </label>
                    <p className="why">Source: {a.source_doc}, page {a.source_page_start}.</p>
                  </li>))}</ul>
                <p className="sub">Found by: {result.precedent_suggestions.method}.</p>
              </>)}
          </div>

          <div className="card">
            <h3>Can this go to the Ombudsman?</h3>
            <div className={`banner ${plain.tone}`}><b>{plain.say}</b></div>
            <p className="sub">{elig.headline}</p>
            {elig.open_from && <p className="sub">Open from <b>{elig.open_from}</b>.</p>}
            {elig.filing_deadline && <p className="sub">File by <b>{elig.filing_deadline}</b>.</p>}
            <ul className="wf">
              {elig.findings.map((f, i) => (
                <li key={i}>
                  <div className="wfhead">
                    <span>{f.requirement}</span>
                    <span className="clause">rule {f.rule}</span>
                    <span>{f.passed === null ? "not yet known" : f.passed ? "met" : "not met"}</span>
                  </div>
                  <p className="why">{f.detail}</p>
                </li>
              ))}
            </ul>
            <p className="sub">
              Rules: {result.source_of_rules.instrument}, {result.source_of_rules.version}
              {" "}(retrieved {result.source_of_rules.retrieved}).{" "}
              <a href={result.source_of_rules.url} target="_blank" rel="noreferrer">Source</a>
            </p>
          </div>
        </div>
      )}
    </>
  );
}
