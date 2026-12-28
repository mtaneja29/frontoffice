import type { ModelReport, TradeCheck } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { formatSeasons } from "../format";
import { slopeInWords } from "../verdicts";

interface Group {
  label: string;
  check: TradeCheck;
  color: string;
}

function groupsOf(report: ModelReport): Group[] {
  const { training, later, all } = report.trade_check;
  return [
    { label: "Final test", check: report.final_test.trade_check, color: "var(--accent)" },
    { label: "Later seasons", check: later, color: "var(--blue)" },
    { label: "Training seasons", check: training, color: "var(--blue)" },
    { label: "Training and later", check: all, color: "var(--blue)" },
  ];
}

export function TradeEstimates({ report }: { report: ModelReport }) {
  const groups = groupsOf(report);
  const finalCheck = report.final_test.trade_check;
  // Both zero and the line at 1 are always on the chart.
  const min = Math.floor(Math.min(0, ...groups.map(({ check }) => check.low)));
  const max = Math.ceil(Math.max(2, ...groups.map(({ check }) => check.high)));
  const rows = groups.map(({ label, check, color }) => ({
    label,
    color,
    value: check.slope,
    low: check.low,
    high: check.high,
  }));
  const spoken = rows.map((row) => `${row.label}: ${row.value}, 90% range ${row.low} to ${row.high}`);
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>Can it tell what a trade changes?</h2>
        <p className="section-intro">
          This is the harder question. For each past trade, the model said how much better or worse each team would get.
          We compared that with what happened to the team's scoring margin: how many points a game it won or lost by.
        </p>
        <p className="section-intro">
          <strong>
            Final test, {formatSeasons(finalCheck.seasons)}.
          </strong>{" "}
          {slopeInWords(finalCheck)}
        </p>
        {finalCheck.low <= 0 && (
          <p className="section-intro">
            It had looked better in earlier seasons, but some of those were used to build the model. After seeing the
            final test we looked for reasons, such as injuries, later trades and teams losing on purpose, and none fully
            explains it. Wrong guesses about who would play are part of it, but even allowing for who really played,
            results still moved against the estimates. The test does not show that the estimates reliably point the
            wrong way, only that they had no value in these seasons.
          </p>
        )}
      </div>
      <div className="score-table report-block">
        <figure className="panel trade-chart">
          <figcaption>Slope: the real change for each point predicted, with its 90% range</figcaption>
          <DotInterval
            rows={rows}
            min={min}
            max={max}
            step={1}
            marker={{ label: "As predicted", value: 1 }}
            labelDecimals={2}
            description={`${spoken.join(". ")}. A value of 1 is as predicted.`}
          />
          <p>
            At 1, teams moved by as much as the model said, on average. At 0, its estimates said nothing. Below 0, teams
            moved the other way.
          </p>
        </figure>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Trades from</th>
                <th scope="col" className="numeric">
                  Cases
                </th>
                <th scope="col" className="numeric">
                  Right direction
                </th>
              </tr>
            </thead>
            <tbody>
              {groups.map(({ label, check }) => (
                <tr key={label}>
                  <th scope="row">
                    {label} <span className="position">{formatSeasons(check.seasons)}</span>
                  </th>
                  <td className="numeric">{check.team_trades}</td>
                  <td className="numeric">{(check.right_direction * 100).toFixed(0)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="source">
          A case is one team in one trade. Some teams traded more than once in a season, so cases overlap, and injuries
          and other trades also moved the results. The training seasons are the ones the model learned from.
          Statistics: NBA.com.
        </p>
      </div>
    </section>
  );
}
