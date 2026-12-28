/** Places a value along a chart as a percentage, so charts resize without any script. */
export function percentAlong(value: number, min: number, max: number): number {
  return ((value - min) / (max - min)) * 100;
}

export function ticksBetween(min: number, max: number, step: number): number[] {
  const ticks: number[] = [];
  for (let tick = Math.ceil(min / step) * step; tick <= max; tick += step) ticks.push(tick);
  return ticks;
}

/** Keeps the number at the very end of an axis inside the chart. */
export function tickAnchor(tick: number, min: number, max: number): "middle" | "end" {
  return percentAlong(tick, min, max) > 98 ? "end" : "middle";
}
