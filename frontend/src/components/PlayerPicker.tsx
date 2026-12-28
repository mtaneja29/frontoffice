import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { League } from "../api/types";
import { formatSigned } from "../format";
import { matchesSearch } from "../players";

interface Props {
  league: League;
  title: string;
  /** The player in the other place, who cannot be compared with himself. */
  otherId: number | null;
  addressOf: (playerId: number) => string;
  onClose: () => void;
}

/** A window with a search box and every player, best first. Each name is a link to the page with him on it. */
export function PlayerPicker({ league, title, otherId, addressOf, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const searchBox = useRef<HTMLInputElement>(null);
  const [search, setSearch] = useState("");
  const titleId = useId();
  const teamNames = new Map(league.teams.map((team) => [team.abbreviation, team.name]));
  const found = league.players.filter(
    (player) => player.id !== otherId && matchesSearch(`${player.name} ${teamNames.get(player.team)}`, search),
  );

  useEffect(() => {
    dialog.current?.showModal();
    // Opening the window puts the focus on its first button.
    searchBox.current?.focus();
  }, []);
  const close = () => dialog.current?.close();

  // Outside the dark stage, so that it keeps the page's own colours.
  return createPortal(
    <dialog
      ref={dialog}
      className="player-picker"
      aria-labelledby={titleId}
      onClose={onClose}
      // The content covers the whole window, so only a click outside it lands on the dialog itself.
      onClick={(event) => event.target === event.currentTarget && close()}
    >
      <div className="player-picker-content">
        <div className="panel-header">
          <h2 id={titleId}>{title}</h2>
          <button type="button" className="plain-button" onClick={close}>
            Close
          </button>
        </div>
        <label>
          Search by name or team
          <input
            ref={searchBox}
            type="search"
            autoComplete="off"
            spellCheck={false}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </label>
        <p className="source" role="status">
          {found.length === 0
            ? "No players found. Check the spelling. Players without a team, or who had not appeared this season, are not listed."
            : `${found.length} ${found.length === 1 ? "player" : "players"}, highest rating first`}
        </p>
        <ul>
          {found.map((player) => (
            <li key={player.id}>
              <a href={addressOf(player.id)} onClick={close}>
                <span>
                  {player.name}{" "}
                  <span className="position">
                    {player.team} {player.position}
                  </span>
                </span>
                <span className="number">{formatSigned(player.rating)}</span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </dialog>,
    document.body,
  );
}
