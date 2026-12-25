import type { PlayerRow, TeamAudit } from "../api/types";
import { formatDate, formatSigned } from "../format";

/** Players who would play less than this in both versions are left out of the table. */
const SHOWN_MINUTES = 1;

function moveOf(player: PlayerRow): "In" | "Out" | null {
  if (player.minutes_no_trade === null) return "In";
  if (player.minutes_actual === null) return "Out";
  return null;
}

function formatMinutes(minutes: number | null): string {
  return minutes === null ? "\u2013" : minutes.toFixed(1);
}

export function LineupTable({ team, snapshotDate }: { team: TeamAudit; snapshotDate: string }) {
  const shown = team.players.filter(
    (player) =>
      moveOf(player) !== null ||
      Math.max(player.minutes_no_trade ?? 0, player.minutes_actual ?? 0) >= SHOWN_MINUTES,
  );
  return (
    <div className="table-scroll">
      <table>
        <caption>{team.name}</caption>
        <thead>
          <tr>
            <th scope="col">Player</th>
            <th scope="col">Position</th>
            <th scope="col" className="numeric">
              Rating
            </th>
            <th scope="col" className="numeric">
              No trade
            </th>
            <th scope="col" className="numeric">
              Real trade
            </th>
          </tr>
        </thead>
        <tbody>
          {shown.map((player) => {
            const move = moveOf(player);
            return (
              <tr key={player.name} className={move ? `moved moved-${move.toLowerCase()}` : undefined}>
                <th scope="row">
                  {player.name}
                  {move && <span className="move">{move}</span>}
                </th>
                <td>{player.position}</td>
                <td className="numeric">{formatSigned(player.rating)}</td>
                <td className="numeric">{formatMinutes(player.minutes_no_trade)}</td>
                <td className="numeric">{formatMinutes(player.minutes_actual)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="source">Projected on {formatDate(snapshotDate)}. Statistics: NBA.com.</p>
    </div>
  );
}
