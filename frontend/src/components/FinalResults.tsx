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
      <caption>Season by season</caption>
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
                  {scores ? scores.log_loss.toFixed(4) : "\u2013"}
                  {scores && <span className="cell-detail">{(scores.accuracy * 100).toFixed(2)}%</span>}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function HowToRead() {
  return (
    <div className="reading-notes">
      <h3>How to read the scores</h3>
      <ul>
        <li>
          Log loss judges the chances a model gives, and punishes confident mistakes most. Lower is better. Calling
          every game 50-50 scores 0.6931.
        </li>
        <li>Winner picked is how often the team given the better chance won.</li>
        <li>Elo rates teams from past results only. It does not know who is on a team, so it cannot judge a trade.</li>
        <li>Game Score is a published formula that adds up a player's box score.</li>
        <li>
          Boosted trees (XGBoost) combine many small decision rules, using the same inputs as our model and the Game
          Score total.
        </li>
        <li>Home team only gives every home team the same chance.</li>
      </ul>
    </div>
  );
}

export function FinalResults({ test }: { test: FinalTest }) {
  const source = `${formatCount(test.games)} games, ${formatSeasons(test.seasons)}. Statistics: NBA.com.`;
  return (
    <section className="model-section side-by-side final-results">
      <div>
        <h2>Final test</h2>
        <p className="section-intro">
          These seasons were kept back until the model was finished, then used once. The main question was set
          beforehand: does our model beat Elo? <strong>{againstEloInWords(test.models)}</strong>{" "}
          {othersInWords(test.models)} {lowestInWords(test.models)}
        </p>
        <p className="section-intro">
          That is about predicting games. What a trade changes was tested too
          {test.trade_check.slope < 0 && (
            <>
              , and <strong>there the model failed</strong>
            </>
          )}
          . The next section has the details.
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
            The gap is in log loss, with its 90% range below it. Above zero is worse than our model. {source}
          </p>
        </div>
        <div className="table-scroll score-table">
          <SeasonScores test={test} />
          <p className="source">
            <a href="https://github.com/mtaneja29/frontoffice/blob/main/docs/FINAL_TEST.md">
              The rules for reading this test
            </a>{" "}
            were written before it was run. Log loss, with the share of winners picked below it. {source}
          </p>
        </div>
      </div>
      <HowToRead />
    </section>
  );
}
