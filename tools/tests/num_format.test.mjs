// num / numRange (public/js/util.js): the one figure formatter the occupancy,
// bioavailability and dose-unit panels share (each used to carry its own copy).
// Built with the help of Claude Code.
import { test } from "node:test";
import assert from "node:assert/strict";
import { num, numRange } from "../../public/js/util.js";

test("num writes a figure the shortest way", () => {
  assert.equal(num(5), "5");
  assert.equal(num(5.0), "5");
  assert.equal(num(37.5), "37.5");
  assert.equal(num("14.40"), "14.4");
});

test("numRange adds the top only when one is given", () => {
  assert.equal(numRange(76.1), "76.1");
  assert.equal(numRange(76.1, null), "76.1");
  assert.equal(numRange(60, 80), "60-80");
  assert.equal(numRange(0, 0), "0-0");
});
