import type { Audit, ModelName } from "../api/types";
import { formatSeason } from "../format";

const MODEL_LABELS: Record<ModelName, string> = {
  ridge: "Learned box-score weights (used here)",
  elo: "Elo, which knows results but not rosters",
  game_score: "Game Score, a published box-score formula",
  xgboost: "Boosted trees (XGBoost)",
  home_team_only: "Always favour the home team",
};

export function ModelScores({ backtest }: { backtest: Audit["backtest"] }) {
  const { all, later } = backtest.trade_check;
  const models = [...backtest.models].sort((a, b) => a.log_loss - b.log_loss);
  const firstSeason = formatSeason(Math.min(...all.seasons));
  const lastSeason = formatSeason(Math.max(...all.seasons));
  return (
    <section>
      <h2>How good is the model?</h2>
      <p className="section-intro">
        Every model was fitted on earlier seasons, then scored on {backtest.validation_games.toLocaleString("en-GB")}{" "}
        games from {formatSeason(backtest.validation_season)} that it had not seen. That season was also used to choose
        the model, so the winning score is slightly flattering. The top models are close. Elo cannot judge a trade,
        because it does not know who is on a team.
      </p>
      <div className="table-scroll score-table">
        <table>
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col" className="numeric">
                Log loss (lower is better)
              </th>
              <th scope="col" className="numeric">
                Winner picked
              </th>
            </tr>
          </thead>
          <tbody>
            {models.map((model) => (
              <tr key={model.name}>
                <th scope="row">{MODEL_LABELS[model.name]}</th>
                <td className="numeric">{model.log_loss.toFixed(3)}</td>
                <td className="numeric">{(model.accuracy * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>Do its trade estimates come true?</h3>
      <p className="section-intro">
        On average, results moved in line with the estimates. Across {all.team_trades} cases of a team making a trade
        between {firstSeason} and {lastSeason}, scoring margins moved by {all.slope.toFixed(1)} points for each point
        the model predicted, with a 90% range of {all.low.toFixed(1)} to {all.high.toFixed(1)}. On the{" "}
        {later.team_trades} cases from seasons it had not learned from, the range is wider, {later.low.toFixed(1)} to{" "}
        {later.high.toFixed(1)}.
      </p>
      <p className="section-intro">
        Single trades are much harder to call. The model got the direction right in{" "}
        {(all.right_direction * 100).toFixed(0)}% of cases. The {all.team_trades} cases come from {all.team_seasons}{" "}
        team seasons, so some overlap, and injuries and other trades also moved the results.
      </p>
    </section>
  );
}
