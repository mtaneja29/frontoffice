import type { League, RadarMetric } from "../../api/types";
import { Radar, RADAR_COLORS, RADAR_DASHES, type RadarSeries } from "../../charts/Radar";
import { formatDate } from "../../format";

const LEBRON_JAMES = 2544;
const STEPHEN_CURRY = 201939;

/** The same order round the radar as on the Players page. */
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

/** Empty when the player is missing or has no percentiles. */
function outlineOf(league: League, id: number, style: "first" | "second"): RadarSeries[] {
  const player = league.players.find((one) => one.id === id);
  if (!player?.percentiles) return [];
  const { percentiles } = player;
  return [{ label: player.name, style, values: METRICS.map(({ key }) => percentiles[key]) }];
}

function inWords({ label, values }: RadarSeries): string {
  return `${label}: ${METRICS.map((metric, axis) => `${metric.label.toLowerCase()} ${values[axis]}`).join(", ")}.`;
}

function KeyEntry({ label, style }: RadarSeries) {
  return (
    <li>
      <svg width={34} height={4} aria-hidden="true">
        <line x2={34} y1={2} y2={2} stroke={RADAR_COLORS[style]} strokeWidth={3} strokeDasharray={RADAR_DASHES[style]} />
      </svg>
      {label}
    </li>
  );
}

/** Two well-known players on the radar of the Players page. */
export function PlayersPicture({ league }: { league: League }) {
  const series = [...outlineOf(league, LEBRON_JAMES, "first"), ...outlineOf(league, STEPHEN_CURRY, "second")];
  const { players, minimum_minutes } = league.percentile_group;
  return (
    <>
      <div className="picture-frame">
        <ul className="picture-key">
          {series.map((one) => (
            <KeyEntry key={one.label} {...one} />
          ))}
        </ul>
        <Radar
          axes={METRICS.map((metric) => metric.label)}
          series={series}
          description={`Percentiles from 0 to 100 for eight skills. ${series.map(inWords).join(" ")}`}
        />
      </div>
      <figcaption>
        Percentiles among the {players} players with at least {minimum_minutes} minutes: 100 is the edge.{" "}
        {formatDate(league.as_of_date)}. Statistics: NBA.com.
      </figcaption>
    </>
  );
}
