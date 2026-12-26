import { useEffect, useRef, useState } from "react";
import type { Stage } from "../api/simulator";
import type { TradeRequest } from "../api/types";
import { isComplete, isSameTrade } from "../labTrade";
import type { Simulation } from "../useSimulation";

interface Props {
  trade: TradeRequest;
  simulation: Simulation;
  /** Says how the trade compares with the result on screen. */
  hint: string;
  onShowResult: () => void;
}

/** A server that is awake answers sooner than this. */
const SECONDS_BEFORE_ASLEEP = 3;

function stageInWords(stage: Stage, seconds: number): string {
  if (stage === "simulating") {
    return "Simulating the rest of the season, with and without the trade. The server is small, so this can take a while.";
  }
  if (seconds < SECONDS_BEFORE_ASLEEP) return "Reaching the simulator.";
  return "The simulator is probably waking up. It sleeps when nobody uses it, and takes about a minute to start.";
}

function Progress({ stage, onStop }: { stage: Stage; onStop: () => void }) {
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
      <button type="button" className="plain-button" onClick={onStop}>
        Stop
      </button>
    </>
  );
}

/** The Simulate button, with what the simulator is doing below it. */
export function SimulationControls({ trade, simulation, hint, onShowResult }: Props) {
  const { run, start, stop } = simulation;
  const button = useRef<HTMLButtonElement>(null);
  const stage = run.status === "waking" || run.status === "simulating" ? run.status : null;
  const isForThisTrade = run.status !== "idle" && isSameTrade(run.trade, trade);
  // While this trade runs, and once it is done, the message below the button says it all.
  const saysEnough = isForThisTrade && run.status !== "failed";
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
        className="simulate"
        aria-disabled={isBlocked}
        aria-describedby="simulate-hint"
        onClick={() => {
          if (!isBlocked) start(trade);
        }}
      >
        {stage && !isForThisTrade ? "Simulate this trade instead" : "Simulate this trade"}
      </button>
      {!saysEnough && (
        <p id="simulate-hint" className="source">
          {hint}
        </p>
      )}
      <div role="status" className="run-status">
        {run.status !== "idle" && !isForThisTrade && <p>About the trade you asked for before this one:</p>}
        {stage && <Progress key={stage} stage={stage} onStop={stopAndReturn} />}
        {run.status === "failed" && <p className="run-failed">{run.message} Your picks are kept.</p>}
        {run.status === "finished" && (
          <>
            <p>Finished.</p>
            <button type="button" className="plain-button" onClick={onShowResult}>
              Go to the result
            </button>
          </>
        )}
      </div>
    </div>
  );
}
