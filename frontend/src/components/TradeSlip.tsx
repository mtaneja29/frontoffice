import type { ReactNode, Ref } from "react";
import type { League, TradeRequest } from "../api/types";
import { playersSent, teamOf } from "../labTrade";
import { MinutesCaution, RuleNotes, RuleTable } from "./RuleTable";

interface Props {
  league: League;
  trade: TradeRequest;
  headingRef: Ref<HTMLHeadingElement>;
  /** The Simulate button and what it is doing. */
  children: ReactNode;
}

/** Sums up the trade being built: who goes where, the button to simulate it, and how the sides compare. */
export function TradeSlip({ league, trade, headingRef, children }: Props) {
  const [first, second] = trade.sides;
  const directions = [
    { from: first, to: second },
    { from: second, to: first },
  ];
  return (
    <section className="panel slip" aria-labelledby="slip-title">
      <h2 id="slip-title" ref={headingRef} tabIndex={-1}>
        The trade
      </h2>
      {directions.map(({ from, to }) => (
        <div key={from.team}>
          <h3>To the {teamOf(league, to).name}</h3>
          <ul>
            {playersSent(league, from).map((player) => (
              <li key={player.id}>
                {player.name} <span className="position">{player.position}</span>
              </li>
            ))}
            {from.sends.length === 0 && <li className="source">Nobody ticked yet</li>}
          </ul>
        </div>
      ))}
      {children}
      <RuleTable league={league} trade={trade} />
      <MinutesCaution league={league} trade={trade} />
      <RuleNotes rules={league.trade_rules} />
    </section>
  );
}
