/** A3 — "Terms to watch": pick a policy from the library, see its flags. */
import { useState } from "react";
import { searchLibrary, type LibraryHit } from "../mypolicy/api";
import { TermsPanel } from "./TermsPanel";

const EXAMPLE: LibraryHit = { doc_id: "a8c45d23cf55f1c0", uin: "SHAHLGP21267V022021",
                              insurer: "star_health", product_name: "Star Net Plus" };

export function TermsScreen() {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<LibraryHit[]>([]);
  const [policy, setPolicy] = useState<LibraryHit | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function search() {
    try { setHits(await searchLibrary(query)); setError(null); }
    catch (e) { setError(String((e as Error).message ?? e)); }
  }

  return (
    <div className="cols">
      <div className="card">
        <h2>Terms to watch</h2>
        <p className="sub">Pick a policy by name, insurer or UIN. You will see which of its terms
          are worse than most policies we have parsed, which clauses can be read against you,
          and what happens when such terms reach the Insurance Ombudsman.</p>
        <div className="scenarios">
          <input type="text" value={query} placeholder="e.g. Star Net Plus or SHAHLGP21267V022021"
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
        {error && <div className="error">{error}</div>}
      </div>
      {policy && <TermsPanel docId={policy.doc_id} />}
    </div>
  );
}
