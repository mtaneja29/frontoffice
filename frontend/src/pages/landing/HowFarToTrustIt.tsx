import type { ModelReport } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { TestAtAGlance } from "../../components/TestAtAGlance";

export function HowFarToTrustIt({ report }: { report: Loaded<ModelReport> }) {
  return (
    <section className="stage stage-with-chart results-stage landing-section trust">
      <h2>How far to trust it</h2>
      <div className="trust-text">
        <p>
          We froze the model, then tested it once on the next three seasons. It picks winners about as well as Elo, a
          standard rating that uses only past scores and does not know who is on a team.
        </p>
        <div>
          <p>
            It failed at the harder question, what a trade changes. Read the trades as what this model estimates, not as
            what would have happened. It does not show that a front office was right or wrong.
          </p>
          <a href="#/model">Read the model report</a>
        </div>
      </div>
      {report.status === "ready" ? (
        <TestAtAGlance test={report.content.final_test} />
      ) : (
        <p className="test-space">{report.status === "failed" && "The test results did not load."}</p>
      )}
    </section>
  );
}
