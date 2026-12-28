import { useRef, useState } from "react";
import type { League, LeaguePlayer } from "../api/types";
import { formatSigned } from "../format";
import { formatShare, playersAddress, positionInWords } from "../players";
import { PlayerPicker } from "./PlayerPicker";

interface ButtonProps {
  league: League;
  number: 1 | 2;
  player: LeaguePlayer | null;
  other: LeaguePlayer | null;
}

/** The button that fills one of the two places in the comparison. */
function PlayerButton({ league, number, player, other }: ButtonProps) {
  const [isChoosing, setIsChoosing] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const otherId = other?.id ?? null;
  const addressWith = (id: number | null) => (number === 1 ? playersAddress(id, otherId) : playersAddress(otherId, id));
  const title = `${player ? "Change" : "Choose"} player ${number}`;
  // Safari does not focus what is clicked, and the page only stays in place while the focus is here.
  const takeFocus = () => button.current?.focus();
  return (
    <div>
      <p className="player-actions">
        <button
          ref={button}
          type="button"
          className={player ? "plain-button" : "main-button"}
          aria-haspopup="dialog"
          onClick={() => {
            takeFocus();
            setIsChoosing(true);
          }}
        >
          {title}
        </button>
        {player && (
          <a href={addressWith(null)} aria-label={`Remove ${player.name}`} onClick={takeFocus}>
            Remove
          </a>
        )}
      </p>
      {isChoosing && (
        <PlayerPicker
          league={league}
          title={title}
          otherId={otherId}
          addressOf={addressWith}
          onClose={() => setIsChoosing(false)}
        />
      )}
    </div>
  );
}

interface HeadingProps {
  league: League;
  player: LeaguePlayer;
  style: "first" | "second";
}

function PlayerHeading({ league, player, style }: HeadingProps) {
  const team = league.teams.find((one) => one.abbreviation === player.team);
  return (
    <header className={`player-heading ${style}-heading`}>
      <h2>{player.name}</h2>
      <p>
        {team?.name ?? player.team}, {positionInWords(player.position)}
      </p>
      <dl>
        <div>
          <dt>Rating</dt>
          <dd>{formatSigned(player.rating)}</dd>
        </div>
        <div>
          <dt>Expected minutes</dt>
          <dd>{player.expected_minutes.toFixed(1)}</dd>
        </div>
        <div>
          <dt>Games played</dt>
          <dd>{formatShare(player.availability)}</dd>
        </div>
      </dl>
    </header>
  );
}

function AverageHeading() {
  return (
    <header className="player-heading average-heading">
      <h2>League average</h2>
      <p>An average minute in the league, which has a rating of 0. Choose a player to see how he compares.</p>
    </header>
  );
}

interface Props {
  league: League;
  player: LeaguePlayer | null;
  compared: LeaguePlayer | null;
}

/** Two places to put a player. The league average stands in until both are taken. */
export function PlayerSlots({ league, player, compared }: Props) {
  const isEmpty = !player && !compared;
  return (
    <div className="player-slots">
      <div className="player-pair player-buttons">
        <PlayerButton league={league} number={1} player={player} other={compared} />
        <PlayerButton league={league} number={2} player={compared} other={player} />
      </div>
      <div className="player-pair player-headings">
        {player ? <PlayerHeading league={league} player={player} style="first" /> : <AverageHeading />}
        {compared && <PlayerHeading league={league} player={compared} style="second" />}
        {player && !compared && <AverageHeading />}
      </div>
      {/* The page stays where it is when a player changes, so screen readers need to be told. */}
      <p className="visually-hidden" role="status">
        {isEmpty
          ? "Showing the league average"
          : `Comparing ${player?.name ?? "the league average"} with ${compared?.name ?? "the league average"}`}
      </p>
    </div>
  );
}
