import { useEffect, useRef, useState } from "react";
import { isConnected, wakeSimulator } from "../api/simulator";
import type { League, SavedExample, TradeRequest, TradeSide } from "../api/types";
import { useJson } from "../api/useJson";
import { RosterPicker } from "../components/RosterPicker";
import { SimulationControls } from "../components/SimulationControls";
import { TradeResult, type ShownResult } from "../components/TradeResult";
import { TradeSlip } from "../components/TradeSlip";
import { formatDate, formatSeason } from "../format";
import { MOST_PLAYERS_SENT, isComplete, isSameTrade, teamOf } from "../labTrade";
import { usePageTitle } from "../usePageTitle";
import { useSimulation } from "../useSimulation";
import "./trade-lab.css";

interface Session {
  trade: TradeRequest;
  shown: ShownResult | null;
}

/** Kept outside the page, so that a look at another page does not lose the visitor's picks. */
let lastSession: Session | null = null;

function openingSession(league: League, example: SavedExample | null): Session {
  if (example) {
    const { request, result } = example;
    return { trade: request, shown: { trade: request, result, isExample: true } };
  }
  const [first, second] = league.teams;
  if (!first || !second) throw new Error("A trade needs a league of at least two teams");
  return {
    trade: {
      sides: [
        { team: first.abbreviation, sends: [] },
        { team: second.abbreviation, sends: [] },
      ],
    },
    shown: null,
  };
}

/** Says what the visitor can do next, and how the result on screen relates to the trade. */
function hintFor(league: League, { trade, shown }: Session): string {
  if (!isComplete(trade)) {
    const empty = trade.sides.filter((side) => side.sends.length === 0).map((side) => teamOf(league, side).name);
    return `Tick at least one player from the ${empty.join(" and the ")}.`;
  }
  if (!shown) return "This trade has not been simulated yet.";
  if (!isSameTrade(shown.trade, trade)) {
    return "This trade has not been simulated yet. The result further down is for another one.";
  }
  return shown.isExample
    ? "This is the saved example, and its result is further down. Change the teams or players to try your own."
    : "The result further down is for this trade.";
}

function PlayerNotes() {
  return (
    <div className="source player-notes">
      <p>
        Players who had not appeared this season by that morning are not listed, such as Jayson Tatum and Tyrese
        Haliburton. Players traded later that day are still with their old teams.
      </p>
      <p>
        Rating is points per 48 minutes above an average minute in the league. Min is expected minutes a game, allowing
        for how often he plays.
      </p>
      <p>
        Both prices are invented. The minutes price ranks players by minutes in the last ten games they played. Min also
        allows for the games they missed, so the two can disagree. The stats price ranks them by last season's box
        scores, so rookies cost 1. Statistics: NBA.com.
      </p>
    </div>
  );
}

function LabPage({ league, example }: { league: League; example: SavedExample | null }) {
  const [session, setSession] = useState<Session>(() => lastSession ?? openingSession(league, example));
  const { trade, shown } = session;
  const simulation = useSimulation((simulated, result) =>
    setSession((current) => ({ ...current, shown: { trade: simulated, result, isExample: false } })),
  );
  const slipHeading = useRef<HTMLHeadingElement>(null);
  const resultHeading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    lastSession = session;
  }, [session]);

  const [first, second] = trade.sides;
  const isOutdated = shown !== null && !isSameTrade(shown.trade, trade);
  const change = (sides: [TradeSide, TradeSide]) => setSession((current) => ({ ...current, trade: { sides } }));
  const returnToExample = () => {
    // Otherwise a simulation still running would put its result over the example.
    simulation.stop();
    setSession(openingSession(league, example));
    // The button that was pressed goes away, and the keyboard focus would go with it.
    slipHeading.current?.focus({ preventScroll: true });
  };
  const goToResult = () => {
    resultHeading.current?.scrollIntoView();
    resultHeading.current?.focus({ preventScroll: true });
  };

  return (
    <>
      <div className="page-title">
        <h1>Trade lab</h1>
        <p className="trade-date">
          Rosters on the morning of {formatDate(league.as_of_date)}, before that day's trades
        </p>
        <p className="finding">
          Swap up to {MOST_PLAYERS_SENT} players each way between two teams and see what the model makes of the rest of
          the {formatSeason(league.season)} season. Use it to explore the model, not to predict a trade: estimates like
          these <a href="#/model">failed our final test</a>.
        </p>
        <p className="lab-limits">
          Draft picks, contracts and roster size limits are ignored.
          {example && " A real trade from that day is filled in to start with."}
        </p>
      </div>

      <div className="lab-builder">
        <RosterPicker
          league={league}
          label="First team"
          side={first}
          otherTeam={second.team}
          onChange={(side) => change([side, second])}
        />
        <RosterPicker
          league={league}
          label="Second team"
          side={second}
          otherTeam={first.team}
          onChange={(side) => change([first, side])}
        />
        <TradeSlip league={league} trade={trade} headingRef={slipHeading}>
          {isConnected ? (
            <SimulationControls
              trade={trade}
              simulation={simulation}
              hint={hintFor(league, session)}
              onShowResult={goToResult}
            />
          ) : (
            <p className="notice">
              Live simulation is not connected yet, so only the saved example has a result. You can still build a trade
              and see how the two sides compare.
            </p>
          )}
          {example && (isOutdated || !shown?.isExample) && (
            <button type="button" className="plain-button" onClick={returnToExample}>
              Go back to the saved example
            </button>
          )}
        </TradeSlip>
        <PlayerNotes />
      </div>

      {shown && <TradeResult league={league} shown={shown} isOutdated={isOutdated} headingRef={resultHeading} />}
    </>
  );
}

export function TradeLab() {
  usePageTitle("Trade lab");
  const league = useJson<League>("league.json");
  const example = useJson<SavedExample>("lab_example.json");
  useEffect(wakeSimulator, []);

  if (league.status === "failed") {
    return <p className="status">The players did not load. Check your connection and reload the page.</p>;
  }
  if (league.status === "loading" || example.status === "loading") {
    return <p className="status">Loading the Trade lab</p>;
  }
  // Without the example the page can still build and simulate a trade.
  return <LabPage league={league.content} example={example.status === "ready" ? example.content : null} />;
}
