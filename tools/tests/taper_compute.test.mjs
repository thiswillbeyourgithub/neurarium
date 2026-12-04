// Unit tests for public/js/taper/compute.js (the taper page's pure entry: form state ->
// plan + prescription + warnings), run by `node --test tools/tests/taper_compute.test.mjs`
// and, from the Python suite, by tools/tests/test_js_units.py.
import { test } from "node:test";
import assert from "node:assert/strict";
import { computeTaper, defaultDose, patternDose } from "../../public/js/taper/compute.js";
import { unitLabel } from "../../public/js/taper/params.js";

const unit = (per, release, amount) => ({ per, release, amount, unit: "mg", parts: 1,
  perLabel: per, products: [] });

const venlafaxine = {
  id: "venlafaxine", label: "Venlafaxine",
  halfLife: { hours: 3, hours_max: 7 },
  formulations: [{ release: "ir", tmax: { hours: 2 } }, { release: "xr", tmax: null }],
  metabolites: [{ id: "odv", name: "Desvenlafaxine", halfLife: { hours: 9, hours_max: 13 } }],
  doseUnits: [unit("capsule", "xr", 37.5), unit("capsule", "xr", 75), unit("tablet", "ir", 50)],
  enzymes: [{ enzyme: "cyp2d6", label: "CYP2D6", role: "substrate" }],
  occupancy: [{ target: "sert", targetName: "SERT", measure: "ed50", unit: "mg", value: 10 }],
};

const keys = (r) => r.warnings.map((w) => w.key);

test("defaults: every release's units ticked, largest unit, tier A from the PET node", () => {
  const r = computeTaper(venlafaxine, {}, unitLabel);
  assert.deepEqual(r.releases, ["ir", "xr"]);
  assert.deepEqual(r.units.map((u) => [u.strength, u.release]), [[50, "ir"], [37.5, "xr"], [75, "xr"]]);
  // The IR tablet peaks at its sourced 2 h, the LP capsules at the assumed default.
  assert.equal(r.units[0].tmaxH, 2);
  assert.equal(r.tmax.hours, 2);
  assert.equal(r.d0, 75);
  assert.equal(r.ed.tier, "A");
  assert.equal(r.days, 56);
  assert.ok(r.plan.steps.length >= 1);
  assert.ok(keys(r).includes("enzymes"));
  assert.ok(keys(r).at(-1) === "notAdvice");
});

test("an extended-release plan has an assumed peak and counts capsules", () => {
  const r = computeTaper(venlafaxine, { dose: 150, weeks: 4, steps: 4,
    skip: new Set(["tablet:ir:50:1"]) }, unitLabel);
  assert.deepEqual(r.units.map((u) => u.release), ["xr", "xr"]);
  assert.ok(keys(r).includes("tmaxAssumed"));
  assert.equal(r.warnings.find((w) => w.key === "tmaxAssumed").params.form, "xr");
  assert.equal(r.rx.unmade, 0);
  assert.ok(r.rx.rows.every((row) => Number.isInteger(row.units)));
  assert.equal(defaultDose(r.units), 75);
});

test("the metabolite half-life, tier C and dropped units", () => {
  const r = computeTaper(venlafaxine, { hl: "odv", tier: "C",
    skip: new Set(["capsule:xr:75:1", "tablet:ir:50:1"]) }, unitLabel);
  assert.equal(r.choice.key, "odv");
  assert.deepEqual(r.units.map((u) => u.strength), [37.5]);
  assert.equal(r.allUnits.length, 3);
  assert.ok(keys(r).includes("metabolite") && keys(r).includes("tierC"));
  assert.equal(r.ed.ed50, null);
});

test("every unit dropped, or no half-life, is an error not a crash", () => {
  assert.equal(computeTaper(venlafaxine,
    { skip: new Set(["tablet:ir:50:1", "capsule:xr:37.5:1", "capsule:xr:75:1"]) }, unitLabel).error, "noUnits");
  assert.equal(computeTaper({ ...venlafaxine, halfLife: null, metabolites: [] }, {}, unitLabel)
    .error, "noHalfLife");
});

test("tier B takes its ED50 from the anchor, the current dose by default", () => {
  // 75 mg (the largest unit) occupying 80% -> ED50 = 75 * (1 - 0.8) / 0.8 = 18.75 mg.
  const dflt = computeTaper(venlafaxine, { tier: "B" }, unitLabel);
  assert.equal(dflt.ed.tier, "B");
  assert.ok(Math.abs(dflt.ed.ed50 - 18.75) < 1e-9, String(dflt.ed.ed50));
  assert.ok(keys(dflt).includes("tierB"));
  const set = computeTaper(venlafaxine, { tier: "B", anchor: { dose: 150, pct: 80 } }, unitLabel);
  assert.ok(Math.abs(set.ed.ed50 - 37.5) < 1e-9, String(set.ed.ed50));
});

test("a current dose the products cannot make is flagged", () => {
  const r = computeTaper(venlafaxine, { dose: 20, skip: new Set(["tablet:ir:50:1"]) }, unitLabel);
  assert.ok(keys(r).includes("startOff"), keys(r).join());
  assert.equal(patternDose({ intakes: [{ mg: 37.5 }, { mg: 37.5 }], cycle: 2 }), 37.5);
});

test("only the IR tablet ticked: no assumed peak, the plan uses only it", () => {
  const r = computeTaper(venlafaxine, { skip: new Set(["capsule:xr:37.5:1", "capsule:xr:75:1"]) }, unitLabel);
  assert.equal(r.assumedTmax, null);
  assert.ok(!keys(r).includes("tmaxAssumed"));
  assert.deepEqual(r.rx.rows.map((row) => row.strength), [50]);
});

test("nonlinear kinetics: raised by the derived autoModulation or an authored addon", () => {
  // Paroxetine-like: a CYP2D6 substrate that also inhibits CYP2D6 (js/data/pk.js
  // autoModulation), the same test the drug panel's T½ chip uses (hasNonLinearPk).
  const inhibitor = { enzyme: "cyp2d6", label: "CYP2D6", role: "inhibitor", direction: -1 };
  const self = { ...venlafaxine, autoModulation: [inhibitor] };
  assert.ok(keys(computeTaper(self, {}, unitLabel)).includes("nonlinear"));
  assert.ok(!keys(computeTaper(venlafaxine, {}, unitLabel)).includes("nonlinear"));
  const addons = new Map([["drug:venlafaxine:drug.metabolism", [{ id: "x" }]]]);
  assert.ok(keys(computeTaper(venlafaxine, {}, unitLabel, addons)).includes("nonlinear"));
});

test("the thought-experiment disclaimer heads every plan's caveats", () => {
  assert.equal(keys(computeTaper(venlafaxine, {}, unitLabel))[0], "experiment");
});
