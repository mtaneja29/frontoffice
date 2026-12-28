import type { ReactNode } from "react";
import type { ModelName, ModelScore } from "../api/types";
import { byLogLoss, OUR_MODEL } from "../verdicts";

export const MODEL_LABELS: Record<ModelName, string> = {
  ridge: "Our model",
  elo: "Elo",
  game_score: "Game Score",
  xgboost: "XGBoost",
  home_team_only: "Home team only",
};

/** What each one does, in a few words. The terms further down the page say more. */
const MODEL_NOTES: Record<ModelName, string> = {
  ridge: "Ridge regression on box scores",
  elo: "Past results only, like chess",
  game_score: "A published box-score formula",
  xgboost: "Boosted trees on box scores",
  home_team_only: "Always favours the home team",
};

interface Props<Score extends ModelScore> {
  models: Score[];
  lastHeading: string;
  lastCell: (model: Score) => ReactNode;
}

/** Lists the models from best to worst log loss. */
export function ModelScores<Score extends ModelScore>({ models, lastHeading, lastCell }: Props<Score>) {
  return (
    <table>
      <thead>
        <tr>
          <th scope="col">Model</th>
          <th scope="col" className="numeric">
            Winners picked
          </th>
          <th scope="col" className="numeric">
            Log loss
          </th>
          <th scope="col" className="numeric">
            {lastHeading}
          </th>
        </tr>
      </thead>
      <tbody>
        {byLogLoss(models).map((model) => (
          <tr key={model.name} className={model.name === OUR_MODEL ? "our-model" : undefined}>
            <th scope="row">
              {MODEL_LABELS[model.name]} <span className="model-note">{MODEL_NOTES[model.name]}</span>
            </th>
            <td className="numeric winners-picked">{(model.accuracy * 100).toFixed(2)}%</td>
            <td className="numeric">{model.log_loss.toFixed(4)}</td>
            <td className="numeric">{lastCell(model)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
