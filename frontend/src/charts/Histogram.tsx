import { percentAlong, ticksBetween } from "./scale";

export interface HistogramSeries {
  label: string;
  color: string;
  bars: { value: number; share: number }[];
}

interface Props {
  series: HistogramSeries[];
  min: number;
  max: number;
  description: string;
}

const HEIGHT = 130;

export function Histogram({ series, min, max, description }: Props) {
  const tallest = Math.max(...series.flatMap((one) => one.bars.map((bar) => bar.share)));
  // Each whole number of wins gets a slot, split evenly between the series.
  const slot = 100 / (max - min);
  const barWidth = (slot * 0.8) / series.length;
  return (
    <svg className="chart" role="img" aria-label={description} height={HEIGHT + 22}>
      <line className="chart-axis" x1="0%" x2="100%" y1={HEIGHT} y2={HEIGHT} />
      {series.map((one, index) =>
        one.bars
          .filter((bar) => bar.value > min && bar.value < max)
          .map((bar) => {
            const height = (bar.share / tallest) * (HEIGHT - 4);
            const left = percentAlong(bar.value, min, max) - slot * 0.4 + index * barWidth;
            return (
              <rect
                key={`${one.label}-${bar.value}`}
                x={`${left}%`}
                y={HEIGHT - height}
                width={`${barWidth}%`}
                height={height}
                fill={one.color}
              >
                <title>{`${one.label}: ${bar.value} wins in ${(bar.share * 100).toFixed(1)}% of seasons`}</title>
              </rect>
            );
          }),
      )}
      {ticksBetween(min, max, 5).map((tick) => (
        <text
          key={tick}
          className="chart-tick"
          x={`${percentAlong(tick, min, max)}%`}
          y={HEIGHT + 16}
          textAnchor="middle"
        >
          {tick}
        </text>
      ))}
    </svg>
  );
}
