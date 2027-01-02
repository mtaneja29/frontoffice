export function HowItWorks() {
  return (
    <section className="landing-section">
      <h2>How it works</h2>
      <ol className="steps">
        <li>
          <h3>Rate every player</h3>
          <p>
            A player’s box scores (points, rebounds, turnovers and so on) become one rating, in points per 48 minutes.
            The league average is 0. A player at +3 has box scores worth 3 points more than average over a full game.
            Only games before the trade count.
          </p>
        </li>
        <li>
          <h3>Build both teams</h3>
          <p>
            The model estimates how many minutes each player will get, with and without the trade, and adds up the
            ratings.
          </p>
        </li>
        <li>
          <h3>Play out the season</h3>
          <p>
            It simulates every game left, then the playoffs, 10,000 times. Every version gets the same luck, so luck has
            almost no part in the gap between them.
          </p>
        </li>
      </ol>
    </section>
  );
}
