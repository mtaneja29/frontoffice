/** Checks where the preview window opens. All sizes are in pixels. */
import assert from "node:assert/strict";
import { before, test } from "node:test";
import { loadFromVite } from "./loadFromVite.js";

const SCREEN = { width: 1280, height: 800 };
const PREVIEW = { width: 370, height: 400 };

let placePreview;
before(async () => {
  ({ placePreview } = await loadFromVite("/src/placePreview.ts"));
});

test("opens to the right of a link, level with it", () => {
  const link = { left: 100, top: 390, width: 200, height: 20 };
  // 100 + 200 + a gap of 12, and a third of the preview above the middle of the link.
  assert.deepEqual(placePreview(link, PREVIEW, SCREEN), { left: 312, top: 400 - 400 / 3 });
});

test("opens to the left when the right has no room", () => {
  const link = { left: 900, top: 390, width: 100, height: 20 };
  assert.equal(placePreview(link, PREVIEW, SCREEN).left, 900 - 12 - 370);
});

test("stays on the screen beside links at the top and bottom", () => {
  const atTop = { left: 100, top: 5, width: 200, height: 20 };
  const atBottom = { left: 100, top: 770, width: 200, height: 20 };
  assert.equal(placePreview(atTop, PREVIEW, SCREEN).top, 12);
  assert.equal(placePreview(atBottom, PREVIEW, SCREEN).top, 800 - 400 - 12);
});

test("opens under a link in the header, so that the next link stays in view", () => {
  const link = { left: 200, top: 20, width: 80, height: 30 };
  assert.deepEqual(placePreview(link, PREVIEW, SCREEN, true), { left: 200, top: 62 });
});

test("opens above a wide link at the bottom of the screen", () => {
  const link = { left: 20, top: 700, width: 1240, height: 20 };
  assert.deepEqual(placePreview(link, PREVIEW, SCREEN), { left: 20, top: 288 });
});

test("does not open where it would cover the link", () => {
  const link = { left: 10, top: 300, width: 300, height: 20 };
  assert.equal(placePreview(link, PREVIEW, { width: 390, height: 500 }), null);
});
