// Unit tests for public/js/dose-units.js (dose-unit wording + grouping),
// run by tools/tests/test_js_units.py via `node --test`. Built with the help of Claude Code.
import test from "node:test";
import assert from "node:assert/strict";
import { formatDoseUnit, formatProducts, groupDoseUnits } from "../../public/js/dose-units.js";

const SPLIT = "splits into {n} equal doses";
const tab = { per: "tablet", perLabel: "tablet", amount: 25, unit: "mg",
  releaseLabel: "Immediate release", parts: 2,
  products: [{ cis: "1", name: "TERCIAN 25 mg" }, { cis: "2", name: "CYAMEMAZINE ARROW 25 mg" }] };

test("a scored tablet says how many equal doses it splits into, a whole one does not", () => {
  assert.equal(formatDoseUnit(tab, SPLIT), "25 mg, immediate release, splits into 2 equal doses");
  assert.equal(formatDoseUnit({ ...tab, amount: 37.5, parts: 1, releaseLabel: "Extended release" }, SPLIT),
    "37.5 mg, extended release");
  assert.equal(formatDoseUnit({ ...tab, amount: 0.3333, parts: 1 }, SPLIT), "0.3333 mg, immediate release");
});

test("products are listed by name", () => {
  assert.equal(formatProducts(tab), "TERCIAN 25 mg, CYAMEMAZINE ARROW 25 mg");
  assert.equal(formatProducts({}), "");
});

test("rows group by unit in first-seen order", () => {
  const drop = { ...tab, per: "drop", perLabel: "drop", amount: 1, parts: 1 };
  const g = groupDoseUnits([tab, { ...tab, amount: 100 }, drop]);
  assert.deepEqual(g.map((x) => [x.per, x.label, x.rows.length]), [["tablet", "tablet", 2], ["drop", "drop", 1]]);
  assert.deepEqual(groupDoseUnits(undefined), []);
});
