// Unit tests for public/js/scene/spread.js, the Separate amount's single writer. The bug it
// fixes: opening `#tabs=collective:dorsal_striatum&explode=1` restored the slider to 100%,
// then the launch click (intro, or the animations-off reset) assembled the brain without
// touching the slider, so slider and brain disagreed. Run by tools/tests/test_js_units.py.
import test from "node:test";
import assert from "node:assert/strict";
import { createSpread, launchPlan } from "../../public/js/scene/spread.js";

function rig() {
  const slider = { value: "0" };
  const laid = [];
  let syncs = 0;
  const spread = createSpread({ slider, layout: (a) => laid.push(a), onChange: () => syncs++ });
  return { slider, laid, spread, syncs: () => syncs };
}

test("set writes the slider, the layout and the URL together", () => {
  const r = rig();
  r.spread.set(0.6);
  assert.equal(r.slider.value, "0.6");
  assert.deepEqual(r.laid, [0.6]);
  assert.equal(r.syncs(), 1);
  assert.equal(r.spread.get(), 0.6);
});

test("claiming stops the previous owner, a manual claim (null) stops any animation", () => {
  const r = rig();
  const stopped = [];
  const intro = () => stopped.push("intro");
  const auto = () => stopped.push("auto");
  r.spread.claim(intro);
  r.spread.claim(auto); // auto-spread takes over: the intro stops
  assert.deepEqual(stopped, ["intro"]);
  r.spread.claim(auto); // re-claiming by the same owner does not stop itself
  assert.deepEqual(stopped, ["intro"]);
  r.spread.claim(null); // the visitor drags the slider
  assert.deepEqual(stopped, ["intro", "auto"]);
});

test("release only frees the spread for its own owner", () => {
  const r = rig();
  const stopped = [];
  const a = () => stopped.push("a");
  const b = () => stopped.push("b");
  r.spread.claim(a);
  r.spread.release(b); // not the owner: no effect
  r.spread.claim(null);
  assert.deepEqual(stopped, ["a"]);
  r.spread.claim(b);
  r.spread.release(b); // finished by itself
  r.spread.claim(null);
  assert.deepEqual(stopped, ["a"]); // b was not stopped again
});

const base = { pinned: false, restored: false, framed: false, animations: true };

test("launchPlan: a restored link is never assembled over (the desync)", () => {
  for (const animations of [true, false]) {
    const plan = launchPlan({ ...base, restored: true, framed: true, animations });
    assert.equal(plan.intro, false);
    assert.equal(plan.assemble, false);
    assert.equal(plan.frame, false); // the focus framed the camera already
    assert.equal(plan.settle, "now");
  }
  assert.equal(launchPlan({ ...base, restored: true }).frame, true);
});

test("launchPlan: a fresh visit plays the intro, or assembles at once without animations", () => {
  assert.deepEqual(launchPlan(base), { frame: true, intro: true, assemble: false, settle: null });
  assert.deepEqual(launchPlan({ ...base, animations: false }),
    { frame: true, intro: false, assemble: true, settle: "completed" });
});

test("launchPlan: a pinned ?explode= query wins over everything", () => {
  const plan = launchPlan({ ...base, pinned: true, restored: true });
  assert.deepEqual(plan, { frame: false, intro: false, assemble: false, settle: "now" });
});
