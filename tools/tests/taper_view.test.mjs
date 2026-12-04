// Unit tests for public/js/taper/view.js's pure window maths (zoom, pan clamp, the
// day range, the `tpz` URL value), run by `node --test tools/tests/taper_view.test.mjs`.
import { test } from "node:test";
import assert from "node:assert/strict";
import { MIN_SPAN, clampWindow, dayRange, parseZoom, zoomAt } from "../../public/js/taper/view.js";

test("zoomAt: halves about the cursor, never narrower than MIN_SPAN, null at full extent", () => {
  assert.deepEqual(zoomAt([0, 100], 0.5, 0.5, [0, 100]), [25, 75]);
  assert.deepEqual(zoomAt([0, 100], 0.5, 0, [0, 100]), [0, 50]);
  assert.equal(zoomAt([25, 75], 4, 0.5, [0, 100]), null);
  const tight = zoomAt([40, 50], 0.01, 0.5, [0, 100]);
  assert.ok(Math.abs(tight[1] - tight[0] - MIN_SPAN) < 1e-9);
});

test("clampWindow: slides a pan back inside the extent, keeping its width", () => {
  assert.deepEqual(clampWindow([-30, 20], [-72, 600]), [-30, 20]);
  assert.deepEqual(clampWindow([-100, -50], [-72, 600]), [-72, -22]);
  assert.deepEqual(clampWindow([590, 640], [-72, 600]), [550, 600]);
  assert.equal(clampWindow([-80, 700], [-72, 600]), null);
  assert.equal(clampWindow(null, [0, 1]), null);
});

test("dayRange: whole days inside the extent (day 0 = the first reduced day)", () => {
  assert.deepEqual(dayRange([-72, 672]), [-3, 27]);
  assert.deepEqual(dayRange([-71, 680]), [-2, 27]);
});

test("parseZoom: reads 'a,b' hours, refuses junk and slivers", () => {
  assert.deepEqual(parseZoom("0,96"), [0, 96]);
  assert.deepEqual(parseZoom("-12.5,30"), [-12.5, 30]);
  assert.equal(parseZoom("10,12"), null);
  assert.equal(parseZoom("abc"), null);
  assert.equal(parseZoom(null), null);
});
