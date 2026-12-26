import { useRef } from "react";
import type { League, LeaguePlayer } from "../api/types";
import { useJson } from "../api/useJson";
import { PlayerComparison } from "../components/PlayerComparison";
import { PlayerTable } from "../components/PlayerTable";
import { formatDate, formatList, formatSeason } from "../format";
import { usePageTitle } from "../usePageTitle";
import "./players.css";

interface Props {
  playerId: number | null;
  comparedId: number | null;
}

interface Choice {
  player: LeaguePlayer | null;
  compared: LeaguePlayer | null;
  /** Says why the page shows something other than what the address asks for. */
  notice: string | null;
}

/** Works out who to show. Without an address of its own, the page opens on the two highest-rated players. */
function choosePlayers(players: LeaguePlayer[], { playerId, comparedId }: Props): Choice {
  const find = (id: number | null) => players.find((player) => player.id === id) ?? null;
  if (playerId === null) {
    return {
      player: players[0] ?? null,
      compared: players[1] ?? null,
      notice: "Shown first: the two highest-rated players. Choose anyone else in the table below.",
    };
  }
  const player = find(playerId);
  if (!player) {
    return {
      player: null,
      compared: null,
      notice:
        "There is no player at this address. Players who had not appeared this season by that morning are left out. Choose a player in the table below.",
    };
  }
  if (comparedId === null) return { player, compared: null, notice: null };
  if (comparedId === playerId) {
    return {
      player,
      compared: null,
      notice: `This address compares ${player.name} with himself. Choose someone else to compare him with.`,
    };
  }
  const compared = find(comparedId);
  const notice = compared
    ? null
    : `There is no second player at this address, so the page shows ${player.name} alone. Choose someone to compare him with.`;
  return { player, compared, notice };
}

function AboutRatings({ players }: { players: LeaguePlayer[] }) {
  const aboveAverage = players.filter((player) => player.rating > 0).length;
  return (
    <section className="reading-notes">
      <h2>What the rating means</h2>
      <ul>
        <li>
          A rating of +3.0 means his box scores are worth 3 points more than an average minute in the league, over 48
          minutes of play. The model learned what each statistic is worth from past games. The{" "}
          <a href="#/model">model report</a> lists the values.
        </li>
        <li>
          Only {aboveAverage} of the {players.length} players are above 0. Better players play more, so an average minute
          is better than an average player.
        </li>
        <li>
          It uses this season and last season, and last season counts half. Every player is also pulled towards
          replacement level, the level of players at the end of the bench, so a few good games cannot make a star.
        </li>
        <li>
          It says little about defence, because box scores record little of it. With only box scores to go on, centres tend
          to rate high and some stars rate below their reputation.
        </li>
        <li>
          It does not know about injuries. They only show up as missed games.
        </li>
        <li>
          The 90% range covers one thing only: how far the rating moves when the value of each statistic is learned again
          from random samples of the same past games. It does not cover what box scores miss, or a player getting better
          or worse, so it is too narrow.
        </li>
        <li>
          Expected minutes are his average over his last ten games, times the share of his teams' games he has played. A
          star who has missed many games is expected to play few minutes.
        </li>
      </ul>
    </section>
  );
}

function PlayersContent({ league, playerId, comparedId }: Props & { league: League }) {
  const searchBox = useRef<HTMLInputElement>(null);
  const { player, compared, notice } = choosePlayers(league.players, { playerId, comparedId });
  const names = [player, compared].flatMap((one) => (one ? [one.name] : []));
  usePageTitle(playerId === null || names.length === 0 ? "Players" : formatList(names));

  const goToSearch = () => {
    searchBox.current?.scrollIntoView();
    searchBox.current?.focus({ preventScroll: true });
    // Typing then replaces the last search.
    searchBox.current?.select();
  };

  return (
    <>
      <div className="player-top">
        {notice && <p>{notice}</p>}
        {player && (
          <PlayerComparison league={league} player={player} compared={compared} onChooseCompared={goToSearch} />
        )}
      </div>
      <PlayerTable
        league={league}
        shownId={player?.id ?? null}
        comparedId={compared?.id ?? null}
        searchBox={searchBox}
      />
      <AboutRatings players={league.players} />
    </>
  );
}

function Status({ message }: { message: string }) {
  usePageTitle("Players");
  return <p>{message}</p>;
}

export function Players({ playerId, comparedId }: Props) {
  const league = useJson<League>("league.json");
  return (
    <>
      <div className="page-title">
        <h1>Players</h1>
        {league.status === "ready" && (
          <p className="trade-date">
            {formatSeason(league.content.season)} season, on the morning of {formatDate(league.content.as_of_date)}, before
            that day's trades
          </p>
        )}
        <p className="finding">
          How much each player's box scores are worth, in points per 48 minutes above an average minute in the league.
          Box scores say little about defence.
        </p>
      </div>
      {league.status === "loading" && <Status message="Loading the players" />}
      {league.status === "failed" && (
        <Status message="The players did not load. Check your connection and reload the page." />
      )}
      {league.status === "ready" && (
        <PlayersContent league={league.content} playerId={playerId} comparedId={comparedId} />
      )}
    </>
  );
}
