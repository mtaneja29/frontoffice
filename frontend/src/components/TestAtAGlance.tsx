import type { FinalTest, ModelName } from "../api/types";
import { ResultColumns } from "../charts/ResultColumns";
import { formatCount, formatSeasons } from "../format";
import { OUR_MODEL } from "../verdicts";
import { MODEL_LABELS } from "./ModelScores";

/** The tables of the model report have the others. */
const SHOWN_FIRST: ModelName[] = [OUR_MODEL, "elo", "home_team_only"];

/** The final test as columns on the edge of the stage, for the model report and the landing page. */
export function TestAtAGlance({ test }: { test: FinalTest }) {
  const { trade_check: trades } = test;
  const picks = SHOWN_FIRST.flatMap((name) => {
    const model = test.models.find((score) => score.name === name);
    return model ? [{ name: MODEL_LABELS[name], share: model.accuracy, isOurs: name === OUR_MODEL }] : [];
  });
  const spoken = picks.map(({ name, share }) => `${name} ${(share * 100).toFixed(0)}%`).join(", ");
  return (
    <ResultColumns
      groups={[
        {
          title: "Picked the winner",
          detail: `${formatCount(test.games)} games, ${formatSeasons(test.seasons)}`,
          columns: picks,
        },
        {
          title: "Got the direction right",
          detail: `${trades.team_trades} cases, each one team in one trade`,
          columns: [{ name: "Trade estimates", share: trades.right_direction, isOurs: true }],
        },
      ]}
      description={`Two tests on seasons kept back until the end. Winner picked, in ${formatCount(test.games)} games: ${spoken}. Direction of a trade's effect right, in ${trades.team_trades} cases: ${(trades.right_direction * 100).toFixed(0)}%. A coin toss would get 50%.`}
    />
  );
}
