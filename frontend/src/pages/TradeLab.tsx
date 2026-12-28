import { useEffect, useRef, useState } from "react";
import type { League, SavedExample, TradeRequest, TradeSide } from "../api/types";
import { useJson } from "../api/useJson";
import { PageStatus } from "../components/PageStatus";
import { RosterPicker } from "../components/RosterPicker";
import { RuleNotes } from "../components/RuleTable";
import { SimulationControls, SimulationHint } from "../components/SimulationControls";
import { TradeResult, findingInWords, type ShownResult } from "../components/TradeResult";
import { TradeSlip } from "../components/TradeSlip";
import { formatDate, formatSeason } from "../format";
import { MOST_PLAYERS_SENT, isComplete, isSameTrade, teamOf } from "../labTrade";
import { wakeServer } from "../simulator";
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
    ? "This trade is the saved example, and its result is already further down. Change the teams or players to try your own."
    : "The result further down is for this trade.";
}

function PlayerNotes() {
  return (
    <div className="source">
      <h2>About the players</h2>
      <p>
        Players who had not appeared this season by that morning are not listed, such as Jayson Tatum and Tyrese
        Haliburton. Players traded later that day are still with their old teams. Draft picks, contracts and roster size
        limits are ignored.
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
    const isStill = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    resultHeading.current?.scrollIntoView({ behavior: isStill ? "auto" : "smooth" });
    resultHeading.current?.focus({ preventScroll: true });
  };

  return (
    <>
      <div className="stage">
        <div className="stage-top">
          <div>
            <h1>Trade lab</h1>
            <p className="trade-date">
              Rosters on the morning of {formatDate(league.as_of_date)}, before that day's trades
            </p>
          </div>
          <div className="lab-intro">
            <p>
              Tick up to {MOST_PLAYERS_SENT} players on each of two teams, then press “Simulate this trade” to see what
              the model makes of the rest of the {formatSeason(league.season)} season.{" "}
              <strong>Use it to explore the model, not to predict a trade:</strong> estimates like these <a href="#/model">failed our final test</a>.
            </p>
            {example && <p className="source">A real trade from that day is filled in to start with.</p>}
          </div>
        </div>
      </div>

      <div className="lab-builder">
        <div className="rosters">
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
        </div>
        <TradeSlip
          league={league}
          trade={trade}
          headingRef={slipHeading}
          controls={
            <SimulationControls
              trade={trade}
              simulation={simulation}
              outcome={shown ? findingInWords(league, shown.result) : ""}
              onShowResult={goToResult}
            />
          }
        >
          <SimulationHint trade={trade} run={simulation.run} hint={hintFor(league, session)} />
          {example && (isOutdated || !shown?.isExample) && (
            <button type="button" className="plain-button" onClick={returnToExample}>
              Go back to the saved example
            </button>
          )}
        </TradeSlip>
      </div>

      <div className="lab-notes">
        <PlayerNotes />
        <RuleNotes rules={league.trade_rules} />
      </div>

      {shown && <TradeResult league={league} shown={shown} isOutdated={isOutdated} headingRef={resultHeading} />}
    </>
  );
}

export function TradeLab() {
  usePageTitle("Trade lab");
  const league = useJson<League>("league.json");
  const example = useJson<SavedExample>("lab_example.json");
  useEffect(wakeServer, []);

  if (league.status === "failed") {
    return (
      <PageStatus title="Trade lab">The players did not load. Check your connection and reload the page.</PageStatus>
    );
  }
  if (league.status === "loading" || example.status === "loading") {
    return <PageStatus title="Trade lab">Loading the rosters</PageStatus>;
  }
  // Without the example the page can still build and simulate a trade.
  return <LabPage league={league.content} example={example.status === "ready" ? example.content : null} />;
}
