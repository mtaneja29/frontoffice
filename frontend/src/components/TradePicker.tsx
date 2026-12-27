import type { AuditList } from "../api/types";
import { formatCount } from "../format";
import { TradeTable } from "./TradeTable";

interface Props {
  list: AuditList;
  currentId: string;
}

/** Matches the width in styles.css where the list moves beside the title. */
const ROOM_FOR_LIST = "(min-width: 64rem)";

export function TradePicker({ list, currentId }: Props) {
  const chosenByRules = list.audits.filter((audit) => !audit.is_development);
  return (
    <div className="picker">
      <details open={window.matchMedia(ROOM_FOR_LIST).matches}>
        <summary>Audited trades ({list.audits.length})</summary>
        <TradeTable audits={list.audits} currentId={currentId} />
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
