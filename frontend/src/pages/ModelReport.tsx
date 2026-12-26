import type { ModelReport as Report, RangeCheck } from "../api/types";
import { useJson } from "../api/useJson";
import { CalibrationChart } from "../components/CalibrationChart";
import { EventValues } from "../components/EventValues";
import { FinalResults } from "../components/FinalResults";
import { ModelScores } from "../components/ModelScores";
import { TradeEstimates } from "../components/TradeEstimates";
import { formatCount, formatSeason, formatSeasons } from "../format";
import { usePageTitle } from "../usePageTitle";
import { rangeInWords, rankInWords, startInWords } from "../verdicts";

function HowToRead() {
  return (
    <section className="reading-notes">
      <h2>How to read the scores</h2>
      <ul>
        <li>
          Log loss judges the chances a model gives, and punishes confident mistakes most. Lower is better. Calling
          every game 50-50 scores 0.6931.
        </li>
        <li>Winner picked is how often the team given the better chance won.</li>
        <li>Elo rates teams from past results only. It does not know who is on a team, so it cannot judge a trade.</li>
        <li>Game Score is a published formula that adds up a player's box score.</li>
        <li>Boosted trees (XGBoost) combine many small decision rules, using the same inputs as our model.</li>
        <li>Home team only gives every home team the same chance.</li>
      </ul>
    </section>
  );
}

function ValidationResults({ report }: { report: Report }) {
  const { validation } = report;
  const nextSeason = formatSeason(report.calibration_season);
  return (
    <section>
      <h2>Results while choosing the model</h2>
      <p className="section-intro">
        The models learned from {formatSeasons(report.train.seasons)} and were compared on{" "}
        {formatSeason(validation.season)}. {rankInWords(validation.models)} That season was used to choose between
        them, so a good score here is a little flattering.
      </p>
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
    <section>
      <h2>Do its chances match what happened?</h2>
      <p className="section-intro">
        Games are grouped by the chance our model gave the home team. A dot on the dashed line means those home teams
        won as often as the model said. Below the line, they won less often.
      </p>
      <div className="team-panels">
        {final_test && (
          <CalibrationChart
            title="Final test"
            groups={final_test.calibration_table}
            period={formatSeasons(final_test.seasons)}
          />
        )}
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
      <td className="numeric">{(check.share * 100).toFixed(0)}%</td>
      <td className="numeric">{(check.expected_share * 100).toFixed(0)}%</td>
    </tr>
  ));
}

function RangeResults({ report }: { report: Report }) {
  const development = report.development_range_check;
  const final = report.final_test?.range_check;
  const newest = final ?? development;
  return (
    <section>
      <h2>Does the wins range hold?</h2>
      <p className="section-intro">
        The rest of each season was simulated for every team from two dates, because the audited trades fall between
        them. The range should hold a team's real total as often as the model expects.
      </p>
      <ul className="rules">
        {newest.map((check) => (
          <li key={check.days_from_deadline}>
            {startInWords(check)}: {rangeInWords(check)}
          </li>
        ))}
      </ul>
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
            {final && <RangeRows label="Final test" checks={final} />}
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
      <HowToRead />
      <ValidationResults report={report} />
      <Calibration report={report} />
      <RangeResults report={report} />
      <TradeEstimates report={report} />
      <EventValues report={report} />
    </>
  );
}

export function ModelReport() {
  const report = useJson<Report>("model_report.json");
  usePageTitle("Model report");
  return (
    <>
      <div className="page-title">
        <h1>Model report</h1>
        <p className="finding">
          Our model rates each player from box scores, using what each event was worth in past games. It adds up the
          players expected to play, and turns the gap between two teams into a chance of winning.
        </p>
      </div>
      {report.status === "loading" && <p>Loading the results</p>}
      {report.status === "failed" && <p>The results did not load. Check your connection and reload the page.</p>}
      {report.status === "ready" && <ReportSections report={report.content} />}
    </>
  );
}
