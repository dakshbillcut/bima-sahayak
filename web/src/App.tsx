import { useEffect, useState } from "react";
import { AdjudicateScreen } from "./features/adjudicate/AdjudicateScreen";
import { getHealth, type Health } from "./lib/api";

/**
 * The shell: header, offline banner, and whichever feature screen is active.
 * Track B's screens register here (see TASKS.md NEEDS-A).
 */
export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [failed, setFailed] = useState<string | null>(null);

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setFailed(String(e)));
  }, []);

  const offline = health ? health.capabilities.mode === "offline" : true;

  return (
    <div className="wrap">
      <header>
        <div className="kicker">
          Deterministic claim adjudication · Indian health insurance
        </div>
        <h1>Bima Sahayak</h1>
        <p className="dek">
          Why a ₹2,61,000 hospital bill becomes a ₹1,48,275 settlement — every
          rupee attributed to the clause that removed it.
        </p>
        {failed && (
          <div className="banner stop">
            Cannot reach the backend. Start it with
            <code> python prototype/app.py</code>, or run
            <code> npm run dev:fixtures</code> to work against recorded data.
          </div>
        )}
        {health && (
          <div className={offline ? "banner warn" : "banner ok"}>
            <b>{offline ? "Offline mode" : "Online"}</b>
            {" — explanations are "}
            {health.capabilities.explanations === "template"
              ? "written from templates"
              : "written by a model"}
            {health.capabilities.reason && ` · ${health.capabilities.reason}`}
            {health.models.missing.length > 0 && (
              <> · trained models not loaded ({health.models.missing.join(", ")}),
                which affects nothing on this screen: the engine and the gate are
                deterministic code.</>
            )}
          </div>
        )}
      </header>

      <AdjudicateScreen offline={offline} />

      <footer>
        Engine <code>bima.engine.claims.adjudicate</code> · Gate{" "}
        <code>bima.eval.gate.gate</code> · every figure computed at request time.
      </footer>
    </div>
  );
}
