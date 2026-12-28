import type { Audit, ScenarioKind, TeamAudit } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { formatDate } from "../../format";
import { SCENARIOS } from "../../scenarios";
import { versionOf } from "../../teamChanges";

function VersionRow({ kind, meaning, teams }: { kind: ScenarioKind; meaning: string; teams: TeamAudit[] }) {
  const { label, color } = SCENARIOS[kind];
  return (
    <tr>
      <th scope="row">
        <span className="swatch" style={{ background: color }} />
        <strong>{label}</strong>
        <span className="cell-detail">{meaning}</span>
      </th>
      {teams.map((team) => (
        <td key={team.abbreviation} className="numeric">
          {versionOf(team, kind)?.mean_wins.toFixed(1) ?? "None"}
        </td>
      ))}
    </tr>
  );
}

function VersionTable({ audit }: { audit: Audit }) {
  const { teams } = audit;
  return (
    <div className="table-scroll versions">
      <table>
        <caption>The James Harden trade, average final wins</caption>
        <thead>
          <tr>
            <th scope="col">Version</th>
            {teams.map((team) => (
              <th key={team.abbreviation} scope="col" className="numeric team-heading">
                {team.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <VersionRow kind="no_trade" meaning="Both teams keep their players." teams={teams} />
          <VersionRow
            kind="actual"
            meaning="Harden goes to Cleveland and Darius Garland to the Clippers. Draft picks are not counted."
            teams={teams}
          />
          <VersionRow
            kind="alternative"
            meaning="A different trade for each team: the best our search found under its rules."
            teams={teams}
          />
        </tbody>
      </table>
      <p className="source">
        Each trade page also shows the range that at least 80% of the simulated seasons fell in, and the chances of
        making the playoffs and winning the title.
      </p>
      <p className="source">Rosters as of {formatDate(audit.trade_date)}. Statistics: NBA.com.</p>
    </div>
  );
}

export function ThreeVersions({ audit }: { audit: Loaded<Audit> }) {
  return (
    <section className="landing-section text-and-table">
      <h2>One season, three versions</h2>
      <div className="landing-text">
        <p>
          Each winter the NBA has a trade deadline, the last day teams can swap players that season. Afterwards we see
          how the season went, but never how it would have gone without a trade.
        </p>
        <p>
          FrontOffice estimates that. It takes both teams as they were on the morning of the trade, then simulates the
          rest of the season in three versions.
        </p>
      </div>
      {/* Holds the space, so that nothing moves when the results arrive. */}
      {audit.status === "loading" && <div className="versions-space" />}
      {audit.status === "ready" && <VersionTable audit={audit.content} />}
    </section>
  );
}
