// Unit tests for public/js/taper/units.js (the taper planner's pill-cutter rule and
// prescription count), run by `node --test tools/tests/taper_units.test.mjs` and, from
// the Python suite, by tools/tests/test_js_units.py. Pure functions only.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  plannerParts, releasesOf, plannerUnits, prescription, describePieces, unitKey,
} from "../../public/js/taper/units.js";
import { doseTable, planTaper } from "../../public/js/taper/model.js";

const row = (per, release, amount, parts = 1) => ({ per, release, amount, parts, unit: "mg" });

test("pill cutter: any IR tablet splits in 4, capsules / ODT / drops never", () => {
  assert.equal(plannerParts(row("tablet", "ir", 50, 1)), 4);   // unscored, cutter assumed
  assert.equal(plannerParts(row("tablet", "ir", 25, 2)), 4);
  assert.equal(plannerParts(row("capsule", "ir", 20)), 1);
  assert.equal(plannerParts(row("tablet", "odt", 10)), 1);
  assert.equal(plannerParts(row("tablet", "dr", 20)), 1);
  assert.equal(plannerParts(row("drop", "ir", 1)), 1);
  assert.equal(plannerParts(row("sachet", "ir", 3, 1)), 1);
});

test("extended release keeps only its sourced label split", () => {
  assert.equal(plannerParts(row("tablet", "xr", 400, 2)), 2);   // Teralithe LP, scored
  assert.equal(plannerParts(row("tablet", "xr", 150, 1)), 1);
  assert.equal(plannerParts(row("capsule", "xr", 37.5)), 1);
});

test("plannerUnits keeps the given releases in order and honours unticked forms", () => {
  const rows = [row("capsule", "xr", 37.5), row("tablet", "ir", 25, 2), row("tablet", "ir", 100, 2),
    row("drop", "ir", 1)];
  assert.deepEqual(releasesOf(rows), ["xr", "ir"]);
  const label = (r) => `${r.amount} mg ${r.per}`;
  const ir = plannerUnits(rows, ["ir"], label, new Set([unitKey(rows[3])]));
  assert.deepEqual(ir.map((u) => [u.label, u.parts]), [["25 mg tablet", 4], ["100 mg tablet", 4]]);
  // Both releases at once, immediate release first as asked, each unit naming its release.
  assert.deepEqual(plannerUnits(rows, ["ir", "xr"], label).map((u) => [u.strength, u.release]),
    [[25, "ir"], [100, "ir"], [1, "ir"], [37.5, "xr"]]);
});

test("prescription pools a cut tablet's pieces across intakes", () => {
  const { pieces } = doseTable([{ label: "25 mg tablet", strength: 25, parts: 4 }], 100);
  const out = prescription([{ mg: 6.25 }, { mg: 6.25 }, { mg: 12.5 }, { mg: 25 }], pieces);
  // 0.25 + 0.25 + 0.5 + 1 = 2 tablets exactly, not 3 or 4.
  assert.deepEqual(out.rows.map((r) => [r.label, r.units]), [["25 mg tablet", 2]]);
  assert.equal(out.unmade, 0);
  assert.equal(prescription([{ mg: 7 }], pieces).unmade, 1);
});

test("prescription over a whole venlafaxine-like plan counts capsules", () => {
  const units = [{ label: "37.5 mg capsule", strength: 37.5, parts: 1 },
    { label: "75 mg capsule", strength: 75, parts: 1 }];
  const plan = planTaper({ d0: 150, days: 28, steps: 4, ed50: null, halfLifeH: 5, tmaxH: 6,
    units, window: [8, 22], maxPerDay: 2 });
  assert.ok(plan.intakes.length > 0);
  assert.ok(plan.intakes.every((i) => i.t >= 0 && i.t < 28 * 24));
  const total = plan.intakes.reduce((a, i) => a + i.mg, 0);
  const out = prescription(plan.intakes, plan.pieces);
  assert.equal(out.unmade, 0);
  const mg = out.rows.reduce((a, r) => a + r.units * r.strength, 0);
  close(mg, total);   // capsules are never cut, so units × strength is exactly the total
});

test("describePieces writes fractions as glyphs, biggest piece first", () => {
  assert.equal(describePieces([
    { label: "25 mg tablet", strength: 25, frac: 0.25, count: 1 },
    { label: "100 mg tablet", strength: 100, frac: 1, count: 1 },
  ]), "1 × 100 mg tablet + 1 × ¼ 25 mg tablet");
});

function close(a, b, tol = 1e-6) {
  assert.ok(Math.abs(a - b) <= tol, `${a} != ${b}`);
}

test("two products of one strength are two checkboxes: unticking one keeps the other", () => {
  // Alprazolam's 0.25 mg comes as a plain tablet and a scored one: two rows, one strength.
  const rows = [row("tablet", "ir", 0.25, 1), row("tablet", "ir", 0.25, 2)];
  assert.notEqual(unitKey(rows[0]), unitKey(rows[1]));
  const left = plannerUnits(rows, ["ir"], (r) => `${r.amount} ${r.per}`, new Set([unitKey(rows[0])]));
  assert.equal(left.length, 1);
  assert.equal(left[0].row, rows[1]);
});
