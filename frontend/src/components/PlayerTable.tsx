import { useId, useState, type RefObject } from "react";
import type { League, LeaguePlayer, LeagueTeam } from "../api/types";
import { formatDate, formatSigned } from "../format";
import { formatShare, plainText, playersAddress } from "../players";

/** Enough to see the top of the league. The rest are one button away. */
const SHOWN_AT_FIRST = 25;

type SortKey = "name" | "position" | "team" | "rating" | "expected_minutes" | "availability";

interface Sort {
  key: SortKey;
  isDescending: boolean;
}

interface Filters {
  search: string;
  team: string;
  /** G, F or C. A player listed at two positions is found under both. */
  position: string;
}

const NO_FILTERS: Filters = { search: "", team: "", position: "" };

function matches(player: LeaguePlayer, { search, team, position }: Filters): boolean {
  const name = plainText(player.name);
  const words = plainText(search).split(/\s+/);
  return (
    words.every((word) => name.includes(word)) &&
    (team === "" || player.team === team) &&
    (position === "" || player.position.includes(position))
  );
}

function sortPlayers(players: LeaguePlayer[], { key, isDescending }: Sort): LeaguePlayer[] {
  const direction = isDescending ? -1 : 1;
  return [...players].sort((a, b) => {
    const first = a[key];
    const second = b[key];
    if (typeof first === "number" && typeof second === "number") return direction * (first - second);
    return direction * String(first).localeCompare(String(second), "en");
  });
}

function countInWords(shown: number, found: number): string {
  if (found === 0) return "No players found";
  const players = `${found} ${found === 1 ? "player" : "players"}`;
  return shown < found ? `Showing ${shown} of ${players}` : players;
}

interface FilterBarProps {
  filters: Filters;
  teams: LeagueTeam[];
  searchBox: RefObject<HTMLInputElement | null>;
  onChange: (filters: Filters) => void;
}

function FilterBar({ filters, teams, searchBox, onChange }: FilterBarProps) {
  const teamsByName = [...teams].sort((a, b) => a.name.localeCompare(b.name, "en"));
  return (
    <div className="player-filters">
      <label>
        Search by name
        <input
          ref={searchBox}
          type="search"
          autoComplete="off"
          spellCheck={false}
          value={filters.search}
          onChange={(event) => onChange({ ...filters, search: event.target.value })}
        />
      </label>
      <label>
        Team
        <select value={filters.team} onChange={(event) => onChange({ ...filters, team: event.target.value })}>
          <option value="">All teams</option>
          {teamsByName.map((team) => (
            <option key={team.abbreviation} value={team.abbreviation}>
              {team.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Position
        <select value={filters.position} onChange={(event) => onChange({ ...filters, position: event.target.value })}>
          <option value="">All positions</option>
          <option value="G">Guards</option>
          <option value="F">Forwards</option>
          <option value="C">Centres</option>
        </select>
      </label>
    </div>
  );
}

interface SortHeaderProps {
  label: string;
  sortKey: SortKey;
  sort: Sort;
  className?: string;
  onSort: (sort: Sort) => void;
}

function SortHeader({ label, sortKey, sort, className, onSort }: SortHeaderProps) {
  const isSorted = sort.key === sortKey;
  const startsDescending = sortKey === "rating" || sortKey === "expected_minutes" || sortKey === "availability";
  const choose = () => onSort({ key: sortKey, isDescending: isSorted ? !sort.isDescending : startsDescending });
  return (
    <th
      scope="col"
      className={className}
      aria-sort={isSorted ? (sort.isDescending ? "descending" : "ascending") : undefined}
    >
      <button type="button" onClick={choose}>
        {label}
      </button>
    </th>
  );
}

interface RowProps {
  player: LeaguePlayer;
  shownId: number | null;
  comparedId: number | null;
}

function CompareCell({ player, shownId, comparedId }: RowProps) {
  if (player.id === shownId) return <span className="row-label first-player">Shown</span>;
  if (player.id === comparedId) return <span className="row-label second-player">Compared</span>;
  if (shownId === null) return null;
  return (
    <a href={playersAddress(shownId, player.id)} aria-label={`Compare with ${player.name}`}>
      Compare
    </a>
  );
}

function PlayerTableRow({ player, shownId, comparedId }: RowProps) {
  const isShown = player.id === shownId;
  const isCompared = player.id === comparedId;
  return (
    <tr className={isShown ? "first-row" : isCompared ? "second-row" : undefined}>
      <th scope="row">
        <a href={playersAddress(player.id)} aria-current={isShown ? "true" : undefined}>
          {player.name}
        </a>
        {/* Phones have no room for these three columns, so they go under the name there. */}
        <span className="narrow-only">
          <span className="position">
            {player.team} {player.position}
          </span>{" "}
          <CompareCell player={player} shownId={shownId} comparedId={comparedId} />
        </span>
      </th>
      <td className="wide-only">{player.position}</td>
      <td className="wide-only">{player.team}</td>
      <td className="numeric">{formatSigned(player.rating)}</td>
      <td className="numeric interval">
        {/* On phones the range breaks after "to", not before it. */}
        {`${formatSigned(player.rating_low)}\u00a0to ${formatSigned(player.rating_high)}`}
      </td>
      <td className="numeric">{player.expected_minutes.toFixed(1)}</td>
      <td className="numeric">{formatShare(player.availability)}</td>
      <td className="wide-only">
        <CompareCell player={player} shownId={shownId} comparedId={comparedId} />
      </td>
    </tr>
  );
}

interface Props {
  league: League;
  shownId: number | null;
  comparedId: number | null;
  searchBox: RefObject<HTMLInputElement | null>;
}

export function PlayerTable({ league, shownId, comparedId, searchBox }: Props) {
  const [filters, setFilters] = useState(NO_FILTERS);
  const [sort, setSort] = useState<Sort>({ key: "rating", isDescending: true });
  const [showsAll, setShowsAll] = useState(false);
  const headingId = useId();

  const found = sortPlayers(
    league.players.filter((player) => matches(player, filters)),
    sort,
  );
  const visible = showsAll ? found : found.slice(0, SHOWN_AT_FIRST);
  const clearFilters = () => {
    setFilters(NO_FILTERS);
    // The button that was pressed is about to disappear.
    searchBox.current?.focus();
  };

  return (
    <section aria-labelledby={headingId}>
      <h2 id={headingId}>All player ratings</h2>
      <p className="section-intro">
        Choose a name to see that player, or Compare to put someone beside the player shown. Choose a column heading to
        sort by it.
      </p>
      <FilterBar filters={filters} teams={league.teams} searchBox={searchBox} onChange={setFilters} />
      <p className="player-count" role="status">
        {countInWords(visible.length, found.length)}
      </p>
      {found.length === 0 ? (
        <div className="no-players">
          <p>
            Only players who were on a team and had appeared this season by {formatDate(league.as_of_date)} are listed.
            Anyone released, or out injured until then, is missing, such as Jayson Tatum. Otherwise, check the spelling
            or clear the filters.
          </p>
          <button type="button" className="plain-button" onClick={clearFilters}>
            Clear search and filters
          </button>
        </div>
      ) : (
        <div className="table-scroll">
          <table className="player-table" aria-labelledby={headingId}>
            <thead>
              <tr>
                <SortHeader label="Player" sortKey="name" sort={sort} onSort={setSort} />
                <SortHeader label="Position" sortKey="position" sort={sort} onSort={setSort} className="wide-only" />
                <SortHeader label="Team" sortKey="team" sort={sort} onSort={setSort} className="wide-only" />
                <SortHeader label="Rating" sortKey="rating" sort={sort} onSort={setSort} className="numeric" />
                <th scope="col" className="numeric">
                  90% range
                </th>
                <SortHeader
                  label="Expected minutes"
                  sortKey="expected_minutes"
                  sort={sort}
                  onSort={setSort}
                  className="numeric"
                />
                <SortHeader
                  label="Games played"
                  sortKey="availability"
                  sort={sort}
                  onSort={setSort}
                  className="numeric"
                />
                <th scope="col" className="wide-only">
                  Compare
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((player) => (
                <PlayerTableRow key={player.id} player={player} shownId={shownId} comparedId={comparedId} />
              ))}
            </tbody>
          </table>
        </div>
      )}
      {found.length > SHOWN_AT_FIRST && (
        <button type="button" className="plain-button" aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
          {showsAll ? `Show only the first ${SHOWN_AT_FIRST}` : `Show all ${found.length} players`}
        </button>
      )}
      <p className="source player-source">
        Teams are as of the morning of {formatDate(league.as_of_date)}, before that day's trades. Players without a
        team, or who had not appeared yet this season, are left out. Statistics: NBA.com.
      </p>
    </section>
  );
}
