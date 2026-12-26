import type { CalibrationGroup } from "../api/types";
import { Scatter } from "../charts/Scatter";
import { largestMissInWords } from "../verdicts";

interface Props {
  title: string;
  groups: CalibrationGroup[];
  /** Which games the dots cover, such as "2021-22". */
  period: string;
}

export function CalibrationChart({ title, groups, period }: Props) {
  const points = groups.map((group) => ({
    x: group.predicted * 100,
    y: group.won * 100,
    label: `Given ${(group.predicted * 100).toFixed(0)}%, won ${(group.won * 100).toFixed(0)}% of ${group.games} games`,
  }));
  return (
    <figure className="panel">
      <figcaption>{title}</figcaption>
      <Scatter
        points={points}
        color="var(--blue)"
        min={0}
        max={100}
        step={20}
        xLabel="Chance given to the home team, %"
        yLabel="How often the home team won, %"
        description={`${title}. ${points.map((point) => point.label).join(". ")}.`}
      />
      <p>{largestMissInWords(groups)}</p>
      <p className="source">{period}. Statistics: NBA.com.</p>
    </figure>
  );
}
