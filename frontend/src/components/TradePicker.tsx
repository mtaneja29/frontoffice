import type { AuditList, AuditSummary } from "../api/types";
import { formatCount, formatSeason, formatSigned } from "../format";

interface Props {
  list: AuditList;
  currentId: string;
}

/** Matches the width in styles.css where the list moves beside the title. */
const ROOM_FOR_LIST = "(min-width: 64rem)";

function groupBySeason(audits: AuditSummary[]): [number, AuditSummary[]][] {
  const seasons = new Map<number, AuditSummary[]>();
  for (const audit of audits) {
    seasons.set(audit.season, [...(seasons.get(audit.season) ?? []), audit]);
  }
  return [...seasons];
}

function TradeCells({ audit, isCurrent }: { audit: AuditSummary; isCurrent: boolean }) {
  return (
    <>
      <th scope="row">
        <a href={`#/trade/${audit.deal_id}`} aria-current={isCurrent ? "page" : undefined}>
          {audit.title}
        </a>{" "}
        {isCurrent && <span className="trade-label">Shown here</span>}
        {audit.is_development && <span className="trade-label">Worked example, not a test</span>}
      </th>
      {audit.teams.map((team) => (
        <td key={team.abbreviation} className="numeric">
          {team.abbreviation} {formatSigned(team.wins_change)}
        </td>
      ))}
    </>
  );
}

export function TradePicker({ list, currentId }: Props) {
  const chosenByRules = list.audits.filter((audit) => !audit.is_development);
  return (
    <div className="picker">
      <details open={window.matchMedia(ROOM_FOR_LIST).matches}>
        <summary>Audited trades ({list.audits.length})</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Season</th>
              <th scope="col">Trade</th>
              <th scope="colgroup" colSpan={2} className="numeric">
                Change in wins
              </th>
            </tr>
          </thead>
          {groupBySeason(list.audits).map(([season, audits]) => (
            <tbody key={season}>
              {audits.map((audit, index) => (
                <tr key={audit.deal_id} className={audit.deal_id === currentId ? "current-trade" : undefined}>
                  {index === 0 && (
                    <th scope="rowgroup" rowSpan={audits.length} className="season">
                      {formatSeason(season)}
                    </th>
                  )}
                  <TradeCells audit={audit} isCurrent={audit.deal_id === currentId} />
                </tr>
              ))}
            </tbody>
          ))}
        </table>
        <p className="source">The model's estimate for the real trade, against no trade. Statistics: NBA.com.</p>
      </details>
      <details>
        <summary>How these trades were chosen</summary>
        <p>
          {formatCount(list.considered)} trades were considered. Of those that met these rules, {chosenByRules.length} are
          audited here.
          {chosenByRules.length < list.audits.length &&
            " The worked example was picked separately, to build the audit on."}
        </p>
        <ul className="rules">
          {list.rules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}
