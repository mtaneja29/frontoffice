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

/** Runs left of the middle for fewer wins and right for more. The number beside it says the same in text. */
function ChangeBar({ change, largest }: { change: number; largest: number }) {
  return (
    <svg className="change-bar" aria-hidden="true">
      <line className="change-bar-zero" x1="50%" x2="50%" y1="0%" y2="100%" />
      <line className="change-bar-size" x1="50%" x2={`${50 + (change / largest) * 50}%`} y1="50%" y2="50%" />
    </svg>
  );
}

interface CellsProps {
  audit: AuditSummary;
  isCurrent: boolean;
  /** The largest change in the list, which fills half a bar's space. */
  largest: number;
}

function TradeCells({ audit, isCurrent, largest }: CellsProps) {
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
        <td key={team.abbreviation} className="numeric wins-change">
          {team.abbreviation} {formatSigned(team.wins_change)}
          <ChangeBar change={team.wins_change} largest={largest} />
        </td>
      ))}
    </>
  );
}

/** Lists the audited trades by season, each linked to its page. */
export function TradeTable({ audits, currentId }: Props) {
  const largest = Math.max(...audits.flatMap((audit) => audit.teams.map((team) => Math.abs(team.wins_change))));
  return (
    <div className="trade-table-room">
      <table className="trade-table">
        <thead>
          <tr>
            <th scope="col">Season</th>
            <th scope="col">Trade</th>
            <th scope="colgroup" colSpan={2} className="numeric wins-change-heading">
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
                <TradeCells audit={audit} isCurrent={audit.deal_id === currentId} largest={largest} />
              </tr>
            ))}
          </tbody>
        ))}
      </table>
    </div>
  );
}
