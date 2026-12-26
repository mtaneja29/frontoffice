import type { Audit, AuditList, AuditSummary, ModelReport, Scenario, ScenarioKind, TeamAudit } from "../api/types";
import { useJson } from "../api/useJson";
import { LineupTable } from "../components/LineupTable";
import { SearchRules } from "../components/SearchRules";
import { TeamPanel } from "../components/TeamPanel";
import { TradePicker } from "../components/TradePicker";
import { formatCount, formatDate, formatSeason, formatSeasons } from "../format";
import { usePageTitle } from "../usePageTitle";
import { NotFound } from "./NotFound";

/** Changes smaller than this would be shown as 0.0 wins. */
const SMALLEST_SHOWN = 0.05;

function versionOf(team: TeamAudit, kind: ScenarioKind): Scenario | undefined {
  return team.scenarios.find((scenario) => scenario.kind === kind);
}

function winsChange(team: TeamAudit, kind: ScenarioKind): number {
  return versionOf(team, kind)?.wins_change ?? 0;
}

function changeInWords(team: TeamAudit): string {
  const change = winsChange(team, "actual");
  if (Math.abs(change) < SMALLEST_SHOWN) return `almost no change for the ${team.name}`;
  return `about ${Math.abs(change).toFixed(1)} ${change >= 0 ? "more" : "fewer"} wins for the ${team.name}`;
}

function alternativesInWords(teams: TeamAudit[]): string {
  const found = teams.filter((team) => team.alternative !== null);
  if (found.length === 0) return "No alternative was found that helped either team without weakening its partner.";
  const best = Math.max(...found.map((team) => winsChange(team, "alternative")));
  if (best < SMALLEST_SHOWN) return "The alternatives found were worth almost nothing in wins.";
  if (best < 0.5) {
    return `Neither team had much of an alternative: the best found that did not weaken the partner was worth ${best.toFixed(1)} wins.`;
  }
  return `The best alternative found that did not weaken the partner was worth ${best.toFixed(1)} wins.`;
}

function byWinsChange(teams: TeamAudit[]): TeamAudit[] {
  return [...teams].sort((a, b) => winsChange(b, "actual") - winsChange(a, "actual"));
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

function LaterTrades({ teams }: { teams: TeamAudit[] }) {
  return teams
    .filter((team) => team.later_trades > 0)
    .map((team) => (
      <li key={team.abbreviation}>
        The {team.name} made {team.later_trades} other {team.later_trades === 1 ? "trade" : "trades"} that day or
        later. Those are left out of every version, so the team's real finish is not a fair test of this one.
      </li>
    ));
}

function Finding({ audit }: { audit: Audit }) {
  return (
    <p className="finding">
      With the trade, the model estimates {byWinsChange(audit.teams).map(changeInWords).join(" and ")} by the end of
      the {formatSeason(audit.season)} season. {alternativesInWords(audit.teams)}
    </p>
  );
}

/** Says how trade estimates did in the final test, next to every one of them. */
function Warning() {
  const report = useJson<ModelReport>("model_report.json");
  const test = report.status === "ready" ? report.content.final_test : null;
  return (
    <p className="warning">
      <strong>Do not read this as a forecast.</strong>{" "}
      {test
        ? `We tested estimates like these on ${test.trade_check.team_trades} cases from ${formatSeasons(test.seasons)}, and they failed: only ${(test.trade_check.right_direction * 100).toFixed(0)}% got the direction right.`
        : "Estimates like these failed our final test."}{" "}
      The <a href="#/model">model report</a> has the details.
    </p>
  );
}

function AuditDetails({ audit }: { audit: Audit }) {
  const teams = byWinsChange(audit.teams);
  const axis = winsAxis(teams);
  const hasAlternative = teams.some((team) => team.alternative !== null);

  return (
    <>
      <div className="team-panels">
        {teams.map((team) => (
          <TeamPanel key={team.abbreviation} team={team} snapshotDate={audit.trade_date} axis={axis} />
        ))}
      </div>

      <section className="reading-notes">
        <h2>What to keep in mind</h2>
        <ul>
          {audit.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
          <li>
            Each version is {formatCount(audit.simulated_seasons)} simulated seasons, with the same luck in all of
            them. At least four in five fall inside the wins range. Differences are worked out before rounding.
          </li>
          <li>
            In each simulated season every team also turns out a little better or worse than expected, as injuries and
            form change. The size of that drift comes from past seasons, so the wins range covers it as well as luck in
            the games. The <a href="#/model">model report</a> shows how often the range has held.
          </li>
          <li>
            The 90% ratings range shows how the change moves when the value of each statistic is learned again 100 times
            from random samples of the same past games. It does not cover mistakes in projected minutes or changes in how
            a player performs, so it is too narrow.
          </li>
          {hasAlternative && (
            <li>
              Each alternative was picked because it scored best, so its gain is probably overstated. The real trade
              was not picked that way.
            </li>
          )}
          <li>Playoff chances split equal records at random, because the real tie-breaks are not modelled.</li>
          <MissedRange teams={teams} />
          <LaterTrades teams={teams} />
          {audit.includes_draft_picks && (
            <li>
              Draft picks changed hands too. They have no effect on this season, so they are not valued here. They are
              often what a team wants in return for getting weaker now.
            </li>
          )}
          <li>This is a comparison of model estimates. It does not show that either front office was right or wrong.</li>
        </ul>
      </section>

      <SearchRules teams={teams} />

      <section>
        <h2>Who plays in each version</h2>
        <p className="section-intro">
          Projected minutes a game, allowing for how often each player appears. Everyone's usual minutes are scaled to
          fit the 240 a team has. Rating is points per 48 minutes above an average minute in the league. It is learned
          from box scores, so it says little about defence.
        </p>
        <div className="lineups">
          {teams.map((team) => (
            <LineupTable key={team.abbreviation} team={team} snapshotDate={audit.trade_date} />
          ))}
        </div>
      </section>
    </>
  );
}

function AuditPage({ list, chosen }: { list: AuditList; chosen: AuditSummary }) {
  const audit = useJson<Audit>(`audits/${chosen.deal_id}.json`);
  usePageTitle(chosen.title);
  return (
    <>
      <div className="audit-top">
        <div className="page-title">
          <h1>{chosen.title}</h1>
          <p className="trade-date">
            {formatDate(chosen.trade_date)}
            {chosen.is_development && ". Worked example: the model was set up using this season, so it is not a test."}
          </p>
          {audit.status === "ready" && <Finding audit={audit.content} />}
          {audit.status === "ready" && <Warning />}
          {audit.status === "loading" && <p className="finding">Loading the audit</p>}
          {audit.status === "failed" && (
            <p className="finding">This audit did not load. Check your connection and reload the page.</p>
          )}
        </div>
        {/* The key folds the list away again on small screens once a trade is chosen. */}
        <TradePicker key={chosen.deal_id} list={list} currentId={chosen.deal_id} />
      </div>
      {audit.status === "ready" && <AuditDetails audit={audit.content} />}
    </>
  );
}

/** The site opens on the trade with the largest estimated effect, not counting the worked example. */
function mostChanged(audits: AuditSummary[]): AuditSummary | undefined {
  const size = (audit: AuditSummary) => audit.teams.reduce((sum, team) => sum + Math.abs(team.wins_change), 0);
  return audits.filter((audit) => !audit.is_development).sort((a, b) => size(b) - size(a))[0];
}

function ListStatus({ message }: { message: string }) {
  usePageTitle("Deadline audit");
  return <p className="status">{message}</p>;
}

export function DeadlineAudit({ dealId }: { dealId: string | null }) {
  const list = useJson<AuditList>("audits.json");
  if (list.status === "loading") return <ListStatus message="Loading the audits" />;
  if (list.status === "failed") {
    return <ListStatus message="The list of audits did not load. Check your connection and reload the page." />;
  }

  const { audits } = list.content;
  const chosen = dealId === null ? mostChanged(audits) : audits.find((audit) => audit.deal_id === dealId);
  if (!chosen) return <NotFound title="Trade not found" message="There is no audit of this trade." />;
  return <AuditPage list={list.content} chosen={chosen} />;
}
