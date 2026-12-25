import type { TeamAudit } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { Histogram } from "../charts/Histogram";
import { formatDate, formatSigned } from "../format";
import { SCENARIOS } from "../scenarios";

interface Props {
  team: TeamAudit;
  snapshotDate: string;
  /** Both teams share one wins axis, so their charts can be compared. */
  axis: { min: number; max: number };
}

export function TeamPanel({ team, snapshotDate, axis }: Props) {
  const rows = team.scenarios.map((scenario) => ({
    ...SCENARIOS[scenario.kind],
    value: scenario.mean_wins,
    low: scenario.low_wins,
    high: scenario.high_wins,
  }));
  const spoken = rows.map((row) => `${row.label}: ${row.value} wins on average, range ${row.low} to ${row.high}`);
  return (
    <section className="panel" aria-labelledby={`team-${team.abbreviation}`}>
      <header className="panel-header">
        <h2 id={`team-${team.abbreviation}`}>{team.name}</h2>
        <p>
          <span className="number">{team.wins_before}</span> wins at the trade,{" "}
          <span className="number">{team.games_left}</span> games left
        </p>
      </header>

      <table>
        <thead>
          <tr>
            <th scope="col">Version</th>
            <th scope="col" className="numeric">
              Average wins
            </th>
            <th scope="col" className="numeric">
              Range
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row" className="scenario-name">
                <span className="swatch" style={{ background: row.color }} />
                {row.label}
              </th>
              <td className="numeric">{row.value.toFixed(1)}</td>
              <td className="numeric">
                {row.low} to {row.high}
              </td>
            </tr>
          ))}
          <tr className="change-row">
            <th scope="row">Difference</th>
            <td className="numeric">{formatSigned(team.change.mean_wins)}</td>
            <td />
          </tr>
        </tbody>
      </table>

      <figure>
        <figcaption>Average final wins and range</figcaption>
        <DotInterval
          rows={rows}
          {...axis}
          marker={{ label: `Really won ${team.real_wins}`, value: team.real_wins }}
          description={`${spoken.join(". ")}. Really won ${team.real_wins}.`}
        />
      </figure>
      <figure>
        <figcaption>How often each win total came up</figcaption>
        <Histogram
          series={team.scenarios.map((scenario) => ({
            ...SCENARIOS[scenario.kind],
            bars: scenario.win_totals.map((total) => ({ value: total.wins, share: total.share })),
          }))}
          {...axis}
          description={`Spread of simulated win totals. ${spoken.join(". ")}.`}
        />
      </figure>
      <p className="source">Rosters as of {formatDate(snapshotDate)}. Statistics: NBA.com.</p>
    </section>
  );
}
