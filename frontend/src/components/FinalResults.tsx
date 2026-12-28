import { useState } from "react";
import type { FinalScore, FinalTest } from "../api/types";
import { formatCount, formatSeason, formatSeasons, formatSigned } from "../format";
import { againstEloInWords, byLogLoss, lowestInWords, othersInWords, OUR_MODEL } from "../verdicts";
import { MODEL_LABELS, ModelScores } from "./ModelScores";

function Gap({ model }: { model: FinalScore }) {
  if (model.name === OUR_MODEL) return "\u2013";
  const { mean, low, high } = model.log_loss_above_chosen;
  return (
    <>
      {formatSigned(mean, 4)}
      <span className="cell-detail">
        {formatSigned(low, 4)}&nbsp;to {formatSigned(high, 4)}
      </span>
    </>
  );
}

function SeasonScores({ test }: { test: FinalTest }) {
  return (
    <table>
      <caption>Winners picked in each season, with log loss below</caption>
      <thead>
        <tr>
          <th scope="col">Model</th>
          {test.seasons.map((season) => (
            <th key={season} scope="col" className="numeric">
              {formatSeason(season)}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {byLogLoss(test.models).map((model) => (
          <tr key={model.name} className={model.name === OUR_MODEL ? "our-model" : undefined}>
            <th scope="row">{MODEL_LABELS[model.name]}</th>
            {test.seasons.map((season) => {
              const scores = model.by_season[season];
              return (
                <td key={season} className="numeric">
                  {scores ? <span className="winners-picked">{(scores.accuracy * 100).toFixed(2)}%</span> : "\u2013"}
                  {scores && <span className="cell-detail">{scores.log_loss.toFixed(4)}</span>}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function FinalResults({ test }: { test: FinalTest }) {
  const [showsSeasons, setShowsSeasons] = useState(false);
  const source = `${formatCount(test.games)} games, ${formatSeasons(test.seasons)}. Statistics: NBA.com.`;
  return (
    <section className="model-section side-by-side">
      <div>
        <h2>Can it pick winners?</h2>
        <p className="section-intro">
          This is the final test. These three seasons were kept back until the model was finished, then used once, so
          it could not have learned the answers.
        </p>
        <p className="section-intro">
          The main question was set beforehand: does our model beat Elo, which only looks at past results?{" "}
          <strong>{againstEloInWords(test.models)}</strong>
        </p>
        <p className="section-intro">
          {othersInWords(test.models)} {lowestInWords(test.models)}
        </p>
      </div>
      <div className="final-tables">
        <div className="table-scroll score-table">
          <ModelScores
            models={test.models}
            lastHeading="Gap to our model"
            lastCell={(model) => <Gap model={model} />}
          />
          <p className="source">
            Log loss scores the chances each model gave, and lower is better. The list runs from best to worst. The gap
            is in log loss, with its 90% range below it, and above zero is worse than our model. {source}
          </p>
        </div>
        <button
          type="button"
          className="plain-button"
          aria-expanded={showsSeasons}
          onClick={() => setShowsSeasons(!showsSeasons)}
        >
          {showsSeasons ? "Hide each season" : "Show each season"}
        </button>
        {showsSeasons && (
          <div className="table-scroll score-table">
            <SeasonScores test={test} />
          </div>
        )}
        <p className="source">
          <a href="https://github.com/mtaneja29/frontoffice/blob/main/docs/FINAL_TEST.md">
            The rules for reading this test
          </a>{" "}
          were written before it was run.
        </p>
      </div>
    </section>
  );
}
