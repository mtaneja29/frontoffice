import type { WhatIfTeam } from "../api/types";
import { LineupTable } from "./LineupTable";

export function Lineups({ teams, snapshotDate }: { teams: WhatIfTeam[]; snapshotDate: string }) {
  return (
    <section>
      <div className="side-by-side">
        <h2>Who plays in each version</h2>
        <p className="section-intro">
          Projected minutes a game, allowing for how often each player appears. Everyone's usual minutes are scaled to
          fit the 240 a team has. Rating is points per 48 minutes above an average minute in the league. It is learned
          from box scores, so it says little about defence.
        </p>
      </div>
      <div className="lineups">
        {teams.map((team) => (
          <LineupTable key={team.abbreviation} team={team} snapshotDate={snapshotDate} />
        ))}
      </div>
    </section>
  );
}
