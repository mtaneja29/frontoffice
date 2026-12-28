import type { CSSProperties } from "react";
import type { FinalTest, ModelName, ModelReport } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { formatCount, formatPercent } from "../../format";

interface Score {
  label: string;
  /** How often it was right, from 0 to 1. */
  share: number;
  isOurs?: boolean;
}

function accuracyOf(test: FinalTest, name: ModelName, label: string): Score[] {
  const model = test.models.find((one) => one.name === name);
  return model ? [{ label, share: model.accuracy, isOurs: name === "ridge" }] : [];
}

/** One question, with a column for each way of answering it. All columns share one scale. */
function ScoreColumns({ question, sample, scores }: { question: string; sample: string; scores: Score[] }) {
  return (
    <div className="score-columns">
      <h3>{question}</h3>
      <p className="source">How often each was right in {sample}</p>
      <ul>
        {scores.map(({ label, share, isOurs }) => (
          <li key={label} className={isOurs ? "our-score" : undefined} style={{ "--share": share } as CSSProperties}>
            <span>{label}</span> <span className="number">{formatPercent(share)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function TestResults({ test }: { test: FinalTest }) {
  const { team_trades, right_direction } = test.trade_check;
  return (
    <div className="test-results">
      <ScoreColumns
        question="Who wins a game"
        sample={`${formatCount(test.games)} games.`}
        scores={[
          ...accuracyOf(test, "ridge", "Our model"),
          ...accuracyOf(test, "elo", "Elo"),
          ...accuracyOf(test, "home_team_only", "Always picking the home team"),
        ]}
      />
      <ScoreColumns
        question="Whether a team did better or worse after a trade"
        sample={`${team_trades} cases. A case is one team in one trade.`}
        scores={[
          { label: "Our model", share: right_direction, isOurs: true },
          { label: "A coin toss, on average", share: 0.5 },
        ]}
      />
    </div>
  );
}

export function HowFarToTrustIt({ report }: { report: Loaded<ModelReport> }) {
  return (
    <section className="stage landing-section trust">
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
        <TestResults test={report.content.final_test} />
      ) : (
        <p className="test-space">{report.status === "failed" && "The test results did not load."}</p>
      )}
    </section>
  );
}
