import { useEffect, useState } from "react";
import { fetchAudit } from "../api/client";
import type { Audit, TeamAudit } from "../api/types";
import { LineupTable } from "../components/LineupTable";
import { TeamPanel } from "../components/TeamPanel";
import { formatDate, formatSeason } from "../format";

function changeInWords(team: TeamAudit): string {
  const change = team.change.mean_wins;
  return `about ${Math.abs(change).toFixed(1)} ${change >= 0 ? "more" : "fewer"} wins for the ${team.name}`;
}

/** Leaves one empty win on each side so no dot or bar touches the edge. */
function winsAxis(teams: TeamAudit[]): { min: number; max: number } {
  const totals = teams.flatMap((team) => [
    team.real_wins,
    ...team.scenarios.flatMap((scenario) =>
      scenario.win_totals.filter((total) => total.share >= 0.002).map((total) => total.wins),
    ),
  ]);
  return { min: Math.min(...totals) - 1, max: Math.max(...totals) + 1 };
}

function MissedRange({ teams }: { teams: TeamAudit[] }) {
  const missed = teams.filter((team) => {
    const actual = team.scenarios.find((scenario) => scenario.kind === "actual");
    return actual && (team.real_wins < actual.low_wins || team.real_wins > actual.high_wins);
  });
  return missed.map((team) => (
    <li key={team.abbreviation}>
      The {team.name} really finished with {team.real_wins} wins, outside the range the model gave the real trade.
    </li>
  ));
}

export function DeadlineAudit() {
  const [audit, setAudit] = useState<Audit | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchAudit().then(setAudit, () => setFailed(true));
  }, []);

  if (failed) return <p className="status">The audit did not load. Check your connection and reload the page.</p>;
  if (!audit) return <p className="status">Loading the audit</p>;

  const byChange = [...audit.teams].sort((a, b) => b.change.mean_wins - a.change.mean_wins);
  const { validation_season, validation_games, simple_ratings, home_team_only } = audit.backtest;
  const axis = winsAxis(audit.teams);

  return (
    <>
      <div className="page-title">
        <h1>{audit.title}</h1>
        <p className="trade-date">{formatDate(audit.trade_date)}</p>
        <p className="finding">
          With the trade, the model estimates {byChange.map(changeInWords).join(" and ")} by the end of the{" "}
          {formatSeason(audit.season)} season.
        </p>
      </div>

      <div className="team-panels">
        {byChange.map((team) => (
          <TeamPanel key={team.abbreviation} team={team} snapshotDate={audit.trade_date} axis={axis} />
        ))}
      </div>

      <section className="reading-notes">
        <h2>What to keep in mind</h2>
        <ul>
          <li>
            Each version is {audit.simulated_seasons.toLocaleString("en-GB")} simulated seasons, with the same luck in
            both. At least four in five fall inside the range. Differences are worked out before rounding.
          </li>
          <li>
            The range covers luck in the games, not mistakes in the ratings or projected minutes. Other ways of sharing
            out minutes would change the size of these estimates.
          </li>
          <MissedRange teams={audit.teams} />
          {audit.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
          {audit.includes_draft_picks && (
            <li>Draft picks changed hands too. They have no effect on this season, so they are not valued here.</li>
          )}
          <li>This is a comparison of model estimates. It does not show that either front office was right or wrong.</li>
        </ul>
      </section>

      <section>
        <h2>Who plays in each version</h2>
        <p className="section-intro">
          Projected minutes a game, allowing for how often each player has been available. Rating is a box-score summary
          per 48 minutes, so it says little about defence. Each position keeps the minutes the team already gave it, and players listed at
          two positions count as the first. That can leave a new player with fewer minutes than a coach would give him.
        </p>
        <div className="lineups">
          {byChange.map((team) => (
            <LineupTable key={team.abbreviation} team={team} snapshotDate={audit.trade_date} />
          ))}
        </div>
      </section>

      <section>
        <h2>How good is the model?</h2>
        <p className="section-intro">
          This is an early version with simple ratings. It was fitted on earlier seasons, then scored on{" "}
          {validation_games.toLocaleString("en-GB")} games from {formatSeason(validation_season)} that it had not seen.
        </p>
        <div className="table-scroll">
          <table className="score-table">
            <thead>
              <tr>
                <th scope="col">Prediction</th>
                <th scope="col" className="numeric">
                  Log loss (lower is better)
                </th>
                <th scope="col" className="numeric">
                  Winner picked
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">This model</th>
                <td className="numeric">{simple_ratings.log_loss.toFixed(3)}</td>
                <td className="numeric">{(simple_ratings.accuracy * 100).toFixed(1)}%</td>
              </tr>
              <tr>
                <th scope="row">Always favour the home team</th>
                <td className="numeric">{home_team_only.log_loss.toFixed(3)}</td>
                <td className="numeric">{(home_team_only.accuracy * 100).toFixed(1)}%</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
