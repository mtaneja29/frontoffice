import { percentAlong, ticksBetween } from "./scale";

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
  marker?: { label: string; value: number };
  description: string;
}

const ROW_HEIGHT = 30;
const TOP = 22;

export function DotInterval({ rows, min, max, marker, description }: Props) {
  const x = (value: number) => `${percentAlong(value, min, max)}%`;
  const bottom = TOP + rows.length * ROW_HEIGHT;
  return (
    <svg className="chart" role="img" aria-label={description} height={bottom + 22}>
      {ticksBetween(min, max, 5).map((tick) => (
        <g key={tick}>
          <line className="chart-grid" x1={x(tick)} x2={x(tick)} y1={TOP} y2={bottom} />
          <text className="chart-tick" x={x(tick)} y={bottom + 16} textAnchor="middle">
            {tick}
          </text>
        </g>
      ))}
      {marker && (
        <g>
          <line className="chart-marker" x1={x(marker.value)} x2={x(marker.value)} y1={TOP - 4} y2={bottom} />
          <text className="chart-label" x={x(marker.value)} y={12} textAnchor="middle">
            {marker.label}
          </text>
        </g>
      )}
      {rows.map((row, index) => {
        const y = TOP + ROW_HEIGHT * (index + 0.5);
        return (
          <g key={row.label}>
            <line x1={x(row.low)} x2={x(row.high)} y1={y} y2={y} stroke={row.color} strokeWidth={3} />
            <circle cx={x(row.value)} cy={y} r={6} fill={row.color} />
          </g>
        );
      })}
    </svg>
  );
}
