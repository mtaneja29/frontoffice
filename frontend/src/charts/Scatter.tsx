import { percentAlong, ticksBetween } from "./scale";

export interface ScatterPoint {
  x: number;
  y: number;
  label: string;
}

interface Props {
  points: ScatterPoint[];
  color: string;
  /** Both axes share one scale, so equal values sit on the diagonal. */
  min: number;
  max: number;
  step: number;
  xLabel: string;
  yLabel: string;
  description: string;
}

const TOP = 24;
const PLOT_HEIGHT = 260;

export function Scatter({ points, color, min, max, step, xLabel, yLabel, description }: Props) {
  const x = (value: number) => `${percentAlong(value, min, max)}%`;
  const y = (value: number) => TOP + PLOT_HEIGHT * (1 - percentAlong(value, min, max) / 100);
  return (
    <svg className="chart scatter" role="img" aria-label={description} height={y(min) + 44}>
      {ticksBetween(min, max, step).map((tick) => (
        <g key={tick}>
          <line className="chart-grid" x1={x(tick)} x2={x(tick)} y1={y(max)} y2={y(min)} />
          <line className="chart-grid" x1="0%" x2="100%" y1={y(tick)} y2={y(tick)} />
          <text className="chart-tick" x={x(tick)} y={y(min) + 16} textAnchor="middle">
            {tick}
          </text>
          <text className="chart-tick" x="0%" dx={-8} y={y(tick) + 4} textAnchor="end">
            {tick}
          </text>
        </g>
      ))}
      <line className="chart-marker" x1={x(min)} y1={y(min)} x2={x(max)} y2={y(max)} />
      <text className="chart-name" x="0%" dx={-28} y={12}>
        {yLabel}
      </text>
      <text className="chart-name" x="100%" y={y(min) + 36} textAnchor="end">
        {xLabel}
      </text>
      {points.map((point) => (
        <circle key={point.label} cx={x(point.x)} cy={y(point.y)} r={5} fill={color}>
          <title>{point.label}</title>
        </circle>
      ))}
    </svg>
  );
}
