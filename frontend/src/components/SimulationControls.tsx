import { useEffect, useRef, useState } from "react";
import type { TradeRequest } from "../api/types";
import { isComplete, isSameTrade } from "../labTrade";
import { runsInBrowser, type Stage } from "../simulator";
import type { Run, Simulation } from "../useSimulation";

interface Props {
  trade: TradeRequest;
  simulation: Simulation;
  /** What the latest simulation found, in a sentence or two. */
  outcome: string;
  onShowResult: () => void;
}

/** A server that is awake answers sooner than this. */
const SECONDS_BEFORE_ASLEEP = 3;

function stageInWords(stage: Stage, seconds: number): string {
  if (stage === "loading") {
    return "Getting the simulator ready. The first time, it downloads about 9 MB, which can take a while on a slow connection.";
  }
  if (stage === "simulating") {
    const wait = runsInBrowser ? "" : " The server is small, so this can take a while.";
    return `Simulating the rest of the season, with and without the trade.${wait}`;
  }
  if (seconds < SECONDS_BEFORE_ASLEEP) return "Reaching the simulator.";
  return "The simulator is probably waking up. It sleeps when nobody uses it, and takes about a minute to start.";
}

function Progress({ stage }: { stage: Stage }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const startedAt = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <>
      <p>{stageInWords(stage, seconds)}</p>
      {/* Hidden from screen readers, which would otherwise read out every second. */}
      <p aria-hidden="true">
        <span className="number">{seconds}</span> {seconds === 1 ? "second" : "seconds"} so far
      </p>
    </>
  );
}

function isAbout(run: Run, trade: TradeRequest): boolean {
  return run.status !== "idle" && isSameTrade(run.trade, trade);
}

/** Compares the trade with the result on screen. Left out when the message by the button says it all. */
export function SimulationHint({ trade, run, hint }: { trade: TradeRequest; run: Run; hint: string }) {
  if (isAbout(run, trade) && run.status !== "failed") return null;
  return (
    <>
      <p id="simulate-hint" className="source">
        {hint}
      </p>
      {runsInBrowser && run.status === "idle" && (
        <p className="source">
          The simulator runs on your own device. It downloads once, about 9 MB, so the first trade takes longest.
        </p>
      )}
    </>
  );
}

/** The Simulate button, with what the simulator is doing or has found below it. */
export function SimulationControls({ trade, simulation, outcome, onShowResult }: Props) {
  const { run, start, stop } = simulation;
  const button = useRef<HTMLButtonElement>(null);
  const isOver = run.status === "idle" || run.status === "finished" || run.status === "failed";
  const stage = isOver ? null : run.status;
  const isForThisTrade = isAbout(run, trade);
  // Once the trade has changed, the answer for the one before it would only be in the way.
  const isAnswered = run.status === "finished" && isForThisTrade;
  // aria-disabled instead of disabled, which would drop the keyboard focus.
  const isBlocked = !isComplete(trade) || (stage !== null && isForThisTrade);

  const stopAndReturn = () => {
    stop();
    button.current?.focus();
  };

  return (
    <div className="controls">
      <button
        ref={button}
        type="button"
        className="main-button simulate"
        aria-disabled={isBlocked}
        aria-describedby="simulate-hint"
        onClick={() => {
          if (!isBlocked) start(trade);
        }}
      >
        {stage && !isForThisTrade ? "Simulate this trade instead" : "Simulate this trade"}
      </button>
      <div role="status" className="run-status">
        {(stage || run.status === "failed") && !isForThisTrade && (
          <p>About the trade you asked for before this one:</p>
        )}
        {stage && <Progress stage={stage} />}
        {run.status === "failed" && <p className="run-failed">{run.message} Your picks are kept.</p>}
        {isAnswered && <p className="run-finished">Finished. {outcome}</p>}
        {/* One button for both, so that the keyboard focus stays on it when the simulation finishes. */}
        {(stage || isAnswered) && (
          <button type="button" className="plain-button" onClick={stage ? stopAndReturn : onShowResult}>
            {stage ? "Stop" : "Go to the result"}
          </button>
        )}
      </div>
    </div>
  );
}
