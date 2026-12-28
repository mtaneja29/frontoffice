import { formatNumber } from "../format";
import { percentAlong, tickAnchor, ticksBetween } from "./scale";

export interface IntervalRow {
  label: string;
  color: string;
  value: number;
  low: number;
  high: number;
}

interface Props {
  rows: IntervalRow[];
  min: number;
  max: number;
  step?: number;
  marker?: { label: string; value: number };
  /** Writes each row's name and numbers above it, to this many decimals. Without it, add a key. */
  labelDecimals?: number;
  description: string;
}

const ROW_HEIGHT = 30;
const LABEL_HEIGHT = 18;
const TOP = 22;
const LINE_WIDTH = 4;

/** Keeps a label near either edge from running outside the chart. */
function anchorAt(value: number, min: number, max: number): "start" | "middle" | "end" {
  const along = percentAlong(value, min, max);
  if (along < 20) return "start";
  return along > 80 ? "end" : "middle";
}

export function DotInterval({ rows, min, max, step = 5, marker, labelDecimals, description }: Props) {
  const x = (value: number) => `${percentAlong(value, min, max)}%`;
  const labelHeight = labelDecimals === undefined ? 0 : LABEL_HEIGHT;
  const rowHeight = ROW_HEIGHT + labelHeight;
  const bottom = TOP + rows.length * rowHeight;
  return (
    <svg className="chart" role="img" aria-label={description} height={bottom + 22}>
      {ticksBetween(min, max, step).map((tick) => (
        <g key={tick}>
          <line className="chart-grid" x1={x(tick)} x2={x(tick)} y1={TOP} y2={bottom} />
          <text className="chart-tick" x={x(tick)} y={bottom + 16} textAnchor={tickAnchor(tick, min, max)}>
            {formatNumber(tick, 0)}
          </text>
        </g>
      ))}
      {marker && (
        <g>
          <line className="chart-marker" x1={x(marker.value)} x2={x(marker.value)} y1={TOP - 4} y2={bottom} />
          <text className="chart-label" x={x(marker.value)} y={12} textAnchor={anchorAt(marker.value, min, max)}>
            {marker.label}
          </text>
        </g>
      )}
      {rows.map((row, index) => {
        const top = TOP + rowHeight * index;
        const y = top + labelHeight + ROW_HEIGHT / 2;
        return (
          // By place, so that a row moves when it shows someone else.
          <g key={index} className="interval-row">
            {labelDecimals !== undefined && (
              <>
                <text className="chart-name" x="0%" y={top + 16}>
                  {row.label}
                </text>
                <text className="chart-label" x="100%" y={top + 16} textAnchor="end">
                  {formatNumber(row.value, labelDecimals)} ({formatNumber(row.low, labelDecimals)} to{" "}
                  {formatNumber(row.high, labelDecimals)})
                </text>
              </>
            )}
            {/* A thin box, because browsers cannot animate the ends of a line. */}
            <rect
              x={x(row.low)}
              y={y - LINE_WIDTH / 2}
              width={`${percentAlong(row.high, min, max) - percentAlong(row.low, min, max)}%`}
              height={LINE_WIDTH}
              fill={row.color}
            />
            <circle cx={x(row.value)} cy={y} r={6} fill={row.color} />
          </g>
        );
      })}
    </svg>
  );
}
