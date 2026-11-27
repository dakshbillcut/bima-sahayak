/**
 * A1 — "Find a policy": a conversation (typed or spoken), the needs profile it
 * builds (shown and editable), and the fit report ordered by the user's
 * criterion. Decision support only: the notice is always on screen.
 */
import { useEffect, useRef, useState } from "react";
import { getHealth } from "../../lib/api";
import { canRecord, MAX_SECONDS, play, Recorder, speak, transcribe } from "../assistant/voice";
import { fit, turn, type FitReport, type PolicyFit, type Profile } from "./api";

const STT_LANG: Record<string, string> = { auto: "unknown", en: "en-IN", hi: "hi-IN" };
const CRITERIA: [string, string][] = [
  ["lowest_out_of_pocket", "Lowest out-of-pocket on my claims"],
  ["lowest_premium", "Lowest premium (where known)"],
  ["lowest_expected_out_of_pocket", "Lowest expected cost a year"],
];
const inr = (x: number | null | undefined) =>
  x === null || x === undefined ? "—" : `₹${Math.round(x).toLocaleString("en-IN")}`;

type Msg = { role: "user" | "assistant"; text: string; lang?: string; note?: string };
type Member = { age: number; sex: "male" | "female" | null; relation: string | null };

function val<T>(p: Profile, k: string): T | null {
  return (p[k]?.value ?? null) as T | null;
}

export function AdvisorScreen() {
  const [profile, setProfile] = useState<Profile>({});
  const [asking, setAsking] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([{ role: "assistant", text:
    "Tell me who the policy should cover and what sum insured you want, in English or Hindi. " +
    "For example: \"I am 34, my wife is 32, 10 lakh cover\"." }]);
  const [input, setInput] = useState("");
  const [lang, setLang] = useState("auto");
  const [useModel, setUseModel] = useState(false);
  const [llm, setLlm] = useState(false);
  const [report, setReport] = useState<FitReport | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [voiceOn, setVoiceOn] = useState(false);
  const [voiceNote, setVoiceNote] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);
  const recorder = useRef<Recorder | null>(null);

  useEffect(() => {
    getHealth().then((h) => {
      setLlm(h.capabilities.llm);
      setVoiceOn(h.capabilities.voice && canRecord());
      if (!h.capabilities.voice) setVoiceNote(`Voice is off: ${h.capabilities.reason} Type instead.`);
    }).catch(() => setVoiceNote("Voice is off: the server did not answer."));
  }, []);

  async function send(text: string) {
    if (!text.trim()) return;
    setBusy(true); setError(null);
    const history = msgs.slice(1).map((m) => ({ role: m.role, text: m.text }));
    setMsgs((m) => [...m, { role: "user", text }]);
    setInput("");
    try {
      const t = await turn({ message: text, profile, asking, lang, use_model: useModel, history });
      setProfile(t.profile);
      setAsking(t.next_question);
      const note = t.reply.source === "model" ? "phrased by an AI model; every figure checked"
        : t.reply.fell_back ? `template answer (${t.reply.fallback_reason})`
        : "template answer, no AI model";
      setMsgs((m) => [...m, { role: "assistant", text: t.reply.text, lang: t.reply.lang,
                              note: t.understood.length ? `${note}. Read: ${t.understood.join("; ")}` : note }]);
      if (t.fit) setReport(await fit(t.profile));
    } catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  async function toggleRecording() {
    if (!recorder.current) {
      try {
        const r = new Recorder();
        await r.start(() => void toggleRecording());
        recorder.current = r; setRecording(true);
        setVoiceNote(`Listening (up to ${MAX_SECONDS} s). Press Stop when done.`);
      } catch (e) { setVoiceNote(`The microphone could not be used (${String((e as Error).message ?? e)}).`); }
      return;
    }
    const r = recorder.current; recorder.current = null; setRecording(false);
    const clip = await r.stop();
    if (clip.size === 0) { setVoiceNote("Nothing was recorded."); return; }
    try {
      const t = await transcribe(clip, STT_LANG[lang] ?? "unknown");
      if (!t.available) { setVoiceNote(t.reason); return; }
      setVoiceNote(`Heard: "${t.text}". If that is wrong, edit the profile or type again.`);
      void send(t.text);
    } catch (e) { setVoiceNote(String((e as Error).message ?? e)); }
  }

  async function listen(text: string, language: string) {
    try {
      const s = await speak(text, language);
      if (!s.available) { setVoiceNote(s.reason); return; }
      await play(s);
    } catch (e) { setVoiceNote(String((e as Error).message ?? e)); }
  }

  /** An edit on screen: the slot is now "you told us". */
  function edit(slot: string, value: unknown) {
    setProfile((p) => ({ ...p, [slot]: { value, source: value === null ? "not_provided" : "user",
                                          note: null } }));
  }
  const members = val<Member[]>(profile, "members") ?? [];

  async function refresh() {
    setBusy(true); setError(null);
    try { setReport(await fit(profile)); } catch (e) { setError(String((e as Error).message ?? e)); }
    finally { setBusy(false); }
  }

  const src = (k: string) => {
    const s = profile[k];
    if (!s || s.source === "not_provided") return "not provided";
    return s.source === "chat" ? "from what you said: check it" : s.source === "assumed" ? "skipped: default used" : "you told us";
  };

  return (
    <div className="cols">
      <div className="card">
        <h2>Find a policy</h2>
        <p className="banner">This compares policies on your answers. It is not a recommendation by
          a licensed adviser. We take no commission and link only to insurers' own pages.</p>
        <ul className="wf">{msgs.map((m, i) => (
          <li key={i}><b>{m.role === "user" ? "You" : "Bima Sahayak"}:</b>{" "}
            <span lang={m.lang}>{m.text}</span>
            {m.role === "assistant" && voiceOn && i > 0 && (
              <button className="scn" onClick={() => void listen(m.text, m.lang ?? "en")}>Listen</button>)}
            {m.note && <div className="sub">{m.note}</div>}</li>))}</ul>
        <div className="scenarios">
          <input type="text" value={input} placeholder="Type, or press Speak"
                 onChange={(e) => setInput(e.target.value)}
                 onKeyDown={(e) => { if (e.key === "Enter") void send(input); }} />
          <button className="scn" disabled={busy} onClick={() => void send(input)}>Send</button>
          <button className="scn" disabled={!voiceOn || busy} aria-pressed={recording}
                  onClick={() => void toggleRecording()}>{recording ? "Stop" : "Speak"}</button>
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            <option value="auto">Reply in my language</option>
            <option value="en">English</option><option value="hi">हिन्दी</option>
          </select>
          <label title={llm ? "" : "No model is reachable; templates are used"}>
            <input type="checkbox" checked={useModel} disabled={!llm}
                   onChange={(e) => setUseModel(e.target.checked)} /> AI model phrasing</label>
        </div>
        {voiceNote && <p className="sub" role="status">{voiceNote}</p>}

        <h3>Your profile</h3>
        <p className="sub">What we use. Edit anything; each value says where it came from.</p>
        <table><tbody>
          {members.map((m, i) => (
            <tr key={i}><td>{m.relation ?? `member ${i + 1}`}</td>
              <td><input type="number" value={m.age} min={0} max={120} onChange={(e) =>
                edit("members", members.map((x, j) => j === i ? { ...x, age: Number(e.target.value) } : x))} /></td>
              <td><select value={m.sex ?? ""} onChange={(e) => edit("members", members.map((x, j) =>
                j === i ? { ...x, sex: (e.target.value || null) as Member["sex"] } : x))}>
                <option value="">sex not given</option><option value="female">female</option>
                <option value="male">male</option></select></td>
              <td><button className="scn" onClick={() => edit("members", members.filter((_, j) => j !== i))}>Remove</button></td>
            </tr>))}
          <tr><td colSpan={3} className="sub">members: {src("members")}</td>
            <td><button className="scn" onClick={() => edit("members", [...members, { age: 30, sex: null, relation: null }])}>Add member</button></td></tr>
          <tr><td>Sum insured (₹)</td><td colSpan={2}><input type="number" value={val<number>(profile, "sum_insured") ?? ""}
            onChange={(e) => edit("sum_insured", e.target.value ? Number(e.target.value) : null)} /></td>
            <td className="sub">{src("sum_insured")}</td></tr>
          <tr><td>Room per day (₹)</td><td colSpan={2}><input type="number" value={val<number>(profile, "room_rate") ?? ""}
            placeholder="5,000 assumed" onChange={(e) => edit("room_rate", e.target.value ? Number(e.target.value) : null)} /></td>
            <td className="sub">{src("room_rate")}</td></tr>
          <tr><td>Price level (× CGHS)</td><td colSpan={2}><input type="number" step="0.5" value={val<number>(profile, "price_level") ?? ""}
            placeholder="1, 2 and 3 shown" onChange={(e) => edit("price_level", e.target.value ? Number(e.target.value) : null)} /></td>
            <td className="sub">{src("price_level")}</td></tr>
          <tr><td>Planning a child</td><td colSpan={2}><input type="checkbox" checked={!!val<boolean>(profile, "plans_child")}
            onChange={(e) => edit("plans_child", e.target.checked)} />{" "}
            <input type="date" value={val<string>(profile, "planned_delivery") ?? ""}
                   onChange={(e) => edit("planned_delivery", e.target.value || null)} /></td>
            <td className="sub">{src("plans_child")}</td></tr>
          <tr><td>Needs restoration</td><td colSpan={2}><input type="checkbox" checked={!!val<boolean>(profile, "requires_restoration")}
            onChange={(e) => edit("requires_restoration", e.target.checked)} /></td>
            <td className="sub">{src("requires_restoration")}</td></tr>
          <tr><td>Order by</td><td colSpan={2}><select value={val<string>(profile, "criterion") ?? "lowest_out_of_pocket"}
            onChange={(e) => edit("criterion", e.target.value)}>
            {CRITERIA.map(([k, label]) => <option key={k} value={k}>{label}</option>)}</select></td>
            <td className="sub">{src("criterion")}</td></tr>
        </tbody></table>
        <button className="scn" disabled={busy} onClick={() => void refresh()}>Update the report</button>
        {error && <div className="error">{error}</div>}
      </div>
      {report && <Report r={report} />}
    </div>
  );
}

function Report({ r }: { r: FitReport }) {
  if (!r.ready) return (<div className="card"><p>Still needed: {r.missing.join(", ")}.</p>
    <p className="sub">{r.notice}</p></div>);
  const c = r.counts ?? {};
  return (
    <div className="card">
      <h3>Policies in your order: {r.criterion_label}</h3>
      <p className="banner">{r.notice}</p>
      <p>{c.listed} of {c.candidates} standalone hospitalisation policies are listed;{" "}
        {c.not_eligible} are left out because a condition you asked about is not met.{" "}
        {c.eligible === 0 && "None is confirmed eligible: some conditions are not stated in the policies as we parsed them."}</p>
      <ul className="sub">{(r.assumptions ?? []).map((a, i) => <li key={i}>{a}</li>)}</ul>
      <h4>Your basket of likely claims</h4>
      <p className="sub">{r.basket?.price_note}</p>
      <ul className="wf">{r.basket?.claims.map((b, i) => (
        <li key={i}>{b.name} (member {b.member_index + 1}): bill {inr(b.bill)} — CGHS “{b.citation.row}”,
          page {b.citation.page}, NABH rate {inr(b.citation.rate)}</li>))}</ul>
      {r.basket?.notes.map((n, i) => <p key={i} className="sub">{n}</p>)}
      {(r.sensitivity?.variants.length ?? 0) > 0 && (<>
        <h4>Does the order change?</h4>
        <ul className="sub">{r.sensitivity!.variants.map((v, i) => (
          <li key={i}>At {v.price_level}× CGHS and a {inr(v.room_rate_per_day)} room:{" "}
            {v.positions_changed ? `${v.positions_changed} positions change` : "same order"}</li>))}</ul></>)}
      <ol className="wf">{r.policies?.map((p) => <PolicyCard key={p.doc_id} p={p} />)}</ol>
      {(r.not_eligible?.length ?? 0) > 0 && (<details><summary>Not eligible ({r.not_eligible!.length})</summary>
        <ul className="sub">{r.not_eligible!.map((p) => (
          <li key={p.doc_id}>{p.product}: {p.eligibility.conditions.filter((x) => x.status === "not_met")
            .map((x) => x.detail).join("; ")}</li>))}</ul></details>)}
    </div>
  );
}

function PolicyCard({ p }: { p: PolicyFit }) {
  const notStated = p.eligibility.conditions.filter((c) => c.status === "not_stated");
  return (
    <li>
      <b>{p.position}. {p.product}</b> · {p.insurer.replace(/_/g, " ")} {p.uin ? `· ${p.uin}` : ""}
      <div>You would pay {inr(p.total_you_pay)} on a basket billed at {inr(p.total_bill)};
        expected about {inr(p.expected_you_pay_per_year)} a year. Premium:{" "}
        {p.premium.known ? `${inr(p.premium.amount)} (${p.premium.source})` : "not available"}.</div>
      <div className="sub">Eligibility: {p.eligibility.status === "eligible" ? "every condition met" :
        `not confirmed — ${notStated.map((c) => c.condition).join(", ")}: not stated in the policy as we parsed it, confirm on the insurer's page`}.
        Never checked: {p.eligibility.never_checked.join(", ")}.</div>
      <details><summary>Claims, terms to watch, waiting periods</summary>
        <ul>{p.claims.map((c, i) => (
          <li key={i}>{c.name} (member {c.member_index + 1}): bill {inr(c.bill)}, policy pays {inr(c.policy_pays)},
            you pay {inr(c.you_pay)}{c.repudiated ? ` — not covered: ${c.grounds.join("; ")}` : ""}
            <ul>{c.steps.map((s, j) => (<li key={j} className="sub">{s.label}: {inr(s.amount)}
              {s.clause_id ? ` (clause ${s.clause_id}${s.page ? `, page ${s.page}` : ""})` : ""}</li>))}</ul></li>))}</ul>
        {p.terms_to_watch.length > 0 && (<><b>Terms to watch</b><ul>{p.terms_to_watch.map((t, i) => (
          <li key={i}>{t.reason}{t.page ? ` (page ${t.page})` : ""}</li>))}</ul></>)}
        <p>Pre-existing disease waiting period: {p.ped_waiting_period.months
          ? `${p.ped_waiting_period.months} months, ends ${p.ped_waiting_period.ends}` : p.ped_waiting_period.note}</p>
        {p.porting && !p.porting.same_policy && (<p>Porting from your current policy:{" "}
          {p.porting.window ? `apply between ${p.porting.window.opens} and ${p.porting.window.closes}. ` : ""}
          {(p.porting.waiting_periods ?? []).map((w) => `${w.kind}: ${w.remaining_months} of ${w.new_policy_months} months left`).join("; ")}</p>)}
        {p.scorecard.available && (<p className="sub">Insurer ({p.scorecard.entity}, not ranked):{" "}
          {(p.scorecard.published ?? []).map((x) => `${x.definition}: ${x.display} (${x.period})`).join("; ") || "no published figure on file"}.
          {" "}{p.scorecard.warning}</p>)}
      </details>
      {p.tradeoff && (<div className="sub">Against the next ({p.tradeoff.next_product}):{" "}
        {p.tradeoff.tied_on_criterion ? "tied on your criterion; the two are in name order" :
          `${inr(Math.abs(p.tradeoff.difference_you_pay))} ${p.tradeoff.difference_you_pay <= 0 ? "less" : "more"} out of pocket`}
        {p.tradeoff.driven_by ? `, mostly from ${p.tradeoff.driven_by.claim}` : ""}.</div>)}
    </li>
  );
}
