import type { TradeRequest, WhatIf, WhatIfTeam } from "./types";

const SERVER_URL = import.meta.env.VITE_API_URL?.replace(/\/$/, "");

/** False when the site was built without the address of a simulator. */
export const isConnected = Boolean(SERVER_URL);

/** A free host may put a quiet server to sleep, and take about a minute to wake it. */
const WAKE_LIMIT_MS = 90_000;
/** It is also slow, so one simulation can take many seconds. */
const SIMULATION_LIMIT_MS = 120_000;
const RETRY_PAUSE_MS = 3_000;
/** What the host may answer for a server that is still starting. */
const GATEWAY_ERRORS = [502, 503, 504];

export type Stage = "waking" | "simulating";

/** A failure whose message is written for the visitor. */
export class SimulatorError extends Error {}

interface Answer {
  status: number;
  body: unknown;
}

/** Stops a request when the time is up, or sooner if the visitor cancels it. */
function limitedTo(milliseconds: number, cancelled?: AbortSignal): AbortSignal {
  const controller = new AbortController();
  const stop = () => controller.abort();
  setTimeout(stop, milliseconds);
  cancelled?.addEventListener("abort", stop);
  if (cancelled?.aborted) stop();
  return controller.signal;
}

/** Asks once. Null means no usable answer: no connection, a gateway error or a page that is not JSON. */
async function ask(path: string, options: RequestInit): Promise<Answer | null> {
  try {
    const response = await fetch(`${SERVER_URL}${path}`, options);
    if (GATEWAY_ERRORS.includes(response.status)) return null;
    return { status: response.status, body: await response.json() };
  } catch {
    return null;
  }
}

function pause(milliseconds: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function waitUntilAwake(signal: AbortSignal): Promise<void> {
  const limit = limitedTo(WAKE_LIMIT_MS, signal);
  while (!limit.aborted) {
    const answer = await ask("/health", { signal: limit });
    if (answer?.status === 200) return;
    await pause(RETRY_PAUSE_MS);
  }
  throw new SimulatorError("The simulator could not be reached. Check your connection, then try again in a minute.");
}

/** The server says in words why it turned a trade down. */
function detailOf(body: unknown): string {
  if (typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string") {
    return body.detail;
  }
  return "It gave no reason.";
}

/** Checks the main parts, in case the server and this page are from different versions. */
function isWhatIf(body: unknown): body is WhatIf {
  if (typeof body !== "object" || body === null || !("teams" in body) || !Array.isArray(body.teams)) return false;
  const isTeam = (team: Partial<WhatIfTeam> | null) => Array.isArray(team?.scenarios) && Array.isArray(team?.players);
  return body.teams.length === 2 && body.teams.every(isTeam);
}

async function askForResult(trade: TradeRequest, signal: AbortSignal): Promise<WhatIf | null> {
  const limit = limitedTo(SIMULATION_LIMIT_MS, signal);
  const answer = await ask("/simulate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(trade),
    signal: limit,
  });
  if (answer === null) {
    if (limit.aborted) throw new SimulatorError("The simulation took too long, so it was stopped. Try again.");
    return null;
  }
  // Too many trades are waiting, and the server says so in words.
  if (answer.status === 429) throw new SimulatorError(detailOf(answer.body));
  if (answer.status === 422) throw new SimulatorError(`The simulator turned this trade down. ${detailOf(answer.body)}`);
  if (answer.status !== 200) throw new SimulatorError("The simulator had a problem with this trade. Try again.");
  if (!isWhatIf(answer.body)) {
    throw new SimulatorError("The simulator's answer could not be read. Reload the page and try again.");
  }
  return answer.body;
}

/** Sends one request so that a sleeping server starts to wake. The answer does not matter. */
export function wakeSimulator(): void {
  if (isConnected) void ask("/health", { signal: limitedTo(WAKE_LIMIT_MS) });
}

/** Waits for the server to wake, then has it simulate the trade. Throws a SimulatorError if that fails. */
export async function simulateTrade(
  trade: TradeRequest,
  signal: AbortSignal,
  onStage: (stage: Stage) => void,
): Promise<WhatIf> {
  // The second try is for a server that stopped or restarted just after it said it was awake.
  for (let attempt = 1; attempt <= 2; attempt++) {
    onStage("waking");
    await waitUntilAwake(signal);
    onStage("simulating");
    const result = await askForResult(trade, signal);
    if (result) return result;
  }
  throw new SimulatorError("The simulator is awake but failed on this trade. Try again, or try another trade.");
}
