/** A1 — "Ask about a policy": a question in English or Hindi, answered with the clause. */
import { useState } from "react";
import { searchLibrary, type LibraryHit } from "../mypolicy/api";
import { ask, scenario, type AskReply } from "./api";

const EXAMPLE: LibraryHit = { doc_id: "c7129fd19a356f30", uin: null, insurer: "care_health",
                              product_name: "Care Heart" };
const SAMPLES = ["What is the room rent limit?", "What are the waiting periods?",
                 "प्रतीक्षा अवधि कितनी है?", "What does co-payment mean?",
                 "Does it cover space travel?"];

export function AskScreen() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<LibraryHit[]>([]);
  const [policy, setPolicy] = useState<LibraryHit | null>(null);
  const [question, setQuestion] = useState("");
  const [lang, setLang] = useState("auto");
  const [reply, setReply] = useState<AskReply | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scn, setScn] = useState({ procedure_cost: "200000", sum_insured: "500000",
                                   days: "4", room_rate: "8000" });

  async function search() {
    try { setHits(await searchLibrary(query)); setError(null); }
    catch (e) { setError(String((e as Error).message ?? e)); }
  }

  async function run(q: string) {
    if (!policy || !q.trim()) return;
    setBusy(true); setError(null);
    try { setReply(await ask(policy.doc_id, q, lang)); }
    catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  async function runScenario() {
    if (!policy) return;
    setBusy(true); setError(null);
    try {
      setReply(await scenario(policy.doc_id, {
        procedure_cost: Number(scn.procedure_cost), sum_insured: Number(scn.sum_insured),
        days: Number(scn.days), room_rate: scn.room_rate ? Number(scn.room_rate) : undefined }));
    } catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  const a = reply?.answer;
  return (
    <div className="cols">
      <div className="card">
        <h2>Ask about a policy</h2>
        <p className="sub">Pick a policy, then ask in English or Hindi. Every answer shows the
          clause it comes from. If the policy does not say, you are told so.</p>
        <div className="scenarios">
          <input type="text" value={query} placeholder="Policy name, insurer or UIN"
                 onChange={(e) => setQuery(e.target.value)}
                 onKeyDown={(e) => { if (e.key === "Enter") void search(); }} />
          <button className="scn" onClick={search}>Search</button>
          <button className="scn" onClick={() => setPolicy(EXAMPLE)}>Use the worked example</button>
        </div>
        {hits.length > 0 && (
          <ul className="wf">{hits.map((h) => (
            <li key={h.doc_id}><button className="scn" onClick={() => { setPolicy(h); setHits([]); }}>
              {h.product_name} · {(h.insurer ?? "").replace(/_/g, " ")} {h.uin ? `· ${h.uin}` : ""}
            </button></li>))}</ul>)}
        {policy && (<>
          <p><b>{policy.product_name}</b> {policy.uin ? `· ${policy.uin}` : ""}</p>
          <div className="scenarios">
            <input type="text" value={question} placeholder="Type a question"
                   onChange={(e) => setQuestion(e.target.value)}
                   onKeyDown={(e) => { if (e.key === "Enter") void run(question); }} />
            <select value={lang} onChange={(e) => setLang(e.target.value)}>
              <option value="auto">Reply in the question's language</option>
              <option value="en">English</option><option value="hi">हिन्दी</option>
            </select>
            <button className="scn" disabled={busy} onClick={() => run(question)}>Ask</button>
          </div>
          <div className="scenarios">{SAMPLES.map((s) => (
            <button key={s} className="scn" onClick={() => { setQuestion(s); void run(s); }}>{s}</button>
          ))}</div>
          <h3>What would I pay?</h3>
          <p className="sub">Your sum insured is on your policy schedule; the wording does not state it.</p>
          <div className="scenarios">
            {(["procedure_cost", "sum_insured", "days", "room_rate"] as const).map((k) => (
              <label key={k}>{k.replace("_", " ")}{" "}
                <input type="number" value={scn[k]}
                       onChange={(e) => setScn({ ...scn, [k]: e.target.value })} /></label>))}
            <button className="scn" disabled={busy} onClick={runScenario}>Work it out</button>
          </div>
        </>)}
        {error && <div className="error">{error}</div>}
      </div>
      {a && reply && (
        <div className="card">
          <h3>Answer</h3>
          <p lang={a.lang}>{a.text}</p>
          {a.abstained && <p className="sub">Nothing in this policy's text matched the question.</p>}
          <p className="sub">
            {a.source === "template" ? "Answer built from the policy's parsed fields (no AI model)." :
              "Phrased by an AI model from the tools' results."}{" "}
            Fact check: {a.lock.passed ? "every figure came from the policy or the engine" :
              `failed (${a.lock.violations.map((v) => v.raw).join(", ")})`}.
          </p>
          {reply.result && reply.result.options[0] && (
            <ul className="wf">{reply.result.options[0].steps.map((s, i) => (
              <li key={i}>{s.label}: ₹{s.amount.toLocaleString("en-IN")}
                {s.clause_id ? ` (clause ${s.clause_id})` : ""} — {s.because}</li>))}</ul>)}
          {a.citations.length > 0 && (<>
            <h4>From the policy</h4>
            <ul className="wf">{a.citations.map((c, i) => (
              <li key={i}><b>{c.source ?? c.product_name}</b>
                {c.section ? `, section ${c.section}` : ""}, page {c.page}
                <blockquote>{c.quote}</blockquote></li>))}</ul></>)}
          {a.clauses.length > 0 && (<>
            <h4>Clauses that mention this</h4>
            <ul className="wf">{a.clauses.map((c) => (
              <li key={c.clause_id}>{c.section ? `Section ${c.section}, ` : ""}page {c.page}
                <blockquote>{c.text}</blockquote></li>))}</ul></>)}
          <p className="sub">{reply.disclaimer}</p>
        </div>)}
    </div>
  );
}
