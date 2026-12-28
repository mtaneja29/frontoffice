import type { AuditSummary } from "../api/types";
import { formatSeason, formatSigned } from "../format";
import "./trade-table.css";

interface Props {
  audits: AuditSummary[];
  /** The trade the page is showing, if it shows one. */
  currentId?: string;
}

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

/** Lists the audited trades by season, each linked to its page. */
export function TradeTable({ audits, currentId }: Props) {
  return (
    <table className="trade-table">
      <thead>
        <tr>
          <th scope="col">Season</th>
          <th scope="col">Trade</th>
          <th scope="colgroup" colSpan={2} className="numeric">
            Change in wins
          </th>
        </tr>
      </thead>
      {groupBySeason(audits).map(([season, trades]) => (
        <tbody key={season}>
          {trades.map((audit, index) => (
            <tr key={audit.deal_id} className={audit.deal_id === currentId ? "current-trade" : undefined}>
              {index === 0 && (
                <th scope="rowgroup" rowSpan={trades.length} className="season">
                  {formatSeason(season)}
                </th>
              )}
              <TradeCells audit={audit} isCurrent={audit.deal_id === currentId} />
            </tr>
          ))}
        </tbody>
      ))}
    </table>
  );
}
