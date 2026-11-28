/** A1 — "Ask about a policy": a question in English or Hindi, answered with the clause. */
import { useEffect, useRef, useState } from "react";
import { getHealth } from "../../lib/api";
import { searchLibrary, type LibraryHit } from "../mypolicy/api";
import { ask, scenario, type AskReply } from "./api";
import { canRecord, MAX_SECONDS, play, Recorder, speak, transcribe } from "./voice";

/** The reply-language choice, as a speech-to-text language code. */
const STT_LANG: Record<string, string> = { auto: "unknown", en: "en-IN", hi: "hi-IN" };

const EXAMPLE: LibraryHit = { doc_id: "c7129fd19a356f30", uin: null, insurer: "care_health",
                              product_name: "Care Heart" };
/** The "What would I pay?" fields, in English and Hindi. */
const SCN_LABELS: Record<"bill_total" | "sum_insured" | "days" | "room_rate", string> = {
  bill_total: "Total bill, room included (कुल बिल, कमरे समेत)",
  sum_insured: "Sum insured (बीमा राशि)",
  days: "Days in hospital (अस्पताल में दिन)",
  room_rate: "Room rent per day, optional (प्रति दिन कमरे का किराया, वैकल्पिक)",
};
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
  // The bill is the total, room included (owner decision, 28 Nov): the engine takes the
  // room (days x room rent) out of it and prices the rest as treatment.
  const [scn, setScn] = useState({ bill_total: "232000", sum_insured: "500000",
                                   days: "4", room_rate: "8000" });
  // Voice: on only when the server says so; otherwise the reason is shown.
  const [voiceOn, setVoiceOn] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const [listening, setListening] = useState(false);
  const recorder = useRef<Recorder | null>(null);

  useEffect(() => {
    getHealth().then((h) => {
      setVoiceOn(h.capabilities.voice && canRecord());
      if (!h.capabilities.voice) setVoiceNote(`Voice is off: ${h.capabilities.reason} Type your question.`);
      else if (!canRecord()) setVoiceNote("This browser cannot record audio here. Type your question.");
    }).catch(() => setVoiceNote("Voice is off: the server did not answer. Type your question."));
  }, []);

  async function toggleRecording() {
    if (!recorder.current) {
      try {
        const r = new Recorder();
        await r.start(() => void toggleRecording());
        recorder.current = r;
        setRecording(true);
        setVoiceNote(`Listening (up to ${MAX_SECONDS} s). Press Stop when done.`);
      } catch (e) {
        setVoiceNote(`The microphone could not be used (${String((e as Error).message ?? e)}). Type your question.`);
      }
      return;
    }
    const r = recorder.current;
    recorder.current = null;
    setRecording(false);
    const clip = await r.stop();
    if (clip.size === 0) { setVoiceNote("Nothing was recorded. Try again, or type."); return; }
    setVoiceNote("Working out what you said...");
    try {
      const t = await transcribe(clip, STT_LANG[lang] ?? "unknown");
      if (!t.available) { setVoiceNote(t.reason); return; }
      setVoiceNote(`Heard: "${t.text}". If that is wrong, edit the box and press Ask.`);
      setQuestion(t.text);
      void run(t.text);
    } catch (e) { setVoiceNote(String((e as Error).message ?? e)); }
  }

  async function listen(text: string, language: string) {
    setListening(true);
    try {
      const s = await speak(text, language);
      if (!s.available) { setVoiceNote(s.reason); return; }
      if (s.truncated) setVoiceNote("The answer is long, so only its first part is read aloud.");
      await play(s);
    } catch (e) { setVoiceNote(String((e as Error).message ?? e)); }
    finally { setListening(false); }
  }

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
        bill_total: Number(scn.bill_total), sum_insured: Number(scn.sum_insured),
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
            <button className="scn" disabled={!voiceOn || busy} aria-pressed={recording}
                    title={voiceOn ? "Ask by speaking (English or Hindi)" : voiceNote ?? "Voice is off"}
                    onClick={() => void toggleRecording()}>
              {recording ? "Stop" : "Speak"}</button>
          </div>
          {voiceNote && <p className="sub" role="status">{voiceNote}</p>}
          <div className="scenarios">{SAMPLES.map((s) => (
            <button key={s} className="scn" onClick={() => { setQuestion(s); void run(s); }}>{s}</button>
          ))}</div>
          <h3>What would I pay?</h3>
          <p className="sub">The bill is the total, room included: the room is the days times the
            room rent, the rest is treatment. Without a room rent, an assumed rate is used and
            named. Your sum insured is on your policy schedule; the wording does not state it.
            (बिल का मतलब कुल बिल है, कमरे समेत।)</p>
          <div className="scenarios">
            {(["bill_total", "sum_insured", "days", "room_rate"] as const).map((k) => (
              <label key={k}>{SCN_LABELS[k]}{" "}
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
          {voiceOn && (
            <button className="scn" disabled={listening} onClick={() => void listen(a.text, a.lang)}>
              {listening ? "Reading aloud..." : "Listen"}</button>)}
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
