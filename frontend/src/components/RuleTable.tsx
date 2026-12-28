import type { League, TradeRequest } from "../api/types";
import { checkRules, isComplete, sideSendingMinutes } from "../labTrade";

/** Warns that a team sending more playing time than it gets back can gain for that reason alone. */
export function MinutesCaution({ league, trade }: { league: League; trade: TradeRequest }) {
  const sender = sideSendingMinutes(league, trade);
  if (!isComplete(trade) || !sender) return null;
  return (
    <p>
      <strong>Playing time does not match.</strong> The {sender.team.name} send {sender.minutes.toFixed(2)} more
      minutes a game than they get back, so they may gain on paper for that reason alone.
    </p>
  );
}

/** Compares what the two sides send, under the rules the audit's searches follow. */
export function RuleTable({ league, trade }: { league: League; trade: TradeRequest }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Sent</th>
            {trade.sides.map((side) => (
              <th key={side.team} scope="col" className="numeric">
                {side.team}
              </th>
            ))}
            <th scope="col">Match</th>
          </tr>
        </thead>
        <tbody>
          {checkRules(league, trade).map((rule) => (
            <tr key={rule.label}>
              <th scope="row">{rule.label}</th>
              {rule.sent.map((amount, index) => (
                <td key={trade.sides[index]?.team} className="numeric">
                  {amount.toFixed(rule.decimals)}
                </td>
              ))}
              {isComplete(trade) ? (
                <td className={rule.isMet ? "rule-met" : "rule-broken"}>{rule.isMet ? "Yes" : "No"}</td>
              ) : (
                <td>–</td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function RuleNotes({ rules }: { rules: League["trade_rules"] }) {
  return (
    <div className="source">
      <h2>About the match</h2>
      <ul>
        <li>The prices are invented for this site. They are not salaries.</li>
        <li>
          Prices match when neither side takes back more than {rules.price_match_percent}% of the price it sends, plus{" "}
          {rules.price_allowance}.
        </li>
        <li>
          Minutes match when they are within {rules.minutes_allowance} a game. This matters because a team can gain on
          paper just by sending regulars away: their minutes go to its stars.
        </li>
        <li>A trade that does not match is simulated all the same.</li>
      </ul>
    </div>
  );
}
