// Unit tests for public/js/occupancy.js (PET occupancy wording + grouping),
// run by tools/tests/test_js_units.py via `node --test`. Built with the help of Claude Code.
import test from "node:test";
import assert from "node:assert/strict";
import { formatFigure, formatOccupancy, groupOccupancy } from "../../public/js/occupancy.js";

const AT = "{pct} at {dose}";

test("a figure carries its unit, a percentage glued, a range dashed", () => {
  assert.equal(formatFigure({ value: 76, valueMax: 85, unit: "%" }), "76-85%");
  assert.equal(formatFigure({ value: 14.4, valueMax: null, unit: "mg" }), "14.4 mg");
  assert.equal(formatFigure({ value: 3.6, unit: "ng/mL" }), "3.6 ng/mL");
});

test("an at-dose node reads as occupancy at the dose, a 50% measure by its label", () => {
  const at = { measure: "at_dose", value: 80, unit: "%", dose: 75, doseUnit: "mg",
    regimenLabel: "repeated dosing" };
  assert.equal(formatOccupancy(at, AT), "80% at 75 mg (repeated dosing)");
  assert.equal(formatOccupancy({ ...at, regimenLabel: null }, "{pct} à {dose}"), "80% à 75 mg");
  const ed = { measure: "ed50", measureLabel: "ED50", value: 5.8, unit: "mg" };
  assert.equal(formatOccupancy(ed, AT), "ED50: 5.8 mg");
});

test("rows group by target in first-seen order", () => {
  const rows = [{ target: "sert", targetName: "SERT" }, { target: "net", targetName: "NET" },
    { target: "sert", targetName: "SERT" }];
  assert.deepEqual(groupOccupancy(rows).map((g) => [g.label, g.rows.length]),
    [["SERT", 2], ["NET", 1]]);
  assert.deepEqual(groupOccupancy(undefined), []);
});
