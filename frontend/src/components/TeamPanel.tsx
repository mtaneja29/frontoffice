import type { ReactNode } from "react";
import type { WhatIfTeam } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { Histogram } from "../charts/Histogram";
import { formatDate, formatPercent, formatSigned } from "../format";
import { SCENARIOS } from "../scenarios";
import "./team-panel.css";

interface Props {
  team: WhatIfTeam;
  snapshotDate: string;
  /** Both teams share one wins axis, so their charts can be compared. */
  axis: { min: number; max: number };
  /** Left out for a trade that never happened. */
  realWins?: number;
  /** Shown under the tables, above the charts. */
  children?: ReactNode;
}

function VersionName({ label, color }: { label: string; color: string }) {
  return (
    <th scope="row" className="scenario-name">
      <span className="swatch" style={{ background: color }} />
      {label}
    </th>
  );
}

export function TeamPanel({ team, snapshotDate, axis, realWins, children }: Props) {
  const rows = team.scenarios.map((scenario) => ({
    ...SCENARIOS[scenario.kind],
    value: scenario.mean_wins,
    low: scenario.low_wins,
    high: scenario.high_wins,
  }));
  const spoken = rows.map((row) => `${row.label}: ${row.value} wins on average, range ${row.low} to ${row.high}`);
  const marker = realWins === undefined ? undefined : { label: `Really won ${realWins}`, value: realWins };
  return (
    <section className="panel team-panel" aria-labelledby={`team-${team.abbreviation}`}>
      <header className="panel-header">
        <h2 id={`team-${team.abbreviation}`}>{team.name}</h2>
        <p>
          <span className="number">{team.wins_before}</span> wins at the trade,{" "}
          <span className="number">{team.games_left}</span> games left
        </p>
      </header>

      <div className="team-numbers">
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Version</th>
                <th scope="col" className="numeric">
                  Wins
                </th>
                <th scope="col" className="numeric">
                  Range
                </th>
                <th scope="col" className="numeric">
                  Playoffs
                </th>
                <th scope="col" className="numeric">
                  Title
                </th>
              </tr>
            </thead>
            <tbody>
              {team.scenarios.map((scenario) => (
                <tr key={scenario.kind}>
                  <VersionName {...SCENARIOS[scenario.kind]} />
                  <td className="numeric">{scenario.mean_wins.toFixed(1)}</td>
                  <td className="numeric">
                    {scenario.low_wins}–{scenario.high_wins}
                  </td>
                  <td className="numeric">{formatPercent(scenario.playoff_chance)}</td>
                  <td className="numeric">{formatPercent(scenario.title_chance)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Against no trade</th>
                <th scope="col" className="numeric">
                  Wins
                </th>
                <th scope="col" className="numeric">
                  Points
                </th>
                <th scope="col" className="numeric">
                  Ratings range
                </th>
              </tr>
            </thead>
            <tbody>
              {team.scenarios
                .filter((scenario) => scenario.kind !== "no_trade")
                .map((scenario) => (
                  <tr key={scenario.kind}>
                    <VersionName {...SCENARIOS[scenario.kind]} />
                    <td className="numeric">{formatSigned(scenario.wins_change)}</td>
                    <td className="numeric">{formatSigned(scenario.points_change, 2)}</td>
                    <td className="numeric interval">
                      {formatSigned(scenario.points_change_low, 2)} to {formatSigned(scenario.points_change_high, 2)}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        <p className="source">Points are per game. The 90% ratings range is for points.</p>
        {children}
      </div>

      <figure>
        <figcaption>Average final wins and range</figcaption>
        <DotInterval
          rows={rows}
          {...axis}
          marker={marker}
          description={`${[...spoken, ...(marker ? [marker.label] : [])].join(". ")}.`}
        />
      </figure>
      <div>
        <figure>
          <figcaption>How often each win total came up, in % of seasons</figcaption>
          <Histogram
            name={team.name}
            series={team.scenarios.map((scenario) => ({
              ...SCENARIOS[scenario.kind],
              bars: scenario.win_totals.map((total) => ({ value: total.wins, share: total.share })),
            }))}
            {...axis}
            description={`Spread of simulated win totals. ${spoken.join(". ")}.`}
          />
        </figure>
        <p className="source">Rosters as of {formatDate(snapshotDate)}. Statistics: NBA.com.</p>
      </div>
    </section>
  );
}
