import { useState } from "react";
import type { League, LeaguePlayer, RadarMetric } from "../api/types";
import { DotInterval } from "../charts/DotInterval";
import { Radar, RADAR_COLORS, RADAR_DASHES, type RadarStyle } from "../charts/Radar";
import { formatDate, formatList, formatSigned } from "../format";
import { formatShare, playersAddress, positionInWords } from "../players";
import { PlayerPicker } from "./PlayerPicker";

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

/** One outline on the radar and one column of the table: a player, or the league average. */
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

function PlayerHeading({ league, player, style }: { league: League; player: LeaguePlayer; style: RadarStyle }) {
  const team = league.teams.find((one) => one.abbreviation === player.team);
  return (
    <header>
      <LineKey style={style} />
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

function AverageHeading() {
  return (
    <header>
      <LineKey style="average" />
      <h2>League average</h2>
      <p>An average minute in the league, which has a rating of 0. Choose a player to see how he compares.</p>
    </header>
  );
}

interface SlotProps {
  league: League;
  number: 1 | 2;
  player: LeaguePlayer | null;
  other: LeaguePlayer | null;
}

/** One of the two places in the comparison, with the button that fills it. */
function PlayerSlot({ league, number, player, other }: SlotProps) {
  const [isChoosing, setIsChoosing] = useState(false);
  const otherId = other?.id ?? null;
  const addressWith = (id: number | null) => (number === 1 ? playersAddress(id, otherId) : playersAddress(otherId, id));
  const title = `${player ? "Change" : "Choose"} player ${number}`;
  return (
    <div className="player-slot">
      <p className="player-actions">
        <button
          type="button"
          className={player ? "plain-button" : "plain-button choose-player"}
          aria-haspopup="dialog"
          onClick={() => setIsChoosing(true)}
        >
          {title}
        </button>
        {player && (
          <a href={addressWith(null)} aria-label={`Remove ${player.name}`}>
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
      {player && <PlayerHeading league={league} player={player} style={number === 1 ? "first" : "second"} />}
      {!player && other && <AverageHeading />}
    </div>
  );
}

/** Every chart here uses the whole league's scale, so it does not move when the player changes. */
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

function PercentileRadar({ league, profiles }: { league: League; profiles: Profile[] }) {
  const { minimum_minutes, players } = league.percentile_group;
  const series = profiles.flatMap(({ name, style, percentiles }) =>
    percentiles ? [{ label: name, style, values: METRICS.map(({ key }) => percentiles[key]) }] : [],
  );
  const spoken = series.map(
    ({ label, values }) =>
      `${label}: ${METRICS.map((metric, axis) => `${metric.label.toLowerCase()} ${values[axis]}`).join(", ")}`,
  );
  const showsAverage = profiles.some(({ style }) => style === "average");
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
        {showsAverage &&
          " The league average is above 50 because better players play more, so they count for more in an average minute."}
      </p>
    </figure>
  );
}

function PercentileTable({ profiles }: { profiles: Profile[] }) {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Percentile</th>
          {profiles.map(({ name, style }) => (
            <th key={style} scope="col" className="numeric percentile-player">
              <LineKey style={style} />
              {name}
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
            {profiles.map(({ style, percentiles }) => (
              <td key={style} className="numeric">
                {percentiles ? percentiles[key] : "\u2013"}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Percentiles({ league, profiles }: { league: League; profiles: Profile[] }) {
  const minimumMinutes = league.percentile_group.minimum_minutes;
  const tooFewMinutes = profiles.filter(({ percentiles }) => percentiles === null).map(({ name }) => name);
  const hasRadar = tooFewMinutes.length < profiles.length;
  return (
    <>
      {hasRadar && <PercentileRadar league={league} profiles={profiles} />}
      <div className="player-percentiles">
        {tooFewMinutes.length > 0 && (
          <p>
            No percentiles for {formatList(tooFewMinutes)}: under {minimumMinutes} minutes played this season is too
            little to compare fairly.
          </p>
        )}
        {hasRadar && <PercentileTable profiles={profiles} />}
      </div>
    </>
  );
}

/** Two places to put a player. The league average stands in until both are taken. */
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
      <div className="player-slots">
        <PlayerSlot league={league} number={1} player={player} other={compared} />
        <PlayerSlot league={league} number={2} player={compared} other={player} />
        {isEmpty && <AverageHeading />}
      </div>
      <div className="player-charts">
        {!isEmpty && <RatingChart league={league} player={player} compared={compared} />}
        <Percentiles league={league} profiles={profiles} />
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
