import { useState, type PointerEvent, type ReactNode } from "react";
import type { HistogramSeries } from "./Histogram";
import { percentAlong } from "./scale";

interface Props {
  /** Whose wins these are, for screen readers. */
  name: string;
  series: HistogramSeries[];
  min: number;
  max: number;
  /** The chart. It stays as it is while the reader moves along it. */
  children: ReactNode;
}

function mostCommon({ bars }: HistogramSeries): number {
  return bars.reduce((best, bar) => (bar.share > best.share ? bar : best)).value;
}

function shareAt({ bars }: HistogramSeries, wins: number): string {
  const share = bars.find((bar) => bar.value === wins)?.share ?? 0;
  if (share > 0 && share < 0.0005) return "<0.1%";
  // One decimal, because 10.9% and 11.0% would round to the same whole number.
  return `${(share * 100).toFixed(1)}%`;
}

/** Names the share of seasons at one win total, chosen with a mouse, a finger or the arrow keys. */
export function WinReadout({ name, series, min, max, children }: Props) {
  const [chosen, setChosen] = useState<number | null>(null);
  const [first] = series;
  // The axis leaves an empty place at each end, so that no bar touches the edge.
  const clamp = (wins: number) => Math.min(Math.max(wins, min + 1), max - 1);
  const wins = clamp(chosen ?? (first ? mostCommon(first) : min));
  const shares = series.map((one) => ({ label: one.label, color: one.color, share: shareAt(one, wins) }));
  const follow = ({ clientX, currentTarget }: PointerEvent<HTMLDivElement>) => {
    const { left, width } = currentTarget.getBoundingClientRect();
    setChosen(clamp(Math.round(min + ((clientX - left) / width) * (max - min))));
  };

  return (
    <>
      <div className="win-readout-chart" onPointerDown={follow} onPointerMove={follow}>
        <div
          className="win-readout-band"
          style={{ left: `${percentAlong(wins - 0.5, min, max)}%`, width: `${100 / (max - min)}%` }}
        />
        {children}
        <input
          type="range"
          aria-label={`Win total to read, ${name}`}
          aria-valuetext={`${wins} wins. ${shares.map(({ label, share }) => `${label}: ${share} of seasons`).join(". ")}`}
          min={min + 1}
          max={max - 1}
          value={wins}
          onChange={(event) => setChosen(Number(event.target.value))}
        />
      </div>
      <p className="win-readout" aria-hidden="true">
        <span>
          <span className="number">{wins}</span> wins:
        </span>
        {shares.map(({ label, color, share }) => (
          <span key={label}>
            <span className="swatch" style={{ background: color }} />
            {label} <span className="number">{share}</span>
          </span>
        ))}
      </p>
    </>
  );
}
