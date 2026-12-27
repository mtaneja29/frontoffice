import { useEffect, useRef, useState } from "react";
import type { TradeRequest, WhatIf } from "./api/types";
import { SimulatorError, simulateTrade, type Stage } from "./simulator";

/** The latest simulation asked for, and how far it has got. */
export type Run =
  | { status: "idle" }
  | { status: Stage; trade: TradeRequest }
  | { status: "finished"; trade: TradeRequest }
  | { status: "failed"; trade: TradeRequest; message: string };

export interface Simulation {
  run: Run;
  start: (trade: TradeRequest) => void;
  stop: () => void;
}

/** Runs one simulation at a time. Starting another cancels the one before it. */
export function useSimulation(onResult: (trade: TradeRequest, result: WhatIf) => void): Simulation {
  const [run, setRun] = useState<Run>({ status: "idle" });
  const latest = useRef<AbortController | null>(null);

  useEffect(() => () => latest.current?.abort(), []);

  const start = async (trade: TradeRequest) => {
    latest.current?.abort();
    const controller = new AbortController();
    latest.current = controller;
    // A cancelled simulation may still answer. It must not replace a newer one.
    const update = (next: Run) => {
      if (!controller.signal.aborted) setRun(next);
    };
    try {
      const result = await simulateTrade(trade, controller.signal, (stage) => update({ status: stage, trade }));
      if (controller.signal.aborted) return;
      onResult(trade, result);
      update({ status: "finished", trade });
    } catch (error) {
      const message = error instanceof SimulatorError ? error.message : "Something went wrong. Try again.";
      update({ status: "failed", trade, message });
    }
  };

  const stop = () => {
    latest.current?.abort();
    setRun({ status: "idle" });
  };

  return { run, start, stop };
}
