/** Checks that Pyodide, run here in Node, gives the numbers that ordinary Python saved. */
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { before, test } from "node:test";
import { loadPyodide } from "pyodide";
import { loadFromVite } from "./loadFromVite.js";

const example = JSON.parse(await readFile("public/data/lab_example.json", "utf8"));
let simulate;

before(async () => {
  const [{ startPython }, pyodide, leagueDay] = await Promise.all([
    loadFromVite("/src/simulator/startPython.ts"),
    loadPyodide({ packages: ["numpy"] }),
    readFile("../backend/data/league_day.json", "utf8"),
  ]);
  simulate = startPython(pyodide, leagueDay);
});

test("the saved example comes back with exactly the same numbers", () => {
  assert.deepEqual(simulate(example.request), example.result);
});

test("the same trade written the other way round gives the same numbers", () => {
  const [first, second] = example.request.sides;
  const reversed = simulate({
    sides: [
      { ...second, sends: second.sends.toReversed() },
      { ...first, sends: first.sends.toReversed() },
    ],
  });
  assert.deepEqual(reversed, { ...example.result, teams: example.result.teams.toReversed() });
});

test("a trade that cannot be made is refused, and the next one still works", () => {
  const [first, second] = example.request.sides;
  assert.throws(() => simulate({ sides: [first, { ...second, sends: [] }] }), /must send 1 to 5 players/);
  assert.deepEqual(simulate(example.request), example.result);
});
