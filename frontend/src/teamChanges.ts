import type { AuditSummary, Scenario, ScenarioKind, WhatIfTeam } from "./api/types";
import { formatList } from "./format";

/** Changes smaller than this would be shown as 0.0 wins. */
export const SMALLEST_SHOWN = 0.05;

export function versionOf(team: WhatIfTeam, kind: ScenarioKind): Scenario | undefined {
  return team.scenarios.find((scenario) => scenario.kind === kind);
}

export function winsChange(team: WhatIfTeam, kind: ScenarioKind): number {
  return versionOf(team, kind)?.wins_change ?? 0;
}

/** Puts the team that gains the most wins first. */
export function byWinsChange<Team extends WhatIfTeam>(teams: Team[], kind: ScenarioKind): Team[] {
  return [...teams].sort((a, b) => winsChange(b, kind) - winsChange(a, kind));
}

/** Puts the trades with the largest estimated effect first, whichever way it went. Leaves out the worked example. */
export function byTotalChange(audits: AuditSummary[]): AuditSummary[] {
  const size = (audit: AuditSummary) => audit.teams.reduce((sum, team) => sum + Math.abs(team.wins_change), 0);
  return audits.filter((audit) => !audit.is_development).sort((a, b) => size(b) - size(a));
}

function changeInWords(team: WhatIfTeam, kind: ScenarioKind): string {
  const change = winsChange(team, kind);
  if (Math.abs(change) < SMALLEST_SHOWN) return `almost no change for the ${team.name}`;
  return `about ${Math.abs(change).toFixed(1)} ${change >= 0 ? "more" : "fewer"} wins for the ${team.name}`;
}

/** Says what one version does to both teams. */
export function changesInWords(teams: WhatIfTeam[], kind: ScenarioKind): string {
  return byWinsChange(teams, kind)
    .map((team) => changeInWords(team, kind))
    .join(" and ");
}

/** Points out the teams whose ratings range includes no change at all. Empty when there are none. */
export function unclearInWords(teams: WhatIfTeam[], kind: ScenarioKind): string {
  const unclear = teams.filter((team) => {
    const version = versionOf(team, kind);
    return version && version.points_change_low <= 0 && version.points_change_high >= 0;
  });
  if (unclear.length === 0) return "";
  if (unclear.length === teams.length) return "Both changes are too small to tell apart from error in the ratings.";
  const names = formatList(unclear.map((team) => `the ${team.name}`));
  return `The change for ${names} is too small to tell apart from error in the ratings.`;
}

/** Leaves one empty win on each side so no dot or bar touches the edge. */
export function winsAxis(teams: WhatIfTeam[], otherWins: number[] = []): { min: number; max: number } {
  const totals = teams.flatMap((team) =>
    team.scenarios.flatMap((scenario) =>
      scenario.win_totals.filter((total) => total.share >= 0.002).map((total) => total.wins),
    ),
  );
  return { min: Math.min(...totals, ...otherWins) - 1, max: Math.max(...totals, ...otherWins) + 1 };
}
