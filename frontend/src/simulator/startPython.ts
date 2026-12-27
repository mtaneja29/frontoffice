import type { PyodideAPI } from "pyodide";
import type { TradeRequest, WhatIf } from "../api/types";
import inBrowser from "./in_browser.py?raw";

/** The real model files, copied into the site when it is built. The simulator needs no others. */
const modelFiles = import.meta.glob<string>(
  "../../../model/{__init__,minutes,playoffs,season,simulate,what_if,win_prob}.py",
  { query: "?raw", import: "default", eager: true },
);

/** Starts the Python simulator, and returns a function that simulates one trade. */
export function startPython(pyodide: PyodideAPI, leagueDay: string): (trade: TradeRequest) => WhatIf {
  // These go into Pyodide's own file system, which is held in memory.
  pyodide.FS.mkdir("model");
  for (const [path, code] of Object.entries(modelFiles)) {
    pyodide.FS.writeFile(path.replace("../../../", ""), code);
  }
  pyodide.FS.writeFile("in_browser.py", inBrowser);
  pyodide.FS.writeFile("league_day.json", leagueDay);
  const python = pyodide.pyimport("in_browser") as { simulate: (request: string) => string };
  return (trade) => JSON.parse(python.simulate(JSON.stringify(trade))) as WhatIf;
}
