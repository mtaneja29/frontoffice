import type { ReactNode, Ref } from "react";
import type { League, TradeRequest } from "../api/types";
import { playersSent, teamOf } from "../labTrade";
import { MinutesCaution, RuleTable } from "./RuleTable";

interface Props {
  league: League;
  trade: TradeRequest;
  headingRef: Ref<HTMLHeadingElement>;
  /** The Simulate button and what it is doing. On small screens they stay in view with the players. */
  controls: ReactNode;
  /** Shown above the comparison of the two sides. */
  children: ReactNode;
}

/** Sums up the trade being built: who goes where, the button to simulate it, and how the sides compare. */
export function TradeSlip({ league, trade, headingRef, controls, children }: Props) {
  const [first, second] = trade.sides;
  const directions = [
    { from: first, to: second },
    { from: second, to: first },
  ];
  return (
    <section className="slip" aria-labelledby="slip-title">
      <div className="slip-action">
        <div className="slip-players">
          <h2 id="slip-title" ref={headingRef} tabIndex={-1}>
            The trade
          </h2>
          {directions.map(({ from, to }) => (
            <div key={from.team} className="slip-direction">
              <h3>To the {teamOf(league, to).name}</h3>
              <ul>
                {playersSent(league, from).map((player) => (
                  <li key={player.id}>
                    {player.name}
                    <span className="position"> {player.position}</span>
                  </li>
                ))}
                {from.sends.length === 0 && <li className="nobody">Nobody ticked yet</li>}
              </ul>
            </div>
          ))}
        </div>
        {controls}
      </div>
      <div className="slip-details">
        {children}
        <RuleTable league={league} trade={trade} />
        <MinutesCaution league={league} trade={trade} />
      </div>
    </section>
  );
}
