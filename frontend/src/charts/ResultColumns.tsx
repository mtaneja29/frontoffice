import { percentAlong } from "./scale";
import "./result-columns.css";

interface ResultColumn {
  name: string;
  /** From 0 to 1. */
  share: number;
  /** Our own model stands out from what it is compared with. */
  isOurs: boolean;
}

export interface ResultGroup {
  title: string;
  detail: string;
  columns: ResultColumn[];
}

interface Props {
  /** Each group is a different test, so its columns stand apart from the others. */
  groups: ResultGroup[];
  description: string;
}

const COIN_TOSS = 0.5;
/** The share at the top of the chart, which leaves room for a number above the tallest column. */
const TOP_SHARE = 0.9;

function heightOf(share: number): string {
  return `${percentAlong(share, 0, TOP_SHARE)}%`;
}

function Column({ column }: { column: ResultColumn }) {
  // The number goes on the side of the column's top that is away from the coin-toss line.
  const place = column.share < COIN_TOSS ? "result-number result-number-inside" : "result-number";
  const color = column.isOurs ? "var(--bar-accent)" : "var(--bar-gray)";
  return (
    <div className="result-column">
      <div className="result-plot">
        <div className="result-bar" style={{ height: heightOf(column.share), background: color }}>
          <span className={place}>{(column.share * 100).toFixed(0)}%</span>
        </div>
      </div>
      <p className="result-name">{column.name}</p>
    </div>
  );
}

/** Draws shares of right answers as columns against a coin toss. It is always drawn on the dark stage. */
export function ResultColumns({ groups, description }: Props) {
  return (
    <div className="result-columns" role="img" aria-label={description}>
      {groups.map((group) => (
        <div key={group.title} className="result-group">
          <p className="result-caption">
            <strong>{group.title}</strong>
            {group.detail}
          </p>
          <div className="result-row">
            {group.columns.map((column) => (
              <Column key={column.name} column={column} />
            ))}
          </div>
        </div>
      ))}
      <div className="result-plot coin-toss">
        <p style={{ bottom: heightOf(COIN_TOSS) }}>50%, a coin toss</p>
      </div>
    </div>
  );
}
