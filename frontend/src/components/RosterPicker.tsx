import type { League, LeaguePlayer, TradeSide } from "../api/types";
import { formatSigned } from "../format";
import { MOST_PLAYERS_SENT, teamOf } from "../labTrade";

interface Props {
  league: League;
  label: string;
  side: TradeSide;
  /** The team in the other panel, which cannot be chosen here. */
  otherTeam: string;
  onChange: (side: TradeSide) => void;
}

interface RowProps {
  player: LeaguePlayer;
  isSent: boolean;
  isFull: boolean;
  onToggle: () => void;
}

function PlayerRow({ player, isSent, isFull, onToggle }: RowProps) {
  return (
    <tr className={isSent ? "moved" : undefined}>
      <th scope="row">
        <label className="pick">
          <input type="checkbox" checked={isSent} disabled={isFull && !isSent} onChange={onToggle} />
          <span>
            {player.name}
            {/* Keeps the position on the line of the last name. */}
            {"\u00a0"}
            <span className="position">{player.position}</span>
          </span>
        </label>
      </th>
      <td className="numeric">{formatSigned(player.rating)}</td>
      <td className="numeric">{player.expected_minutes.toFixed(1)}</td>
      <td className="numeric">{player.price}</td>
      <td className="numeric">{player.second_price}</td>
    </tr>
  );
}

/** Chooses one team and the players it sends. */
export function RosterPicker({ league, label, side, otherTeam, onChange }: Props) {
  const team = teamOf(league, side);
  const teams = [...league.teams].sort((a, b) => a.name.localeCompare(b.name));
  // Regulars come first, because they are the players most visitors look for.
  const roster = league.players
    .filter((player) => player.team === side.team)
    .sort((a, b) => b.expected_minutes - a.expected_minutes);
  const isFull = side.sends.length >= MOST_PLAYERS_SENT;

  const toggle = (id: number) => {
    const sends = side.sends.includes(id) ? side.sends.filter((sent) => sent !== id) : [...side.sends, id];
    onChange({ ...side, sends });
  };

  return (
    <div className="panel roster" role="group" aria-label={`${label}: ${team.name}`}>
      <div className="roster-header">
        <label>
          {label}
          <select value={side.team} onChange={(event) => onChange({ team: event.target.value, sends: [] })}>
            {teams.map(({ abbreviation, name }) => (
              <option key={abbreviation} value={abbreviation} disabled={abbreviation === otherTeam}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <p className="source" role="status">
          <span className="number">
            {team.wins}–{team.losses}
          </span>
          , {team.conference}. <span className="number">{side.sends.length}</span> of{" "}
          <span className="number">{MOST_PLAYERS_SENT}</span> ticked{isFull && ", the most a team can send"}.
        </p>
      </div>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Tick who leaves</th>
              <th scope="col" className="numeric">
                Rating
              </th>
              <th scope="col" className="numeric">
                Min
              </th>
              <th scope="col" className="numeric price-heading">
                Minutes price
              </th>
              <th scope="col" className="numeric price-heading">
                Stats price
              </th>
            </tr>
          </thead>
          <tbody>
            {roster.map((player) => (
              <PlayerRow
                key={player.id}
                player={player}
                isSent={side.sends.includes(player.id)}
                isFull={isFull}
                onToggle={() => toggle(player.id)}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
