import type { Audit, AuditList, League, ModelReport, SavedExample } from "../api/types";
import { useJson } from "../api/useJson";
import { REPO_URL, SiteFooter } from "../components/SiteFooter";
import { ThemeButton } from "../components/ThemeButton";
import { usePageTitle } from "../usePageTitle";
import { HowFarToTrustIt } from "./landing/HowFarToTrustIt";
import { HowItWorks } from "./landing/HowItWorks";
import { Opening } from "./landing/Opening";
import { ThreeVersions } from "./landing/ThreeVersions";
import { WhatYouCanDo } from "./landing/WhatYouCanDo";
import "./landing.css";

/** James Harden to Cleveland. */
const AUDIT_FILE = "audits/2025026.json";

function Closing() {
  return (
    <section className="landing-section text-and-table closing">
      <h2>A project by Mrigaj Taneja</h2>
      <div>
        <p>
          The model is written in Python with NumPy and fitted with scikit-learn, and the trade search uses OR-Tools.
          The site is React and TypeScript, and the Trade lab runs the same Python model in your browser.
        </p>
        <div className="ways-on">
          <a className="main-button" href="#/audits">
            Explore the trades
          </a>
          <a className="plain-button" href="#/lab">
            Build your own
          </a>
          <a className="plain-button" href="#/players">
            Compare players
          </a>
          <a href={REPO_URL}>See the code on GitHub</a>
        </div>
      </div>
    </section>
  );
}

/** The front door: explains the project before anyone meets the trades. It has no tabs, only a way in. */
export function Landing() {
  usePageTitle("NBA deadline trades, simulated");
  const audit = useJson<Audit>(AUDIT_FILE);
  const list = useJson<AuditList>("audits.json");
  const league = useJson<League>("league.json");
  const example = useJson<SavedExample>("lab_example.json");
  const report = useJson<ModelReport>("model_report.json");
  return (
    <div className="landing">
      <header className="site-header">
        <span className="wordmark">FrontOffice</span>
        <a className="repo-link" href={REPO_URL}>
          Code on GitHub
        </a>
        <ThemeButton />
      </header>
      <main tabIndex={-1}>
        <Opening audit={audit} />
        <ThreeVersions audit={audit} />
        <HowItWorks />
        <WhatYouCanDo list={list} league={league} example={example} />
        <HowFarToTrustIt report={report} />
        <Closing />
      </main>
      <SiteFooter />
    </div>
  );
}
