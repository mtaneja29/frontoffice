import type { League, LeaguePlayer } from "../../api/types";
import { formatDate, formatSigned } from "../../format";

const TEAM = "CHI";
const AYO_DOSUNMU = 1630245;
const PLAYERS_SHOWN = 8;

/** Drawn, because a real checkbox would look as if it could be used here. */
function TickBox({ isTicked }: { isTicked: boolean }) {
  return (
    <svg className={isTicked ? "tick-box ticked" : "tick-box"} width={16} height={16} viewBox="0 0 16 16">
      <rect x={1} y={1} width={14} height={14} />
      {isTicked && <path d="M4 8.5 7 11.5 12 5" />}
    </svg>
  );
}

function RosterRow({ player }: { player: LeaguePlayer }) {
  const isTicked = player.id === AYO_DOSUNMU;
  return (
    <tr className={isTicked ? "moved" : undefined}>
      <th scope="row">
        <TickBox isTicked={isTicked} />
        {player.name} <span className="position">{player.position}</span>
      </th>
      <td className="numeric">{formatSigned(player.rating)}</td>
      <td className="numeric">{player.expected_minutes.toFixed(1)}</td>
      <td className="numeric">{player.price}</td>
      <td className="numeric second-price">{player.second_price}</td>
    </tr>
  );
}

/** A still picture of one roster in the Trade lab, with one player ticked to leave. */
export function RosterPicture({ league }: { league: League }) {
  const teamName = league.teams.find((one) => one.abbreviation === TEAM)?.name ?? TEAM;
  const roster = league.players
    .filter((player) => player.team === TEAM)
    .sort((a, b) => b.expected_minutes - a.expected_minutes);
  const shown = roster.slice(0, PLAYERS_SHOWN);
  const ticked = shown.find((player) => player.id === AYO_DOSUNMU);
  const description =
    `${teamName} players with their ratings, minutes and made-up prices: ` +
    `${shown.map((player) => player.name).join(", ")}.${ticked ? ` ${ticked.name} is ticked to leave.` : ""}`;
  return (
    <>
      <div className="picture-frame roster-picture" role="img" aria-label={description}>
        <p className="roster-picture-team">{teamName}</p>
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
              <th scope="col" className="numeric">
                Minutes price
              </th>
              <th scope="col" className="numeric second-price">
                Stats price
              </th>
            </tr>
          </thead>
          <tbody>
            {shown.map((player) => (
              <RosterRow key={player.id} player={player} />
            ))}
          </tbody>
        </table>
      </div>
      <figcaption>
        A picture of the Trade lab, with {shown.length} of the team’s {roster.length} players. Rosters on the morning
        of {formatDate(league.as_of_date)}. Statistics: NBA.com.
      </figcaption>
    </>
  );
}
