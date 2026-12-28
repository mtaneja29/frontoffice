import { useId } from "react";
import type { League, LeaguePlayer, RadarMetric } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { Radar, RADAR_COLORS, RADAR_DASHES, type RadarStyle } from "../charts/Radar";
import { formatDate, formatList, formatSigned } from "../format";

/** In the order they go round the radar: scoring, then passing and defence, then rebounds. */
const METRICS: { key: RadarMetric; label: string }[] = [
  { key: "points", label: "Points" },
  { key: "true_shooting", label: "True shooting" },
  { key: "threes", label: "Threes" },
  { key: "assists", label: "Assists" },
  { key: "steals", label: "Steals" },
  { key: "blocks", label: "Blocks" },
  { key: "defensive_rebounds", label: "Defensive rebounds" },
  { key: "offensive_rebounds", label: "Offensive rebounds" },
];

/** One outline on the radar and one side of the bars: a player, or the league average. */
interface Profile {
  name: string;
  style: RadarStyle;
  percentiles: Record<RadarMetric, number> | null;
}

interface Props {
  league: League;
  player: LeaguePlayer | null;
  compared: LeaguePlayer | null;
}

/** The line and point used on the radar. */
function LineKey({ style }: { style: RadarStyle }) {
  const color = RADAR_COLORS[style];
  return (
    <svg className="line-key" width={34} height={10} aria-hidden="true">
      <line x1={0} x2={34} y1={5} y2={5} stroke={color} strokeWidth={2} strokeDasharray={RADAR_DASHES[style]} />
      {style === "first" && <circle cx={17} cy={5} r={4.5} fill={color} />}
      {style === "second" && (
        <rect className="radar-hollow" x={13} y={1} width={8} height={8} stroke={color} strokeWidth={2} />
      )}
    </svg>
  );
}

/** The axis covers the whole league, so it does not move when the player changes. */
function ratingAxis(players: LeaguePlayer[]): { min: number; max: number } {
  return {
    min: Math.floor(Math.min(...players.map((player) => player.rating_low))) - 1,
    max: Math.ceil(Math.max(...players.map((player) => player.rating_high))) + 1,
  };
}

function RatingChart({ league, player, compared }: Props) {
  const rows = [
    { player, style: "first" as const },
    { player: compared, style: "second" as const },
  ].flatMap(({ player: one, style }) =>
    one
      ? [
          {
            label: one.name,
            color: RADAR_COLORS[style],
            value: one.rating,
            low: one.rating_low,
            high: one.rating_high,
          },
        ]
      : [],
  );
  const spoken = rows.map(
    ({ label, value, low, high }) =>
      `${label}: ${formatSigned(value)}, range ${formatSigned(low)} to ${formatSigned(high)}`,
  );
  return (
    <figure className="player-ratings">
      <figcaption>Rating and 90% range, in points per 48 minutes</figcaption>
      <DotInterval
        rows={rows}
        {...ratingAxis(league.players)}
        marker={{ label: "League average", value: 0 }}
        labelDecimals={1}
        description={`${spoken.join(". ")}. The league average is 0.`}
      />
    </figure>
  );
}

function PercentileRadar({ profiles }: { profiles: Profile[] }) {
  const series = profiles.flatMap(({ name, style, percentiles }) =>
    percentiles ? [{ label: name, style, values: METRICS.map(({ key }) => percentiles[key]) }] : [],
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
    </figure>
  );
}

function ProfileHeader({ id, profile }: { id: string; profile: Profile }) {
  return (
    <th id={id} scope="col">
      <LineKey style={profile.style} />
      {profile.name}
    </th>
  );
}

interface CellProps {
  /** The ids of the player's name and the metric's, because a name after the cell is not matched by itself. */
  headers: string;
  style: RadarStyle;
  percentile: number | null;
}

/** A percentile and its bar. The styles put the bar on the side of the metric's name. */
function PercentileCell({ headers, style, percentile }: CellProps) {
  return (
    <td headers={headers}>
      <div className="percentile">
        <span className="number">{percentile ?? "\u2013"}</span>
        <span className="percentile-track">
          {percentile !== null && <span className={`percentile-bar ${style}-bar`} style={{ width: `${percentile}%` }} />}
        </span>
      </div>
    </td>
  );
}

/** Two profiles face each other across the names of the metrics. One alone stands to their right. */
function PercentileBars({ profiles }: { profiles: Profile[] }) {
  const id = useId();
  const right = profiles[profiles.length - 1];
  const left = profiles.length > 1 ? profiles[0] : undefined;
  if (!right) return null;
  return (
    <table className="percentile-bars">
      <thead>
        <tr>
          {left && <ProfileHeader id={`${id}-left`} profile={left} />}
          <th scope="col">Percentile</th>
          <ProfileHeader id={`${id}-right`} profile={right} />
        </tr>
      </thead>
      <tbody>
        {METRICS.map(({ key, label }) => (
          <tr key={key}>
            {left && (
              <PercentileCell
                headers={`${id}-left ${id}-${key}`}
                style={left.style}
                percentile={left.percentiles?.[key] ?? null}
              />
            )}
            <th id={`${id}-${key}`} scope="row">
              {label}
            </th>
            <PercentileCell
              headers={`${id}-right ${id}-${key}`}
              style={right.style}
              percentile={right.percentiles?.[key] ?? null}
            />
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PercentileNote({ league, showsAverage }: { league: League; showsAverage: boolean }) {
  const { minimum_minutes, players } = league.percentile_group;
  return (
    <p className="source player-note">
      Ranked against the {players} players with at least {minimum_minutes} minutes this season. A percentile of 80 means
      level with or above about 80% of them. All but true shooting count events per 48 minutes. True shooting includes
      free throws, and threes are three-pointers made. These are the figures the rating uses, so last season counts half
      and everyone is pulled towards replacement level.
      {showsAverage &&
        " The league average is above 50 because better players play more, so they count for more in an average minute."}
    </p>
  );
}

function Percentiles({ league, profiles }: { league: League; profiles: Profile[] }) {
  const minimumMinutes = league.percentile_group.minimum_minutes;
  const tooFewMinutes = profiles.filter(({ percentiles }) => percentiles === null).map(({ name }) => name);
  const hasRadar = tooFewMinutes.length < profiles.length;
  return (
    <>
      {hasRadar && <PercentileRadar profiles={profiles} />}
      <div className="player-percentiles">
        {tooFewMinutes.length > 0 && (
          <p>
            No percentiles for {formatList(tooFewMinutes)}: under {minimumMinutes} minutes played this season is too
            little to compare fairly.
          </p>
        )}
        {hasRadar && <PercentileBars profiles={profiles} />}
      </div>
      {hasRadar && (
        <PercentileNote league={league} showsAverage={profiles.some(({ style }) => style === "average")} />
      )}
    </>
  );
}

/** The charts of the two players chosen. The league average stands in until both places are taken. */
export function PlayerComparison({ league, player, compared }: Props) {
  const average: Profile = { name: "League average", style: "average", percentiles: league.average_percentiles };
  const profiles: Profile[] = [
    player ? { name: player.name, style: "first", percentiles: player.percentiles } : average,
    ...(compared ? [{ name: compared.name, style: "second" as const, percentiles: compared.percentiles }] : []),
    ...(player && !compared ? [average] : []),
  ];
  const isEmpty = !player && !compared;
  return (
    <section className="panel" aria-label={formatList(profiles.map(({ name }) => name))}>
      <div className="player-charts">
        <Percentiles league={league} profiles={profiles} />
        {!isEmpty && <RatingChart league={league} player={player} compared={compared} />}
      </div>
      <p className="source">
        As of the morning of {formatDate(league.as_of_date)}.
        {!isEmpty &&
          " Expected minutes allow for missed games: someone who plays 30 minutes in half of his team's games is expected to play 15."}{" "}
        Statistics: NBA.com.
      </p>
    </section>
  );
}
