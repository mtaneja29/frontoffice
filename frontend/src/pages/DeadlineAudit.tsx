import { useEffect, useState } from "react";
import { fetchAudit } from "../api/client";
import type { Audit, Scenario, ScenarioKind, TeamAudit } from "../api/types";
import { LineupTable } from "../components/LineupTable";
import { ModelScores } from "../components/ModelScores";
import { SearchRules } from "../components/SearchRules";
import { TeamPanel } from "../components/TeamPanel";
import { formatDate, formatSeason } from "../format";

function versionOf(team: TeamAudit, kind: ScenarioKind): Scenario | undefined {
  return team.scenarios.find((scenario) => scenario.kind === kind);
}

function winsChange(team: TeamAudit, kind: ScenarioKind): number {
  return versionOf(team, kind)?.wins_change ?? 0;
}

function changeInWords(team: TeamAudit): string {
  const change = winsChange(team, "actual");
  return `about ${Math.abs(change).toFixed(1)} ${change >= 0 ? "more" : "fewer"} wins for the ${team.name}`;
}

function alternativesInWords(teams: TeamAudit[]): string {
  const best = Math.max(...teams.map((team) => winsChange(team, "alternative")));
  if (best <= 0) return "No alternative was found that helped either team without weakening its partner.";
  if (best < 0.5) {
    return `Neither team had much of an alternative: the best found that did not weaken the partner was worth ${best.toFixed(1)} wins.`;
  }
  return `The best alternative found that did not weaken the partner was worth ${best.toFixed(1)} wins.`;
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
    const actual = versionOf(team, "actual");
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

  const byChange = [...audit.teams].sort((a, b) => winsChange(b, "actual") - winsChange(a, "actual"));
  const axis = winsAxis(audit.teams);

  return (
    <>
      <div className="page-title">
        <h1>{audit.title}</h1>
        <p className="trade-date">{formatDate(audit.trade_date)}</p>
        <p className="finding">
          With the trade, the model estimates {byChange.map(changeInWords).join(" and ")} by the end of the{" "}
          {formatSeason(audit.season)} season. {alternativesInWords(audit.teams)}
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
            all of them. At least four in five fall inside the wins range. Differences are worked out before rounding.
          </li>
          <li>
            The wins range covers luck in the games. The 90% ratings range shows how the change moves when the value of
            each statistic is learned again 100 times from random samples of the same past games. Neither covers
            mistakes in projected minutes or changes in how a player performs, so both are too narrow.
          </li>
          <li>
            Each alternative was picked because it scored best, so its gain is probably overstated. The real trade was
            not picked that way.
          </li>
          <li>Playoff chances split equal records at random, because the real tie-breaks are not modelled.</li>
          <MissedRange teams={audit.teams} />
          {audit.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
          {audit.includes_draft_picks && (
            <li>
              Draft picks changed hands too. They have no effect on this season, so they are not valued here. They are
              often what a team wants in return for getting weaker now.
            </li>
          )}
          <li>This is a comparison of model estimates. It does not show that either front office was right or wrong.</li>
        </ul>
      </section>

      <SearchRules teams={byChange} />

      <section>
        <h2>Who plays in each version</h2>
        <p className="section-intro">
          Projected minutes a game, allowing for how often each player appears. Everyone's usual minutes are scaled to
          fit the 240 a team has. Rating is points per 48 minutes above an average minute in the league. It is learned
          from box scores, so it says little about defence.
        </p>
        <div className="lineups">
          {byChange.map((team) => (
            <LineupTable key={team.abbreviation} team={team} snapshotDate={audit.trade_date} />
          ))}
        </div>
      </section>

      <ModelScores backtest={audit.backtest} />
    </>
  );
}
