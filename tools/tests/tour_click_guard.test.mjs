// swallowsClick (public/js/tour/index.js): the tour's click guard drops a visitor's stray
// press, but never the tour's own synthetic clicks, which a step's before() uses to open a
// section or the search. Swallowing those left step "Show or hide the brain" ringing a cube
// menu that never opened.
import { test } from "node:test";
import assert from "node:assert/strict";
import { swallowsClick } from "../../public/js/tour/index.js";

const target = { id: "drugs-toggle" };
const bubble = { contains: (el) => el === bubbleChild };
const bubbleChild = { id: "next" };
const st = (over = {}) => ({ active: true, bubble, isAllowed: () => false, ...over });

test("a real stray press during a step is swallowed", () => {
  assert.equal(swallowsClick({ isTrusted: true, target }, st()), true);
});

test("a synthetic click from the tour's own before() goes through", () => {
  assert.equal(swallowsClick({ isTrusted: false, target }, st()), false);
});

test("a real press on the step's allowed control or the bubble goes through", () => {
  assert.equal(swallowsClick({ isTrusted: true, target }, st({ isAllowed: (el) => el === target })), false);
  assert.equal(swallowsClick({ isTrusted: true, target: bubbleChild }, st()), false);
});

test("nothing is swallowed while no tour runs", () => {
  assert.equal(swallowsClick({ isTrusted: true, target }, st({ active: false })), false);
});
