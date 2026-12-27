/** Checks how the page handles its simulator, with a stand-in for the worker that runs Python. */
import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { loadFromVite } from "./loadFromVite.js";

const TRADE = { sides: [] };
const OTHER_TRADE = { sides: ["another"] };

class FakeWorker extends EventTarget {
  static started = [];
  questions = [];
  isStopped = false;

  constructor() {
    super();
    FakeWorker.started.push(this);
  }
  postMessage(question) {
    this.questions.push(question);
  }
  terminate() {
    this.isStopped = true;
  }
  says(data) {
    this.dispatchEvent(new MessageEvent("message", { data }));
  }
  answers(result) {
    this.says({ kind: "result", id: this.questions.at(-1).id, result });
  }
}
globalThis.Worker = FakeWorker;

/** Lets the promises that are ready to continue do so. */
const settle = () => new Promise((resolve) => setImmediate(resolve));

let simulateInBrowser;
let visitors = [];

beforeEach(async () => {
  FakeWorker.started = [];
  // Loaded again for each test, because it remembers its worker.
  ({ simulateInBrowser } = await loadFromVite("/src/simulator/browser.ts"));
});

// A trade still waiting would keep its time limit running, and the tests would not end.
afterEach(() => {
  visitors.forEach((visitor) => visitor.abort());
  visitors = [];
});

function ask(trade = TRADE) {
  const visitor = new AbortController();
  visitors.push(visitor);
  const stages = [];
  const answer = simulateInBrowser(trade, visitor.signal, (stage) => stages.push(stage));
  // Some tests look at a failure later than it happens.
  answer.catch(() => {});
  return { answer, stages, stop: () => visitor.abort() };
}

test("nothing starts before the first trade", () => {
  assert.equal(FakeWorker.started.length, 0);
});

test("the first trade waits for the download, and the second does not", async () => {
  const first = ask();
  const [worker] = FakeWorker.started;
  assert.deepEqual(worker.questions, []);
  worker.says({ kind: "ready" });
  await settle();
  worker.answers("first result");
  assert.equal(await first.answer, "first result");
  assert.deepEqual(first.stages, ["loading", "simulating"]);

  const second = ask(OTHER_TRADE);
  await settle();
  assert.equal(worker.questions.at(-1).trade, OTHER_TRADE);
  worker.answers("second result");
  assert.equal(await second.answer, "second result");
  assert.deepEqual(second.stages, ["simulating"]);
  assert.equal(FakeWorker.started.length, 1);
});

test("stopping during the download ends it, and the next trade starts again", async () => {
  const first = ask();
  first.stop();
  await assert.rejects(first.answer);
  assert.equal(FakeWorker.started[0].isStopped, true);
  ask();
  assert.equal(FakeWorker.started.length, 2);
});

test("asking for another trade during the download keeps it", async () => {
  const first = ask();
  first.stop();
  const second = ask(OTHER_TRADE);
  await assert.rejects(first.answer);
  const [worker] = FakeWorker.started;
  assert.equal(worker.isStopped, false);
  worker.says({ kind: "ready" });
  await settle();
  assert.deepEqual(worker.questions.map((question) => question.trade), [OTHER_TRADE]);
  worker.answers("second result");
  assert.equal(await second.answer, "second result");
  assert.equal(FakeWorker.started.length, 1);
});

test("a late answer to a stopped trade is not taken for the next one", async () => {
  const first = ask();
  const [worker] = FakeWorker.started;
  worker.says({ kind: "ready" });
  await settle();
  first.stop();
  const second = ask(OTHER_TRADE);
  await settle();
  const [stopped, wanted] = worker.questions;
  worker.says({ kind: "result", id: stopped.id, result: "late result" });
  worker.says({ kind: "result", id: wanted.id, result: "second result" });
  assert.equal(await second.answer, "second result");
  assert.equal(worker.isStopped, false);
});

test("a late failure of a stopped trade is not taken for the next one", async () => {
  const first = ask();
  const [worker] = FakeWorker.started;
  worker.says({ kind: "ready" });
  await settle();
  first.stop();
  const second = ask(OTHER_TRADE);
  await settle();
  worker.says({ kind: "failed", id: worker.questions[0].id });
  worker.answers("second result");
  assert.equal(await second.answer, "second result");
});

test("a worker that breaks while nobody is waiting is replaced", async () => {
  const first = ask();
  const [worker] = FakeWorker.started;
  worker.says({ kind: "ready" });
  await settle();
  worker.answers("first result");
  await first.answer;
  worker.dispatchEvent(new Event("error"));
  ask();
  assert.equal(FakeWorker.started.length, 2);
});

const BREAKS = {
  "Python does not start": (worker) => worker.says({ kind: "did not start" }),
  "the worker itself does not load": (worker) => worker.dispatchEvent(new Event("error")),
};
for (const [name, breaks] of Object.entries(BREAKS)) {
  test(`if ${name}, the visitor is told and can try again`, async () => {
    const first = ask();
    breaks(FakeWorker.started[0]);
    await assert.rejects(first.answer, /did not start/);
    assert.equal(FakeWorker.started[0].isStopped, true);
    ask();
    assert.equal(FakeWorker.started.length, 2);
  });
}

test("if a trade fails, the visitor is told and can try again", async () => {
  const first = ask();
  const [worker] = FakeWorker.started;
  worker.says({ kind: "ready" });
  await settle();
  worker.says({ kind: "failed", id: worker.questions[0].id });
  await assert.rejects(first.answer, /had a problem with this trade/);
  ask();
  assert.equal(FakeWorker.started.length, 2);
});

test("a download that never ends is given up", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const first = ask();
  t.mock.timers.tick(180_000);
  await assert.rejects(first.answer, /too long to download/);
  assert.equal(FakeWorker.started[0].isStopped, true);
});

test("a simulation that never ends is given up", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const first = ask();
  FakeWorker.started[0].says({ kind: "ready" });
  await settle();
  t.mock.timers.tick(60_000);
  await assert.rejects(first.answer, /simulation took too long/);
  assert.equal(FakeWorker.started[0].isStopped, true);
});
