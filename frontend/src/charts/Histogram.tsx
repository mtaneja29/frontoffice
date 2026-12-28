import { percentAlong, tickAnchor, ticksBetween } from "./scale";
import { WinReadout } from "./WinReadout";

export interface HistogramSeries {
  label: string;
  color: string;
  bars: { value: number; share: number }[];
}

interface Props {
  /** Whose wins these are. */
  name: string;
  series: HistogramSeries[];
  min: number;
  max: number;
  description: string;
}

/** The band behind the chosen total has the same height in styles.css. */
const HEIGHT = 130;

export function Histogram({ name, series, min, max, description }: Props) {
  const tallest = Math.max(...series.flatMap((one) => one.bars.map((bar) => bar.share)));
  // Each whole number of wins gets a slot, split evenly between the series.
  const slot = 100 / (max - min);
  const barWidth = (slot * 0.8) / series.length;
  return (
    <WinReadout name={name} series={series} min={min} max={max}>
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
                />
              );
            }),
        )}
        {ticksBetween(min, max, 5).map((tick) => (
          <text
            key={tick}
            className="chart-tick"
            x={`${percentAlong(tick, min, max)}%`}
            y={HEIGHT + 16}
            textAnchor={tickAnchor(tick, min, max)}
          >
            {tick}
          </text>
        ))}
      </svg>
    </WinReadout>
  );
}
