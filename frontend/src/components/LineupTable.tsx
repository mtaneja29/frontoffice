import type { PlayerRow, ScenarioKind, WhatIfTeam } from "../api/types";
import { formatDate, formatSigned } from "../format";
import { SCENARIOS } from "../scenarios";

/** Players who would play less than this in every version are left out of the table. */
const SHOWN_MINUTES = 1;

interface Move {
  label: string;
  direction: "in" | "out";
}

/** Says whether a player joins or leaves, and in which trade when an alternative is shown too. */
function moveOf(player: PlayerRow): Move | null {
  const wasThere = player.minutes.no_trade != null;
  const moves = (kind: ScenarioKind) => {
    const minutes = player.minutes[kind];
    return minutes !== undefined && (minutes !== null) !== wasThere;
  };
  const inMain = moves("actual") || moves("your_trade");
  const inAlternative = moves("alternative");
  if (!inMain && !inAlternative) return null;
  const name = wasThere ? "Out" : "In";
  const which = inMain && inAlternative ? ", both trades" : inAlternative ? ", alternative" : "";
  return { direction: wasThere ? "out" : "in", label: `${name}${which}` };
}

function formatMinutes(minutes: number | null | undefined): string {
  return minutes == null ? "\u2013" : minutes.toFixed(1);
}

export function LineupTable({ team, snapshotDate }: { team: WhatIfTeam; snapshotDate: string }) {
  const kinds: ScenarioKind[] = team.scenarios.map((scenario) => scenario.kind);
  const shown = team.players.filter(
    (player) =>
      moveOf(player) !== null || kinds.some((kind) => (player.minutes[kind] ?? 0) >= SHOWN_MINUTES),
  );
  return (
    <div className="table-scroll">
      <table>
        <caption>{team.name}</caption>
        <thead>
          <tr>
            <th scope="col">Player</th>
            <th scope="col" className="numeric">
              Rating
            </th>
            {kinds.map((kind) => (
              <th key={kind} scope="col" className="numeric">
                {SCENARIOS[kind].label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.map((player) => {
            const move = moveOf(player);
            return (
              <tr key={player.name} className={move ? "moved" : undefined}>
                <th scope="row">
                  {player.name} <span className="position">{player.position}</span>
                  {move && <span className={`move move-${move.direction}`}>{move.label}</span>}
                </th>
                <td className="numeric">{formatSigned(player.rating)}</td>
                {kinds.map((kind) => (
                  <td key={kind} className="numeric">
                    {formatMinutes(player.minutes[kind])}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="source">Projected on {formatDate(snapshotDate)}. Statistics: NBA.com.</p>
    </div>
  );
}
