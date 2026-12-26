import type { League, LeaguePlayer, RadarMetric } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { Radar } from "../charts/Radar";
import { formatDate, formatList, formatSigned } from "../format";
import { formatShare, playersAddress, positionInWords } from "../players";

/** In the order they go round the radar: scoring, then passing and defence, then rebounds. */
const METRICS: { key: RadarMetric; label: string; detail?: string }[] = [
  { key: "points", label: "Points" },
  { key: "true_shooting", label: "True shooting", detail: "free throws included" },
  { key: "threes", label: "Threes", detail: "three-pointers made" },
  { key: "assists", label: "Assists" },
  { key: "steals", label: "Steals" },
  { key: "blocks", label: "Blocks" },
  { key: "defensive_rebounds", label: "Defensive rebounds" },
  { key: "offensive_rebounds", label: "Offensive rebounds" },
];

const FIRST_COLOR = "var(--accent)";
const SECOND_COLOR = "var(--blue)";

interface Props {
  league: League;
  player: LeaguePlayer;
  compared: LeaguePlayer | null;
  onChooseCompared: () => void;
}

/** The line and point used for a player in the radar. */
function LineKey({ isSecond }: { isSecond: boolean }) {
  return (
    <svg className="line-key" width={34} height={10} aria-hidden="true">
      {isSecond ? (
        <>
          <line x1={0} x2={34} y1={5} y2={5} stroke={SECOND_COLOR} strokeWidth={2} strokeDasharray="6 4" />
          <rect className="radar-hollow" x={13} y={1} width={8} height={8} stroke={SECOND_COLOR} strokeWidth={2} />
        </>
      ) : (
        <>
          <line x1={0} x2={34} y1={5} y2={5} stroke={FIRST_COLOR} strokeWidth={2} />
          <circle cx={17} cy={5} r={4.5} fill={FIRST_COLOR} />
        </>
      )}
    </svg>
  );
}

function PlayerHeading({ league, player, isSecond }: { league: League; player: LeaguePlayer; isSecond: boolean }) {
  const team = league.teams.find((one) => one.abbreviation === player.team);
  return (
    <header>
      <LineKey isSecond={isSecond} />
      <h2>{player.name}</h2>
      <p>
        {team?.name ?? player.team}, {positionInWords(player.position)}
      </p>
      <dl>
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

/** Every chart here uses the whole league's scale, so it does not move when the player changes. */
function ratingAxis(players: LeaguePlayer[]): { min: number; max: number } {
  return {
    min: Math.floor(Math.min(...players.map((player) => player.rating_low))) - 1,
    max: Math.ceil(Math.max(...players.map((player) => player.rating_high))) + 1,
  };
}

function RatingChart({ league, shown }: { league: League; shown: LeaguePlayer[] }) {
  const rows = shown.map((player, index) => ({
    label: player.name,
    color: index === 0 ? FIRST_COLOR : SECOND_COLOR,
    value: player.rating,
    low: player.rating_low,
    high: player.rating_high,
  }));
  const spoken = shown.map(
    (player) =>
      `${player.name}: ${formatSigned(player.rating)}, range ${formatSigned(player.rating_low)} to ${formatSigned(player.rating_high)}`,
  );
  return (
    <figure className="player-ratings">
      <figcaption>Rating and 90% range, in points per 48 minutes</figcaption>
      <DotInterval
        rows={rows}
        {...ratingAxis(league.players)}
        marker={{ label: "Average minute", value: 0 }}
        labelDecimals={1}
        description={`${spoken.join(". ")}. An average minute in the league is 0.`}
      />
    </figure>
  );
}

function PercentileRadar({ league, shown }: { league: League; shown: LeaguePlayer[] }) {
  const { minimum_minutes, players } = league.percentile_group;
  const series = shown.flatMap((player, index) =>
    player.percentiles === null
      ? []
      : [
          {
            label: player.name,
            color: index === 0 ? FIRST_COLOR : SECOND_COLOR,
            isSecond: index === 1,
            values: METRICS.map(({ key }) => player.percentiles?.[key] ?? 0),
          },
        ],
  );
  const spoken = series.map(
    ({ label, values }) =>
      `${label}: ${METRICS.map((metric, axis) => `${metric.label.toLowerCase()} ${values[axis]}`).join(", ")}`,
  );
  return (
    <figure className="player-radar">
      <figcaption>Percentiles: 100 is the edge, 50 is the middle of the group</figcaption>
      <Radar
        axes={METRICS.map((metric) => metric.label)}
        series={series}
        description={`Percentiles from 0 to 100. ${spoken.join(". ")}.`}
      />
      <p className="source">
        Ranked against the {players} players with at least {minimum_minutes} minutes this season. A percentile of 80
        means level with or above about 80% of them. All but true shooting count events per 48 minutes. These are the
        figures the rating uses, so last season counts half and everyone is pulled towards replacement level.
      </p>
    </figure>
  );
}

function PercentileTable({ shown }: { shown: LeaguePlayer[] }) {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Percentile</th>
          {shown.map((player, index) => (
            <th key={player.id} scope="col" className="numeric percentile-player">
              <LineKey isSecond={index === 1} />
              {player.name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {METRICS.map(({ key, label, detail }) => (
          <tr key={key}>
            <th scope="row">
              {label} {detail && <span className="position">{detail}</span>}
            </th>
            {shown.map((player) => (
              <td key={player.id} className="numeric">
                {player.percentiles === null ? "\u2013" : player.percentiles[key]}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Percentiles({ league, shown }: { league: League; shown: LeaguePlayer[] }) {
  const minimumMinutes = league.percentile_group.minimum_minutes;
  const tooFewMinutes = shown.filter((player) => player.percentiles === null).map((player) => player.name);
  const hasRadar = tooFewMinutes.length < shown.length;
  return (
    <>
      {hasRadar && <PercentileRadar league={league} shown={shown} />}
      <div className="player-percentiles">
        {tooFewMinutes.length > 0 && (
          <p>
            No percentiles for {formatList(tooFewMinutes)}: under {minimumMinutes} minutes played this season is too
            little to compare fairly.
          </p>
        )}
        {hasRadar && <PercentileTable shown={shown} />}
      </div>
    </>
  );
}

export function PlayerComparison({ league, player, compared, onChooseCompared }: Props) {
  const shown = compared ? [player, compared] : [player];
  return (
    <section className="panel" aria-label={formatList(shown.map((one) => one.name))}>
      <div className="player-headings">
        <PlayerHeading league={league} player={player} isSecond={false} />
        {compared && <PlayerHeading league={league} player={compared} isSecond />}
        <p className="player-actions">
          <button type="button" className="plain-button" onClick={onChooseCompared}>
            {compared ? "Compare with someone else" : "Compare with another player"}
          </button>
          {compared && <a href={playersAddress(player.id)}>Remove {compared.name}</a>}
        </p>
      </div>
      <div className="player-charts">
        <RatingChart league={league} shown={shown} />
        <Percentiles league={league} shown={shown} />
      </div>
      <p className="source">
        As of the morning of {formatDate(league.as_of_date)}. Expected minutes allow for missed games: someone who plays
        30 minutes in half of his team's games is expected to play 15. Statistics: NBA.com.
      </p>
    </section>
  );
}
