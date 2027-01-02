import type { League, LeaguePlayer, TradeSide } from "../../api/types";
import { formatDate, formatList, formatSigned } from "../../format";
import { teamOf } from "../../labTrade";
import { PictureLink } from "./PictureLink";

const PLAYERS_SHOWN = 8;

function RosterRow({ player, isLeaving }: { player: LeaguePlayer; isLeaving: boolean }) {
  return (
    <tr className={isLeaving ? "moved" : undefined}>
      <th scope="row">
        {player.name} <span className="position">{player.position}</span>
        {isLeaving && <span className="move move-out">Out</span>}
      </th>
      <td className="numeric">{formatSigned(player.rating)}</td>
      <td className="numeric">{player.expected_minutes.toFixed(1)}</td>
      <td className="numeric">{player.price}</td>
      <td className="numeric second-price">{player.second_price}</td>
    </tr>
  );
}

/** One side of the Trade lab's saved example. It has no tick boxes, because they would look as if they worked here. */
export function RosterPicture({ league, sending }: { league: League; sending: TradeSide }) {
  const teamName = teamOf(league, sending).name;
  const roster = league.players
    .filter((player) => player.team === sending.team)
    .sort((a, b) => b.expected_minutes - a.expected_minutes);
  const shown = roster.slice(0, PLAYERS_SHOWN);
  const leaving = shown.filter((player) => sending.sends.includes(player.id)).map((player) => player.name);
  const description =
    `${teamName} players with their ratings, minutes and made-up prices: ` +
    `${shown.map((player) => player.name).join(", ")}.${leaving.length > 0 ? ` Leaving: ${formatList(leaving)}.` : ""}`;
  return (
    <>
      <div className="picture-frame roster-picture" role="img" aria-label={description}>
        <p className="roster-picture-team">{teamName}</p>
        <table>
          <thead>
            <tr>
              <th scope="col">Player</th>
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
              <RosterRow key={player.id} player={player} isLeaving={sending.sends.includes(player.id)} />
            ))}
          </tbody>
        </table>
        <PictureLink href="#/lab" />
      </div>
      <figcaption>
        Open the Trade lab to choose the players yourself. This shows {shown.length} of the team’s {roster.length}.
        Rosters on the morning of {formatDate(league.as_of_date)}. Statistics: NBA.com.
      </figcaption>
    </>
  );
}
