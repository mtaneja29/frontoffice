import type { RadarMetric } from "../api/types";
import { Radar, type RadarStyle } from "../charts/Radar";

/** In the order they go round the radar: scoring, then passing and defence, then rebounds. */
export const RADAR_METRICS: { key: RadarMetric; label: string }[] = [
  { key: "points", label: "Points" },
  { key: "true_shooting", label: "True shooting" },
  { key: "threes", label: "Threes" },
  { key: "assists", label: "Assists" },
  { key: "steals", label: "Steals" },
  { key: "blocks", label: "Blocks" },
  { key: "defensive_rebounds", label: "Defensive rebounds" },
  { key: "offensive_rebounds", label: "Offensive rebounds" },
];

interface Props {
  profiles: { label: string; style: RadarStyle; percentiles: Record<RadarMetric, number> }[];
}

/** The radar of the Players page and the landing page. */
export function SkillsRadar({ profiles }: Props) {
  const series = profiles.map(({ label, style, percentiles }) => ({
    label,
    style,
    values: RADAR_METRICS.map(({ key }) => percentiles[key]),
  }));
  const spoken = profiles.map(
    ({ label, percentiles }) =>
      `${label}: ${RADAR_METRICS.map((metric) => `${metric.label.toLowerCase()} ${percentiles[metric.key]}`).join(", ")}`,
  );
  return (
    <Radar
      axes={RADAR_METRICS.map((metric) => metric.label)}
      series={series}
      description={`Percentiles from 0 to 100. ${spoken.join(". ")}.`}
    />
  );
}
