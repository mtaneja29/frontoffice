import type { ModelReport, StatName } from "../api/types";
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

export function EventValues({ report }: { report: ModelReport }) {
  const weights = [...report.weights].sort((a, b) => b.points - a.points);
  return (
    <section>
      <h2>What each box-score event is worth</h2>
      <p className="section-intro">
        The model learned how many points of scoring margin went with each event. These are patterns in past games, not
        proof that the event caused the points. Playing at home is worth another {report.home_advantage.toFixed(1)}{" "}
        points a game.
      </p>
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
                <td className="numeric">{formatSigned(weight.points, 2)}</td>
                <td className="numeric">
                  {formatSigned(weight.low, 2)} to {formatSigned(weight.high, 2)}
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
