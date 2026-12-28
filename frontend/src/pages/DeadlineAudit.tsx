import { useRef } from "react";
import type { Audit, AuditList, AuditSummary, TeamAudit } from "../api/types";
import { useJson } from "../api/useJson";
import { Lineups } from "../components/Lineups";
import { SearchRules } from "../components/SearchRules";
import { SimulationNotes } from "../components/SimulationNotes";
import { TeamPanel } from "../components/TeamPanel";
import { TeamSpreads } from "../components/TeamSpreads";
import { TradePicker } from "../components/TradePicker";
import { Warning } from "../components/Warning";
import { endSentence, formatDate, formatList, formatSeason } from "../format";
import { SMALLEST_SHOWN, byWinsChange, changesInWords, versionOf, winsAxis, winsChange } from "../teamChanges";
import { usePageTitle } from "../usePageTitle";
import { NotFound } from "./NotFound";
import "./audit.css";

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
    <>
      <p className="finding-change">
        With the trade, the model estimates {changesInWords(audit.teams, "actual")} by the end of
        the {formatSeason(audit.season)} season.
      </p>
      <p>{alternativesInWords(audit.teams)}</p>
    </>
  );
}

function AlternativeTrade({ team }: { team: TeamAudit }) {
  const version = versionOf(team, "alternative");
  if (!team.alternative || !version) {
    return <p>No trade was found that follows the rules below and makes the {team.name} stronger.</p>;
  }
  const { partner, sends, gets } = team.alternative;
  return (
    <p>
      <strong>Alternative found:</strong> send {formatList(sends)} to the {partner} for {endSentence(formatList(gets))}
      {version.points_change_low <= 0 && " The gain is too small to tell apart from error in the ratings."}
    </p>
  );
}

function AuditDetails({ audit }: { audit: Audit }) {
  const teams = byWinsChange(audit.teams, "actual");
  const axis = winsAxis(
    teams,
    teams.map((team) => team.real_wins),
  );
  const hasAlternative = teams.some((team) => team.alternative !== null);

  return (
    <>
      <div className="team-panels">
        {teams.map((team) => (
          <TeamPanel
            key={team.abbreviation}
            team={team}
            snapshotDate={audit.trade_date}
            axis={axis}
            realWins={team.real_wins}
          >
            <AlternativeTrade team={team} />
          </TeamPanel>
        ))}
      </div>

      <section className="reading-notes">
        <h2>What to keep in mind</h2>
        <ul>
          {audit.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
          <SimulationNotes simulatedSeasons={audit.simulated_seasons} />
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

      <Lineups teams={teams} snapshotDate={audit.trade_date} />
    </>
  );
}

/** A link to the list would change the address, which is what chooses the page. */
function showTrades(trades: HTMLDetailsElement | null) {
  if (!trades) return;
  const wantsNoMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  trades.open = true;
  trades.scrollIntoView({ behavior: wantsNoMotion ? "auto" : "smooth" });
  trades.querySelector("summary")?.focus({ preventScroll: true });
}

function AuditPage({ list, chosen }: { list: AuditList; chosen: AuditSummary }) {
  const audit = useJson<Audit>(`audits/${chosen.deal_id}.json`);
  const trades = useRef<HTMLDetailsElement>(null);
  usePageTitle(chosen.title);
  return (
    <>
      <div className={audit.status === "failed" ? "stage" : "stage stage-with-chart"}>
        <div className="stage-top">
          <div>
            <h1>{chosen.title}</h1>
            <div className="below-headline">
              <p className="trade-date">
                {formatDate(chosen.trade_date)}
                {chosen.is_development &&
                  ". Worked example: the model was set up using this season, so it is not a test."}
              </p>
              <button type="button" className="plain-button" onClick={() => showTrades(trades.current)}>
                See all {list.audits.length} trades
              </button>
            </div>
          </div>
          <Warning />
        </div>
        {audit.status === "loading" && <p className="spreads-space">Loading the audit</p>}
        {audit.status === "failed" && (
          <p className="audit-failed">This audit did not load. Check your connection and reload the page.</p>
        )}
        {audit.status === "ready" && (
          <TeamSpreads key={chosen.deal_id} teams={byWinsChange(audit.content.teams, "actual")} kind="actual" />
        )}
      </div>
      {audit.status !== "failed" && (
        <div className="audit-finding">{audit.status === "ready" && <Finding audit={audit.content} />}</div>
      )}
      {/* The key folds the list away again on phones once a trade is chosen. */}
      <TradePicker key={chosen.deal_id} list={list} currentId={chosen.deal_id} tradesRef={trades} />
      {audit.status === "ready" && <AuditDetails audit={audit.content} />}
    </>
  );
}

/** With no trade in the address, the page shows the largest estimated effect, not counting the worked example. */
function mostChanged(audits: AuditSummary[]): AuditSummary | undefined {
  const size = (audit: AuditSummary) => audit.teams.reduce((sum, team) => sum + Math.abs(team.wins_change), 0);
  return audits.filter((audit) => !audit.is_development).sort((a, b) => size(b) - size(a))[0];
}

function ListStatus({ message }: { message: string }) {
  usePageTitle("Deadline audit");
  return (
    <>
      <h1>Deadline audit</h1>
      <p className="status">{message}</p>
    </>
  );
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
