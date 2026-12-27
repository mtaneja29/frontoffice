import type { FinalTest, ModelName, ModelReport } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { formatCount, formatPercent } from "../../format";

function AccuracyRow({ test, name, label }: { test: FinalTest; name: ModelName; label: string }) {
  const model = test.models.find((one) => one.name === name);
  if (!model) return null;
  return (
    <tr className={name === "ridge" ? "our-model" : undefined}>
      <th scope="row">{label}</th>
      <td className="numeric">{formatPercent(model.accuracy)}</td>
    </tr>
  );
}

function TestResults({ test }: { test: FinalTest }) {
  return (
    <div>
      <table>
        <caption>How often each was right</caption>
        <tbody>
          <tr>
            <th scope="colgroup" colSpan={2} className="question">
              Who wins a game, {formatCount(test.games)} games
            </th>
          </tr>
          <AccuracyRow test={test} name="ridge" label="Our model" />
          <AccuracyRow test={test} name="elo" label="Elo" />
          <AccuracyRow test={test} name="home_team_only" label="Always picking the home team" />
        </tbody>
        <tbody>
          <tr>
            <th scope="colgroup" colSpan={2} className="question">
              Whether a team did better or worse after a trade, {test.trade_check.team_trades} cases
            </th>
          </tr>
          <tr className="our-model">
            <th scope="row">Our model</th>
            <td className="numeric">{formatPercent(test.trade_check.right_direction)}</td>
          </tr>
          <tr>
            <th scope="row">A coin toss, on average</th>
            <td className="numeric">50%</td>
          </tr>
        </tbody>
      </table>
      <p className="source">A case is one team in one trade.</p>
    </div>
  );
}

export function HowFarToTrustIt({ report }: { report: Loaded<ModelReport> }) {
  // The final test is null until the test seasons have been used.
  const test = report.status === "ready" ? report.content.final_test : null;
  return (
    <section className="landing-section text-and-table">
      <div className="landing-text">
        <h2>How far to trust it</h2>
        <p>
          We froze the model, then tested it once on the next three seasons. It picks winners about as well as Elo, a
          standard rating that uses only past scores and does not know who is on a team.
        </p>
        <p>
          It failed at the harder question, what a trade changes. Read the trades as what this model estimates, not as
          what would have happened. It does not show that a front office was right or wrong.
        </p>
        <a href="#/model">Read the model report</a>
      </div>
      {report.status === "loading" && <div className="test-space" />}
      {test && <TestResults test={test} />}
    </section>
  );
}
