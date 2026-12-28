import type { CSSProperties } from "react";
import type { WinTotal } from "../api/types";
import { percentAlong, ticksBetween } from "./scale";

interface Spread {
  label: string;
  meanWins: number;
  totals: WinTotal[];
}

interface Props {
  /** Drawn as an outline, for comparison. */
  before: Spread;
  /** Drawn as solid bars. */
  after: Spread;
  min: number;
  max: number;
  /** The share that reaches the top. Charts side by side need the same one. */
  tallest?: number;
  description: string;
}

/** Lists the share for every number of wins on the axis, with 0 for totals that never came up. */
function fillGaps(totals: WinTotal[], min: number, max: number): WinTotal[] {
  const shares = new Map(totals.map((total) => [total.wins, total.share]));
  const filled: WinTotal[] = [];
  for (let wins = min + 1; wins < max; wins++) filled.push({ wins, share: shares.get(wins) ?? 0 });
  return filled;
}

function AverageLabel({ spread, className }: { spread: Spread; className: string }) {
  return (
    <p className={className}>
      <strong>{spread.label}</strong>
      <span className="number">{spread.meanWins.toFixed(1)}</span> <span className="average-words">wins on average</span>
    </p>
  );
}

/** Draws two spreads of simulated win totals over each other, one step for each number of wins. */
export function SeasonSpread({ before, after, min, max, tallest, description }: Props) {
  const outline = fillGaps(before.totals, min, max);
  const bars = fillGaps(after.totals, min, max);
  const highest = tallest ?? Math.max(...[...outline, ...bars].map((total) => total.share));
  const topOf = (total: WinTotal) => 1 - total.share / highest;
  // Each step runs from half a win below its total to half a win above it.
  const steps = outline.map((total) => `V ${topOf(total)} H ${total.wins + 0.5}`).join(" ");
  const outlinePath = `M ${min + 0.5} 1 ${steps} V 1`;
  // The lower average goes on the left. Its label ends exactly there, and the other starts at the higher one.
  const labels = [
    { spread: before, className: "before-label" },
    { spread: after, className: "after-label" },
  ].sort((a, b) => a.spread.meanWins - b.spread.meanWins);
  const averages = {
    "--lower-average": `${percentAlong(Math.min(before.meanWins, after.meanWins), min, max)}%`,
    "--higher-average": `${percentAlong(Math.max(before.meanWins, after.meanWins), min, max)}%`,
  } as CSSProperties;

  return (
    <div className="season-spread" role="img" aria-label={description} style={averages}>
      <div className="season-spread-labels">
        {labels.map((label) => (
          <AverageLabel key={label.className} {...label} />
        ))}
      </div>
      {/* Stretched to fit, so one unit across is one win and the full height is the tallest step. */}
      <svg viewBox={`${min} 0 ${max - min} 1`} preserveAspectRatio="none">
        <g className="season-spread-bars">
          {bars.map((total, index) => {
            const topBefore = topOf(outline[index] ?? total);
            const start = {
              "--before-top": `${topBefore}px`,
              "--before-height": `${1 - topBefore}px`,
            } as CSSProperties;
            return (
              <rect
                key={total.wins}
                x={total.wins - 0.44}
                y={topOf(total)}
                width={0.88}
                height={1 - topOf(total)}
                style={start}
              />
            );
          })}
        </g>
        <path className="outline-edge" d={outlinePath} />
        <path d={outlinePath} />
      </svg>
      <div className="season-spread-axis">
        {ticksBetween(min + 1, max - 1, 5).map((tick, index) => (
          <span key={tick} style={{ left: `${percentAlong(tick, min, max)}%` }}>
            {tick}
            {index === 0 && <span className="season-spread-unit">wins</span>}
          </span>
        ))}
      </div>
    </div>
  );
}
