// Unit tests for public/js/taper/params.js (what the taper planner reads off one drug),
// run by `node --test tools/tests/taper_params.test.mjs` and, from the Python suite, by
// tools/tests/test_js_units.py. Hand-written drug objects shaped like the resolved data.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  plannableDrugs, drugReleases, halfLifeChoices, parentTmax, curveTmax, resolveEd50,
  unitLabel, clearingEnzymes, hasMeasured,
} from "../../public/js/taper/params.js";
import { TMAX_HOURS } from "../../public/js/sim-model.js";

const venlafaxine = {
  id: "venlafaxine", label: "Venlafaxine",
  halfLife: { hours: 3, hours_max: 7 },
  formulations: [{ release: "ir", tmax: { hours: 2 } }, { release: "xr", tmax: null }],
  metabolites: [{ id: "odv", name: "Desvenlafaxine", halfLife: { hours: 9, hours_max: 13 } },
    { id: "nope", name: "No T½", halfLife: null }],
  doseUnits: [{ per: "capsule", release: "xr", amount: 37.5 }, { per: "tablet", release: "ir", amount: 50 }],
  enzymes: [{ enzyme: "cyp2d6", label: "CYP2D6", role: "substrate" },
    { enzyme: "cyp3a4", label: "CYP3A4", role: "substrate" },
    { enzyme: "cyp2d6", label: "CYP2D6", role: "inhibitor" }],
  occupancy: [],
};

test("plannable drugs are the ones with an oral French unit", () => {
  const out = plannableDrugs([venlafaxine, { label: "A", doseUnits: [] },
    { label: "Patch", doseUnits: [{ release: "transdermal" }] }]);
  assert.deepEqual(out.map((d) => d.label), ["Venlafaxine"]);
  assert.deepEqual(drugReleases(venlafaxine), ["ir", "xr"]);
});

test("half-life choices: parent midpoint, then metabolites that have one", () => {
  assert.deepEqual(halfLifeChoices(venlafaxine, "ir").map((c) => [c.key, c.hours]),
    [["parent", 5], ["odv", 11]]);
});

test("an extended-release product never borrows the immediate-release peak", () => {
  assert.deepEqual(parentTmax(venlafaxine, "ir"), { hours: 2, assumed: false });
  assert.deepEqual(parentTmax(venlafaxine, "xr"), { hours: TMAX_HOURS, assumed: true });
});

test("a metabolite peaks when the parent-limited chain does", () => {
  const odv = halfLifeChoices(venlafaxine, "ir")[1];
  const kp = Math.LN2 / 5, km = Math.LN2 / 11;
  const want = Math.log(kp / km) / (kp - km);   // about 11.2 h
  assert.ok(Math.abs(curveTmax(venlafaxine, "ir", odv).hours - want) < 1e-9);
  const same = { key: "x", hours: 5, metabolite: true };
  assert.ok(Math.abs(curveTmax(venlafaxine, "ir", same).hours - 5 / Math.LN2) < 1e-9);
});

test("tiers: A from PET nodes, B from the anchor, C otherwise", () => {
  assert.equal(hasMeasured(venlafaxine), false);
  assert.equal(resolveEd50(venlafaxine, "A").tier, "C");   // no measured node: falls to C
  const b = resolveEd50(venlafaxine, "B", { anchorDose: 150, anchorPct: 80 });
  assert.equal(b.ed50, 37.5);
  const drug = { occupancy: [{ target: "sert", targetName: "SERT", measure: "ed50", unit: "mg", value: 9 }] };
  const a = resolveEd50(drug, "A");
  assert.deepEqual([a.tier, a.targetName], ["A", "SERT"]);
  assert.ok(Math.abs(a.ed50 - 9) < 1e-9);   // geometric mean of one value
});

test("labels and enzymes", () => {
  assert.equal(unitLabel({ amount: 25, unit: "mg", perLabel: "Tablet",
    products: [{ name: "TERCIAN 25 mg" }] }), "25 mg tablet (TERCIAN 25 mg)");
  assert.equal(unitLabel({ amount: 1, unit: "mg", per: "drop" }), "1 mg drop");
  assert.deepEqual(clearingEnzymes(venlafaxine), ["CYP2D6", "CYP3A4"]);
});
