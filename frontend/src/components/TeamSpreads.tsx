import type { ScenarioKind, WhatIfTeam } from "../api/types";
import { SeasonSpread } from "../charts/SeasonSpread";
import { SCENARIOS } from "../scenarios";
import { versionOf, winsAxis } from "../teamChanges";

interface Props {
  teams: WhatIfTeam[];
  /** The version drawn as bars, over the outline of no trade. */
  kind: ScenarioKind;
}

/** Each team's simulated wins with and without the trade, on the same scale so that the two can be compared. */
export function TeamSpreads({ teams, kind }: Props) {
  const spreads = teams.flatMap((team) => {
    const before = versionOf(team, "no_trade");
    const after = versionOf(team, kind);
    return before && after ? [{ team, before, after, axis: winsAxis([team]) }] : [];
  });
  const widest = Math.max(...spreads.map(({ axis }) => axis.max - axis.min));
  const tallest = Math.max(
    ...spreads.flatMap(({ before, after }) => [...before.win_totals, ...after.win_totals].map((total) => total.share)),
  );
  return (
    <div className="team-spreads">
      {spreads.map(({ team, before, after, axis }) => {
        // The narrower chart gets empty wins on both sides, so that one win is as wide in both.
        const min = axis.min - Math.floor((widest - (axis.max - axis.min)) / 2);
        return (
          <div key={team.abbreviation} className="team-spread">
            {/* Not a heading, because the panels further down have one for each team. */}
            <p className="team-name">{team.name}</p>
            <SeasonSpread
              before={{ ...SCENARIOS.no_trade, meanWins: before.mean_wins, totals: before.win_totals }}
              after={{ ...SCENARIOS[kind], meanWins: after.mean_wins, totals: after.win_totals }}
              min={min}
              max={min + widest}
              tallest={tallest}
              description={`Spread of final wins for the ${team.name}. No trade: ${before.mean_wins} wins on average. ${SCENARIOS[kind].label}: ${after.mean_wins} wins on average.`}
            />
          </div>
        );
      })}
    </div>
  );
}
