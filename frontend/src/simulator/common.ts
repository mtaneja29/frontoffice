import type { TradeRequest, WhatIf } from "../api/types";

/** What a visitor may be waiting for. Only a server has to wake. */
export type Stage = "waking" | "loading" | "simulating";

/** Simulates one trade, saying how far it has got. Throws a SimulatorError if it cannot. */
export type Simulate = (
  trade: TradeRequest,
  signal: AbortSignal,
  onStage: (stage: Stage) => void,
) => Promise<WhatIf>;

/** A failure whose message is written for the visitor. */
export class SimulatorError extends Error {}
