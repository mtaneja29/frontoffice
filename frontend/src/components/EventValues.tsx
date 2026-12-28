import type { ModelReport, StatName, StatWeight } from "../api/types";
import { percentAlong } from "../charts/scale";
import { formatSeasons, formatSigned } from "../format";

const EVENT_LABELS: Record<StatName, string> = {
  two_made: "Two-pointer made",
  three_made: "Three-pointer made",
  free_throw_made: "Free throw made",
  field_goal_missed: "Shot missed",
  free_throw_missed: "Free throw missed",
  oreb: "Offensive rebound",
  dreb: "Defensive rebound",
  ast: "Assist",
  stl: "Steal",
  blk: "Block",
  tov: "Turnover",
  pf: "Personal foul",
};

/** A bar from zero to the value, over a thin line for its range. The table gives both as numbers. */
function ValueBar({ weight, min, max }: { weight: StatWeight; min: number; max: number }) {
  const x = (value: number) => `${percentAlong(value, min, max)}%`;
  const start = Math.min(0, weight.points);
  const end = Math.max(0, weight.points);
  return (
    <svg className="value-bar" aria-hidden="true">
      <rect x={x(start)} y={3} width={`${percentAlong(end, min, max) - percentAlong(start, min, max)}%`} height={9} />
      <line className="value-bar-zero" x1={x(0)} x2={x(0)} y1={0} y2={22} />
      <line className="value-bar-range" x1={x(weight.low)} x2={x(weight.high)} y1={17} y2={17} />
    </svg>
  );
}

export function EventValues({ report }: { report: ModelReport }) {
  const weights = [...report.weights].sort((a, b) => b.points - a.points);
  // One scale for every bar, wide enough for every range.
  const min = Math.min(0, ...weights.map((weight) => weight.low));
  const max = Math.max(0, ...weights.map((weight) => weight.high));
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>What did the model learn?</h2>
        <p className="section-intro">
          A box score counts what each player did in a game. Ridge regression worked out how many points of scoring
          margin went with each kind of event. These values are the heart of the model: a player's rating adds up what
          he does over 48 minutes, with each event counted at its value.
        </p>
        <p className="section-intro">
          They are patterns in past games, not proof that the event caused the points. Playing at home is worth another{" "}
          {report.home_advantage.toFixed(1)} points a game.
        </p>
      </div>
      <div className="table-scroll score-table">
        <table>
          <thead>
            <tr>
              <th scope="col">Event</th>
              <th scope="col" className="numeric">
                Points
              </th>
              <th scope="col" className="numeric">
                90% range
              </th>
            </tr>
          </thead>
          <tbody>
            {weights.map((weight) => (
              <tr key={weight.stat}>
                <th scope="row">{EVENT_LABELS[weight.stat]}</th>
                <td className="numeric">
                  <span className="event-value">
                    <ValueBar weight={weight} min={min} max={max} />
                    {formatSigned(weight.points, 2)}
                  </span>
                </td>
                <td className="numeric interval">
                  {formatSigned(weight.low, 2)}&nbsp;to {formatSigned(weight.high, 2)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="source">
          The range shows how far each value moves when it is learned again from random samples of the same games,{" "}
          {formatSeasons(report.train.seasons)}. Statistics: NBA.com.
        </p>
      </div>
    </section>
  );
}
