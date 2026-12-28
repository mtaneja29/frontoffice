import type { ModelReport as Report, RangeCheck } from "../api/types";
import { useJson } from "../api/useJson";
import { CalibrationChart } from "../components/CalibrationChart";
import { EventValues } from "../components/EventValues";
import { FinalResults } from "../components/FinalResults";
import { ModelScores } from "../components/ModelScores";
import { Terms } from "../components/Terms";
import { TestAtAGlance } from "../components/TestAtAGlance";
import { TradeEstimates } from "../components/TradeEstimates";
import { formatCount, formatSeason, formatSeasons } from "../format";
import { usePageTitle } from "../usePageTitle";
import { rangeInWords, rankInWords, startInWords } from "../verdicts";
import "./model-report.css";

function ValidationResults({ report }: { report: Report }) {
  const { validation } = report;
  const nextSeason = formatSeason(report.calibration_season);
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>How was the model chosen?</h2>
        <p className="section-intro">Each step used different seasons, so that no model was marked on games it had seen.</p>
        <dl className="split-seasons">
          <div>
            <dt>Training, {formatSeasons(report.train.seasons)}</dt>
            <dd>The models learned from these games.</dd>
          </div>
          <div>
            <dt>Validation, {formatSeason(validation.season)}</dt>
            <dd>
              They were compared on this season, and the best log loss won. {rankInWords(validation.models)}
            </dd>
          </div>
          <div>
            <dt>Calibration, {nextSeason}</dt>
            <dd>This season set how a gap between two teams, in points, becomes a chance of winning.</dd>
          </div>
          <div>
            <dt>Final test, {formatSeasons(report.final_test.seasons)}</dt>
            <dd>Used once, at the end.</dd>
          </div>
        </dl>
        <p className="section-intro">
          The validation season was used to choose, so a good score on it is a little flattering.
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
          {formatCount(report.calibration_games)} from {nextSeason}, which played no part in the choice. Statistics:
          NBA.com.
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
        This check is called calibration. When the model gives teams a 70% chance, they should win about 70 times in
        100. Each dot is a group of games with similar chances. On the dashed line, home teams won as often as the
        model said. Below it, they won less often.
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
        <h2>Do the simulated seasons land in the right place?</h2>
        <p className="section-intro">
          The rest of a season is played out thousands of times with random luck, which is called a Monte Carlo
          simulation. The wins range is where at least 80% of those seasons ended. The range should hold a team's real
          total as often as the model expects.
        </p>
        <p className="section-intro">
          We checked every team from two dates, because the audited trades fall between them.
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
      <Terms />
      <TradeEstimates report={report} />
      <EventValues report={report} />
      <Calibration report={report} />
      <RangeResults report={report} />
      <ValidationResults report={report} />
    </>
  );
}

export function ModelReport() {
  const report = useJson<Report>("model_report.json");
  usePageTitle("Model report");
  return (
    <>
      <div className={report.status === "ready" ? "stage stage-with-chart results-stage model-stage" : "stage model-stage"}>
        <div className="stage-top">
          <h1>Model report</h1>
          <p className="finding">
            Our model rates each player from box scores, using what each event was worth in past games. It adds up the
            players expected to play, and turns the gap between two teams into a chance of winning. This page shows
            where that works and where it does not.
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
