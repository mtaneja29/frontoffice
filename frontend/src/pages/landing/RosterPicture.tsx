import type { League, LeaguePlayer } from "../../api/types";
import { formatDate, formatSigned } from "../../format";
import { PictureLink } from "./PictureLink";

const TEAM = "CHI";
const AYO_DOSUNMU = 1630245;
const PLAYERS_SHOWN = 8;

function RosterRow({ player }: { player: LeaguePlayer }) {
  const isLeaving = player.id === AYO_DOSUNMU;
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

/** One roster from the Trade lab. It has no tick boxes, because they would look as if they worked here. */
export function RosterPicture({ league }: { league: League }) {
  const teamName = league.teams.find((one) => one.abbreviation === TEAM)?.name ?? TEAM;
  const roster = league.players
    .filter((player) => player.team === TEAM)
    .sort((a, b) => b.expected_minutes - a.expected_minutes);
  const shown = roster.slice(0, PLAYERS_SHOWN);
  const leaving = shown.find((player) => player.id === AYO_DOSUNMU);
  const description =
    `${teamName} players with their ratings, minutes and made-up prices: ` +
    `${shown.map((player) => player.name).join(", ")}.${leaving ? ` ${leaving.name} is leaving.` : ""}`;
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
              <RosterRow key={player.id} player={player} />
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
