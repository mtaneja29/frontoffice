import type { WhatIf } from "../api/types";
import { SimulatorError, type Simulate } from "./common";
import type { Message, Question } from "./worker";

/** Long enough for a 9 MB download at about half a megabit a second. */
const LOADING_LIMIT_MS = 180_000;
const SIMULATION_LIMIT_MS = 60_000;

/** The worker that runs Python. It is kept, because starting it is the slow part. */
interface Engine {
  worker: Worker;
  isReady: boolean;
}

let engine: Engine | null = null;
let tradesWaiting = 0;
let lastId = 0;

function startEngine(): Engine {
  const started: Engine = {
    worker: new Worker(new URL("./worker.ts", import.meta.url), { type: "module" }),
    isReady: false,
  };
  started.worker.addEventListener("message", ({ data }: MessageEvent<Message>) => {
    if (data.kind === "ready") started.isReady = true;
  });
  started.worker.addEventListener("error", () => stopEngine(started));
  return started;
}

/** Ends the worker, and any download with it. The next trade starts a new one. */
function stopEngine(stopped: Engine): void {
  stopped.worker.terminate();
  if (engine === stopped) engine = null;
}

/**
 * Waits until `read` finds what it wants in a message from the worker. Fails if the worker breaks,
 * the time runs out or the visitor cancels.
 */
function waitFor<Found>(
  { worker }: Engine,
  read: (message: Message) => Found | undefined,
  limit: { milliseconds: number; message: string },
  signal: AbortSignal,
): Promise<Found> {
  return new Promise((resolve, reject) => {
    // Removes every listener below once the wait is over, however it ends.
    const over = new AbortController();
    const finish = (settle: () => void) => {
      clearTimeout(timer);
      over.abort();
      settle();
    };
    const fail = (message: string) => finish(() => reject(new SimulatorError(message)));
    const didNotStart = () =>
      fail(
        "The simulator did not start. Check your connection and try again. If that does not help, reload the page. An old browser, an ad blocker or a work network can also stop it.",
      );

    const timer = setTimeout(() => fail(limit.message), limit.milliseconds);
    signal.addEventListener("abort", () => fail("The simulation was stopped."), { signal: over.signal });
    worker.addEventListener("error", didNotStart, { signal: over.signal });
    worker.addEventListener(
      "message",
      ({ data }: MessageEvent<Message>) => {
        if (data.kind === "did not start") return didNotStart();
        try {
          const found = read(data);
          if (found !== undefined) finish(() => resolve(found));
        } catch (error) {
          finish(() => reject(error));
        }
      },
      { signal: over.signal },
    );
  });
}

function askForResult(current: Engine, trade: Question["trade"], signal: AbortSignal): Promise<WhatIf> {
  const id = ++lastId;
  const answer = waitFor(
    current,
    (message) => {
      if (message.kind === "failed" && message.id === id) {
        throw new SimulatorError("The simulator had a problem with this trade. Try again, or try another trade.");
      }
      return message.kind === "result" && message.id === id ? message.result : undefined;
    },
    { milliseconds: SIMULATION_LIMIT_MS, message: "The simulation took too long, so it was stopped. Try again." },
    signal,
  );
  current.worker.postMessage({ id, trade } satisfies Question);
  return answer;
}

/** Simulates a trade on the visitor's own device. The first one has to download Python before it. */
export const simulateInBrowser: Simulate = async (trade, signal, onStage) => {
  const current = (engine ??= startEngine());
  tradesWaiting++;
  try {
    if (!current.isReady) {
      onStage("loading");
      await waitFor(
        current,
        (message) => message.kind === "ready" || undefined,
        {
          milliseconds: LOADING_LIMIT_MS,
          message: "The simulator took too long to download, so it was stopped. Try again on a faster connection.",
        },
        signal,
      );
    }
    onStage("simulating");
    return await askForResult(current, trade, signal);
  } catch (error) {
    if (!signal.aborted) stopEngine(current);
    throw error;
  } finally {
    tradesWaiting--;
    // A visitor who stops, or leaves the page, should not go on paying for the download. One who
    // asked for another trade instead still needs it, and that trade is already counted here.
    if (tradesWaiting === 0 && !current.isReady) stopEngine(current);
  }
};
