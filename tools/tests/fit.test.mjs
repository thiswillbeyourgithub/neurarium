// Unit tests for public/js/scene/fit.js: the pure framing maths behind a focus that
// spreads the brain (a structure collective searched from the box framed the assembled
// layout and only its own members, so it zoomed in near the center while the spread
// blew its lit pathways out of shot). Run by tools/tests/test_js_units.py via `node --test`.
import test from "node:test";
import assert from "node:assert/strict";
import { EXPLODE_STRENGTH, fitDepth, spreadCenter, withPathwayEnds }
  from "../../public/js/scene/fit.js";

const v = (x, y, z) => ({ x, y, z });

test("spreadCenter is where applyExplode puts a region", () => {
  assert.deepEqual(spreadCenter(v(2, 0, 0), v(1, 0, 0), 0), v(2, 0, 0));
  assert.deepEqual(spreadCenter(v(2, 0, 0), v(1, 0, 0), 1), v(2 + 2 * EXPLODE_STRENGTH, 0, 0));
  // |base| = 5 pushed along a unit dir by 5 * 0.5 * 2.5 = 6.25
  const c = spreadCenter(v(3, 4, 0), v(0.6, 0.8, 0), 0.5);
  assert.ok(Math.abs(c.x - (3 + 0.6 * 6.25)) < 1e-9 && Math.abs(c.y - (4 + 0.8 * 6.25)) < 1e-9);
});

// Looking down -z from +z: right is +x, up is +y, the camera sits along +z.
const FRONT = { dir: v(0, 0, 1), right: v(1, 0, 0), up: v(0, 1, 0) };

test("fitDepth: how far back the camera sits to keep a point in view", () => {
  assert.equal(fitDepth(v(0, 0, 0), FRONT, 0.5, 0.5), 0);
  assert.equal(fitDepth(v(2, 0, 0), FRONT, 0.5, 0.5), 4); // 2 / tan 0.5
  assert.equal(fitDepth(v(0, -1, 0), FRONT, 1, 0.25), 4); // the narrower vertical half-FOV binds
  assert.equal(fitDepth(v(2, 0, 3), FRONT, 0.5, 0.5), 7); // a point nearer the camera needs 3 more
});

test("a spread set needs the camera farther back than assembled (the collective bug)", () => {
  // Two deep nuclei either side of the midline, 0.2 wide: assembled their outer
  // edges sit 0.7 from the center, spread 0.5 + 0.5 * 2.5 = 1.75 + 0.2 = 1.95.
  const nuclei = [{ base: v(0.5, 0, 0), dir: v(1, 0, 0) }, { base: v(-0.5, 0, 0), dir: v(-1, 0, 0) }];
  const depth = (amount) => Math.max(...nuclei.map((n) => {
    const c = spreadCenter(n.base, n.dir, amount);
    return fitDepth(v(c.x + 0.2 * n.dir.x, c.y, c.z), FRONT, 0.5, 0.5);
  }));
  assert.ok(Math.abs(depth(0) - 1.4) < 1e-9);
  assert.ok(Math.abs(depth(1) - 3.9) < 1e-9);
});

test("withPathwayEnds adds both ends of every arrow touching a member, once", () => {
  const [caudate, frontal, pallidum, thalamus] = ["caudate", "frontal", "pallidum", "thalamus"];
  const arrows = [
    { fromMesh: frontal, toMesh: caudate }, // in
    { fromMesh: caudate, toMesh: pallidum }, // out
    { fromMesh: thalamus, toMesh: frontal }, // elsewhere: not lit, not framed
    { fromMesh: frontal, toMesh: caudate }, // the twin of the first: no duplicate
  ];
  assert.deepEqual(withPathwayEnds([caudate], arrows), [caudate, frontal, pallidum]);
  assert.deepEqual(withPathwayEnds([thalamus], []), [thalamus]);
});
