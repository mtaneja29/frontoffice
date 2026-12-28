/** What the technical words on the model report mean, in the order a reader meets them. */
export function Terms() {
  return (
    <section className="reading-notes terms">
      <h2>What the terms mean</h2>
      <dl>
        <div>
          <dt>Winners picked</dt>
          <dd>
            Also called accuracy. How often the team given the better chance went on to win. Tossing a coin gets about
            50%.
          </dd>
        </div>
        <div>
          <dt>Log loss</dt>
          <dd>
            A score for the chances, not just the picks. Saying 90% and being wrong costs far more than saying 55% and
            being wrong. Lower is better. Calling every game 50-50 scores 0.6931.
          </dd>
        </div>
        <div>
          <dt>90% range</dt>
          <dd>
            How far a number could move by luck. We draw the same games or trades again at random, many times, and keep
            the middle 90% of the answers. If the range of a gap includes zero, there may be no real gap.
          </dd>
        </div>
        <div>
          <dt>Ridge regression</dt>
          <dd>
            The method behind our model. It learns how many points each box-score event is worth, and holds the values
            back from extremes that would only fit the past.
          </dd>
        </div>
        <div>
          <dt>Elo</dt>
          <dd>
            A rating that rises with every win and falls with every loss, first made for chess. It does not know who is
            on a team, so it cannot judge a trade.
          </dd>
        </div>
        <div>
          <dt>Game Score</dt>
          <dd>A published formula that adds up a player's box score. Nothing in it is learned from our games.</dd>
        </div>
        <div>
          <dt>XGBoost</dt>
          <dd>
            A popular machine learning method, also called boosted trees. It adds up many small yes-or-no rules, each
            one correcting the ones before. It had the same inputs as our model and the Game Score total.
          </dd>
        </div>
        <div>
          <dt>Baseline</dt>
          <dd>
            Something simple to beat. Home team only is the simplest here: it gives every home team the same chance, so
            it always picks the home team.
          </dd>
        </div>
      </dl>
    </section>
  );
}
