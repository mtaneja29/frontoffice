import type { FinalTest, ModelName, ModelReport as Report, RangeCheck } from "../api/types";
import { useJson } from "../api/useJson";
import { ResultColumns } from "../charts/ResultColumns";
import { CalibrationChart } from "../components/CalibrationChart";
import { EventValues } from "../components/EventValues";
import { FinalResults } from "../components/FinalResults";
import { MODEL_LABELS, ModelScores } from "../components/ModelScores";
import { TradeEstimates } from "../components/TradeEstimates";
import { formatCount, formatSeason, formatSeasons } from "../format";
import { usePageTitle } from "../usePageTitle";
import { OUR_MODEL, rangeInWords, rankInWords, startInWords } from "../verdicts";
import "./model-report.css";

/** The models at the top of the page. The tables below have the others. */
const SHOWN_FIRST: ModelName[] = [OUR_MODEL, "elo", "home_team_only"];

function TestAtAGlance({ test }: { test: FinalTest }) {
  const { trade_check: trades } = test;
  const picks = SHOWN_FIRST.flatMap((name) => {
    const model = test.models.find((score) => score.name === name);
    return model ? [{ name: MODEL_LABELS[name], share: model.accuracy, isOurs: name === OUR_MODEL }] : [];
  });
  const spoken = picks.map(({ name, share }) => `${name} ${(share * 100).toFixed(0)}%`).join(", ");
  return (
    <ResultColumns
      groups={[
        {
          title: "Picked the winner",
          detail: `${formatCount(test.games)} games, ${formatSeasons(test.seasons)}`,
          columns: picks,
        },
        {
          title: "Got the direction right",
          detail: `${trades.team_trades} trade cases`,
          columns: [{ name: "Trade estimates", share: trades.right_direction, isOurs: true }],
        },
      ]}
      description={`Two tests on seasons kept back until the end. Winner picked, in ${formatCount(test.games)} games: ${spoken}. Direction of a trade's effect right, in ${trades.team_trades} cases: ${(trades.right_direction * 100).toFixed(0)}%. A coin toss would get 50%.`}
    />
  );
}

function ValidationResults({ report }: { report: Report }) {
  const { validation } = report;
  const nextSeason = formatSeason(report.calibration_season);
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>Results while choosing the model</h2>
        <p className="section-intro">
          The models learned from {formatSeasons(report.train.seasons)} and were compared on{" "}
          {formatSeason(validation.season)}. {rankInWords(validation.models)} That season was used to choose between
          them, so a good score here is a little flattering.
        </p>
      </div>
      <div className="table-scroll score-table">
        <ModelScores
          models={validation.models}
          lastHeading={`Log loss, ${nextSeason}`}
          lastCell={(model) => model.next_season_log_loss.toFixed(4)}
        />
        <p className="source">
          {formatCount(validation.games)} games from {formatSeason(validation.season)}, then{" "}
          {formatCount(report.calibration_games)} from {nextSeason}. Statistics: NBA.com.
        </p>
      </div>
    </section>
  );
}

function Calibration({ report }: { report: Report }) {
  const { validation, final_test } = report;
  return (
    <section className="model-section">
      <h2>Do its chances match what happened?</h2>
      <p className="section-intro">
        Games are grouped by the chance our model gave the home team. A dot on the dashed line means those home teams
        won as often as the model said. Below the line, they won less often.
      </p>
      <div className="team-panels calibration-panels">
        <CalibrationChart
          title="Final test"
          groups={final_test.calibration_table}
          period={formatSeasons(final_test.seasons)}
        />
        <CalibrationChart
          title="While choosing the model"
          groups={validation.calibration_table}
          period={formatSeason(validation.season)}
        />
      </div>
    </section>
  );
}

function RangeRows({ label, checks }: { label: string; checks: RangeCheck[] }) {
  return checks.map((check) => (
    <tr key={check.days_from_deadline}>
      <th scope="row">
        {startInWords(check)}{" "}
        <span className="position">
          {label}, {formatSeasons(check.seasons)}
        </span>
      </th>
      <td className="numeric">
        {check.inside} of {check.team_seasons}
      </td>
      <td className="numeric">{(check.share * 100).toFixed(1)}%</td>
      <td className="numeric">{(check.expected_share * 100).toFixed(1)}%</td>
    </tr>
  ));
}

function RangeResults({ report }: { report: Report }) {
  const development = report.development_range_check;
  const final = report.final_test.range_check;
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>Does the wins range hold?</h2>
        <p className="section-intro">
          The rest of each season was simulated for every team from two dates, because the audited trades fall between
          them. The range should hold a team's real total as often as the model expects.
        </p>
        <ul className="rules">
          {final.map((check) => (
            <li key={check.days_from_deadline}>
              {startInWords(check)}: {rangeInWords(check)}
            </li>
          ))}
        </ul>
      </div>
      <div className="table-scroll score-table">
        <table>
          <thead>
            <tr>
              <th scope="col">Simulated from</th>
              <th scope="col" className="numeric">
                Inside range
              </th>
              <th scope="col" className="numeric">
                Share
              </th>
              <th scope="col" className="numeric">
                Expected
              </th>
            </tr>
          </thead>
          <tbody>
            <RangeRows label="Final test" checks={final} />
            <RangeRows label="Before the final test" checks={development} />
          </tbody>
        </table>
        <p className="source">
          Teams in one season share the same games, so a few points either way can be luck. The win chances were set
          using {formatSeason(report.calibration_season)}, so that season is not a strict test. Statistics: NBA.com.
        </p>
      </div>
    </section>
  );
}

function ReportSections({ report }: { report: Report }) {
  return (
    <>
      <FinalResults test={report.final_test} />
      <TradeEstimates report={report} />
      <ValidationResults report={report} />
      <Calibration report={report} />
      <RangeResults report={report} />
      <EventValues report={report} />
    </>
  );
}

export function ModelReport() {
  const report = useJson<Report>("model_report.json");
  usePageTitle("Model report");
  return (
    <>
      <div className={report.status === "ready" ? "stage stage-with-chart model-stage" : "stage model-stage"}>
        <div className="stage-top">
          <h1>Model report</h1>
          <p className="finding">
            Our model rates each player from box scores, using what each event was worth in past games. It adds up the
            players expected to play, and turns the gap between two teams into a chance of winning.
          </p>
        </div>
        {report.status === "loading" && <p className="status">Loading the results</p>}
        {report.status === "failed" && (
          <p className="status">The results did not load. Check your connection and reload the page.</p>
        )}
        {report.status === "ready" && <TestAtAGlance test={report.content.final_test} />}
      </div>
      {report.status === "ready" && <ReportSections report={report.content} />}
    </>
  );
}
