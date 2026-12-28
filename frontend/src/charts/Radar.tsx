import { ticksBetween } from "./scale";
import { useGlide } from "./useGlide";

/** The outlines differ by line and points as well as colour. */
export type RadarStyle = "first" | "second" | "average";

export const RADAR_COLORS: Record<RadarStyle, string> = {
  first: "var(--accent)",
  second: "var(--blue)",
  average: "var(--ink)",
};

const RADAR_DASHES: Record<RadarStyle, string | undefined> = {
  first: undefined,
  second: "6 4",
  average: "2 3",
};

export interface RadarSeries {
  label: string;
  style: RadarStyle;
  /** One percentile from 0 to 100 for each axis, in the order of the axes. */
  values: number[];
}

interface Props {
  axes: string[];
  series: RadarSeries[];
  description: string;
}

const WIDTH = 348;
const HEIGHT = 292;
const CENTRE_X = WIDTH / 2;
const CENTRE_Y = 148;
const RADIUS = 104;
const LINE_HEIGHT = 14;
const POINT_SIZE = 7;

/** The first axis points straight up and the others follow clockwise. */
function angleOf(axis: number, axisCount: number): number {
  return (2 * Math.PI * axis) / axisCount - Math.PI / 2;
}

function pointAt(percentile: number, angle: number): { x: number; y: number } {
  const distance = (RADIUS * percentile) / 100;
  return { x: CENTRE_X + distance * Math.cos(angle), y: CENTRE_Y + distance * Math.sin(angle) };
}

function outline(values: number[]): string {
  return values
    .map((value, axis) => pointAt(value, angleOf(axis, values.length)))
    .map(({ x, y }) => `${x.toFixed(1)},${y.toFixed(1)}`)
    .join(" ");
}

/** Writes an axis name outside the chart, one word to a line. */
function AxisName({ name, angle }: { name: string; angle: number }) {
  const words = name.split(" ");
  const across = Math.cos(angle);
  const down = Math.sin(angle);
  const x = CENTRE_X + (RADIUS + 10) * across;
  // Names above the chart grow upwards and names below it grow downwards.
  const extraHeight = (words.length - 1) * LINE_HEIGHT;
  const firstLine = CENTRE_Y + (RADIUS + 10) * down + 4 + 4 * down - (extraHeight * (1 - down)) / 2;
  const isUpright = Math.abs(across) < 0.01;
  const anchor = isUpright ? "middle" : across > 0 ? "start" : "end";
  return (
    <text className="chart-name" textAnchor={anchor}>
      {words.map((word, line) => (
        <tspan key={word} x={x} y={firstLine + line * LINE_HEIGHT}>
          {word}
        </tspan>
      ))}
    </text>
  );
}

function SeriesOutline({ axes, series }: { axes: string[]; series: RadarSeries }) {
  const color = RADAR_COLORS[series.style];
  const shown = useGlide(series.values);
  return (
    <g stroke={color} strokeWidth={2}>
      <polygon
        points={outline(shown)}
        fill={color}
        fillOpacity={series.style === "first" ? 0.12 : 0}
        strokeDasharray={RADAR_DASHES[series.style]}
      />
      {series.values.map((value, axis) => {
        const { x, y } = pointAt(shown[axis] ?? value, angleOf(axis, axes.length));
        const name = <title>{`${series.label}, ${axes[axis]}: ${value}`}</title>;
        return series.style === "second" ? (
          <rect
            key={axes[axis]}
            className="radar-hollow"
            x={x - POINT_SIZE / 2}
            y={y - POINT_SIZE / 2}
            width={POINT_SIZE}
            height={POINT_SIZE}
          >
            {name}
          </rect>
        ) : (
          <circle key={axes[axis]} cx={x} cy={y} r={series.style === "first" ? POINT_SIZE / 2 : 2} fill={color}>
            {name}
          </circle>
        );
      })}
    </g>
  );
}

/** The line and point of one outline, for the key. */
export function LineKey({ style }: { style: RadarStyle }) {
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

/** Shows percentiles on spokes, from 0 in the middle to 100 at the edge. */
export function Radar({ axes, series, description }: Props) {
  const rings = ticksBetween(25, 100, 25);
  return (
    <svg className="chart radar" role="img" aria-label={description} viewBox={`0 0 ${WIDTH} ${HEIGHT}`}>
      {rings.map((ring) => (
        <polygon
          key={ring}
          className={ring === 50 ? "radar-middle" : "chart-grid"}
          points={outline(axes.map(() => ring))}
          fill="none"
        />
      ))}
      {axes.map((name, axis) => {
        const angle = angleOf(axis, axes.length);
        const edge = pointAt(100, angle);
        return (
          <g key={name}>
            <line className="chart-grid" x1={CENTRE_X} y1={CENTRE_Y} x2={edge.x} y2={edge.y} />
            <AxisName name={name} angle={angle} />
          </g>
        );
      })}
      {/* By place, so that the outline moves when it shows someone else. */}
      {series.map((one, place) => (
        <SeriesOutline key={place} axes={axes} series={one} />
      ))}
      {rings.map((ring) => (
        <text key={ring} className="chart-tick" x={CENTRE_X + 5} y={pointAt(ring, -Math.PI / 2).y + 11}>
          {ring}
        </text>
      ))}
    </svg>
  );
}
