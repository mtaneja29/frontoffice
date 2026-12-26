import type { ReactNode } from "react";
import type { ModelName, ModelScore } from "../api/types";
import { byLogLoss, OUR_MODEL } from "../verdicts";

export const MODEL_LABELS: Record<ModelName, string> = {
  ridge: "Our model",
  elo: "Elo",
  game_score: "Game Score",
  xgboost: "Boosted trees",
  home_team_only: "Home team only",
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
            Log loss
          </th>
          <th scope="col" className="numeric">
            Winner picked
          </th>
          <th scope="col" className="numeric">
            {lastHeading}
          </th>
        </tr>
      </thead>
      <tbody>
        {byLogLoss(models).map((model) => (
          <tr key={model.name} className={model.name === OUR_MODEL ? "our-model" : undefined}>
            <th scope="row">{MODEL_LABELS[model.name]}</th>
            <td className="numeric">{model.log_loss.toFixed(4)}</td>
            <td className="numeric">{(model.accuracy * 100).toFixed(1)}%</td>
            <td className="numeric">{lastCell(model)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
