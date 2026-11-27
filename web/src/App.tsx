import { useEffect, useState } from "react";
import { AdjudicateScreen } from "./features/adjudicate/AdjudicateScreen";
import { EstimateScreen } from "./features/estimate/EstimateScreen";
import { PoliciesScreen } from "./features/policies/PoliciesScreen";
import { PortingScreen } from "./features/porting/PortingScreen";
import { ScorecardScreen } from "./features/scorecard/ScorecardScreen";
import { PreauthScreen } from "./features/preauth/PreauthScreen";
import { MyPolicyScreen } from "./features/mypolicy/MyPolicyScreen";
import { ClaimScreen } from "./features/claim/ClaimScreen";
import { AppealScreen } from "./features/appeal/AppealScreen";
import { TermsScreen } from "./features/terms/TermsScreen";
import { AskScreen } from "./features/assistant/AskScreen";
import { UlipScreen } from "./features/ulip/UlipScreen";
import { AdvisorScreen } from "./features/advisor/AdvisorScreen";
import { PortfolioScreen } from "./features/portfolio/PortfolioScreen";
import { getHealth, type Health } from "./lib/api";

/**
 * The shell: header, offline banner, navigation, and the active screen.
 *
 * Track B's screens register in SCREENS (see TASKS.md NEEDS-A); adding one is
 * a single line here plus its own folder under src/features/.
 */
const SCREENS = [
  { id: "mypolicy", label: "My policy", render: () => <MyPolicyScreen /> },
  { id: "portfolio", label: "My policies", render: () => <PortfolioScreen /> },
  { id: "myclaim", label: "My claim", render: () => <ClaimScreen /> },
  { id: "appeal", label: "Appeal", render: () => <AppealScreen /> },
  { id: "estimate", label: "Before admission", render: () => <EstimateScreen /> },
  { id: "preauth", label: "Pre-authorisation pack", render: () => <PreauthScreen /> },
  { id: "terms", label: "Terms to watch", render: () => <TermsScreen /> },
  { id: "advisor", label: "Find a policy", render: () => <AdvisorScreen /> },
  { id: "ask", label: "Ask about a policy", render: () => <AskScreen /> },
  { id: "ulip", label: "ULIP / endowment true cost", render: () => <UlipScreen /> },
  { id: "policies", label: "Policy scores", render: () => <PoliciesScreen /> },
  { id: "scorecard", label: "Insurer scorecard", render: () => <ScorecardScreen /> },
  { id: "porting", label: "Switching and porting", render: () => <PortingScreen /> },
  { id: "claim", label: "After the bill", render: (offline: boolean) =>
      <AdjudicateScreen offline={offline} /> },
] as const;

export function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [failed, setFailed] = useState<string | null>(null);
  const [screen, setScreen] = useState<string>(() => {
    // A bare #anchor is the only thing that survives into the artifact's
    // location.hash, so deep links use one token and nothing else.
    const h = window.location.hash.replace("#", "");
    return SCREENS.some((s) => s.id === h) ? h : "claim";
  });

  // "My claim" hands off to "Appeal" by setting the hash.
  useEffect(() => {
    const go = () => {
      const h = window.location.hash.replace("#", "");
      if (SCREENS.some((s) => s.id === h)) setScreen(h);
    };
    window.addEventListener("hashchange", go);
    return () => window.removeEventListener("hashchange", go);
  }, []);

  useEffect(() => {
    getHealth().then(setHealth).catch((e) => setFailed(String(e)));
  }, []);

  const offline = health ? health.capabilities.mode === "offline" : true;
  const active = SCREENS.find((s) => s.id === screen) ?? SCREENS[1];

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
                which changes nothing on these screens: the engine and the gate
                are deterministic code.</>
            )}
          </div>
        )}

        <nav className="nav">
          {SCREENS.map((s) => (
            <button key={s.id} className={s.id === screen ? "on" : ""}
                    aria-current={s.id === screen ? "page" : undefined}
                    onClick={() => { setScreen(s.id); window.location.hash = s.id; }}>
              {s.label}
            </button>
          ))}
        </nav>
      </header>

      {active.render(offline)}

      <footer>
        Engine <code>bima.engine.claims.adjudicate</code> · Gate{" "}
        <code>bima.eval.gate.gate</code> · every figure computed at request time.
      </footer>
    </div>
  );
}
