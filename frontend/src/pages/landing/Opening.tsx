import type { Audit, Scenario, TeamAudit } from "../../api/types";
import type { Loaded } from "../../api/useJson";
import { SeasonSpread } from "../../charts/SeasonSpread";
import { formatCount, formatDate } from "../../format";
import { SCENARIOS } from "../../scenarios";
import { versionOf } from "../../teamChanges";

const EXAMPLE_TEAM = "CLE";

interface Example {
  audit: Audit;
  team: TeamAudit;
  noTrade: Scenario;
  actual: Scenario;
}

/** Null when the file lacks the team or one of its versions. */
function findExample(audit: Audit): Example | null {
  const team = audit.teams.find((one) => one.abbreviation === EXAMPLE_TEAM);
  const noTrade = team && versionOf(team, "no_trade");
  const actual = team && versionOf(team, "actual");
  return team && noTrade && actual ? { audit, team, noTrade, actual } : null;
}

function spreadOf(version: Scenario) {
  return { label: SCENARIOS[version.kind].label, meanWins: version.mean_wins, totals: version.win_totals };
}

function ExampleChart({ audit, team, noTrade, actual }: Example) {
  return (
    <figure className="example-chart">
      <figcaption>
        <strong>These are estimates, not a forecast.</strong>
        James Harden joined Cleveland on {formatDate(audit.trade_date)}. These are the Cavaliers’ final wins out of 82,
        with the rest of the season simulated {formatCount(audit.simulated_seasons)} times. Taller means that total came
        up more often.
      </figcaption>
      {/* The axis runs from the wins they already had to winning every game left. */}
      <SeasonSpread
        before={spreadOf(noTrade)}
        after={spreadOf(actual)}
        min={team.wins_before - 1}
        max={team.wins_before + team.games_left + 1}
        description={`Spread of final wins. No trade: ${noTrade.mean_wins} wins on average. Real trade: ${actual.mean_wins} wins on average.`}
      />
      <p className="source">
        In our final test, estimates like these did not predict what trades
        changed. Rosters as of {formatDate(audit.trade_date)}. Statistics: NBA.com.
      </p>
    </figure>
  );
}

export function Opening({ audit }: { audit: Loaded<Audit> }) {
  const example = audit.status === "ready" ? findExample(audit.content) : null;
  return (
    <section className="stage opening">
      <div className="opening-text">
        <h1>What if they hadn’t made the trade?</h1>
        <p>
          FrontOffice plays out the rest of an NBA season thousands of times, with a real trade and without it, to
          estimate what the trade changed.
        </p>
        <div className="ways-on">
          <a className="main-button" href="#/audits">
            Explore the trades
          </a>
          <a href="#/lab">Build your own</a>
        </div>
      </div>
      {example ? (
        <ExampleChart {...example} />
      ) : (
        // Holds the space, so that nothing moves when the chart arrives.
        <p className="chart-space">{audit.status !== "loading" && "The example chart did not load."}</p>
      )}
    </section>
  );
}
