/** Runs Python away from the page, so that the page keeps responding while a season is simulated. */
import { loadPyodide, version } from "pyodide";
import leagueDayUrl from "../../../backend/data/league_day.json?url";
import type { TradeRequest, WhatIf } from "../api/types";
import { startPython } from "./startPython";

export interface Question {
  id: number;
  trade: TradeRequest;
}

export type Message =
  | { kind: "ready" }
  | { kind: "did not start" }
  | { kind: "result"; id: number; result: WhatIf }
  | { kind: "failed"; id: number };

/** Where Pyodide's authors publish it. Python and NumPy come from here, about 9 MB in all. */
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${version}/full/`;

function send(message: Message): void {
  self.postMessage(message);
}

async function loadLeagueDay(): Promise<string> {
  const response = await fetch(leagueDayUrl);
  if (!response.ok) throw new Error(`The league file returned status ${response.status}`);
  return response.text();
}

async function start() {
  const [pyodide, leagueDay] = await Promise.all([
    loadPyodide({ indexURL: PYODIDE_URL, packages: ["numpy"] }),
    loadLeagueDay(),
  ]);
  return startPython(pyodide, leagueDay);
}

const simulator = start();
simulator.then(
  () => send({ kind: "ready" }),
  (error: unknown) => {
    console.error(error);
    send({ kind: "did not start" });
  },
);

self.onmessage = async ({ data: { id, trade } }: MessageEvent<Question>) => {
  const simulate = await simulator;
  try {
    send({ kind: "result", id, result: simulate(trade) });
  } catch (error) {
    console.error(error);
    send({ kind: "failed", id });
  }
};
