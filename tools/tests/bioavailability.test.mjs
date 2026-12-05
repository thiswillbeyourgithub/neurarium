// Unit tests for public/js/bioavailability.js (bioavailability wording),
// run by tools/tests/test_js_units.py via `node --test`. Built with the help of Claude Code.
import test from "node:test";
import assert from "node:assert/strict";
import { formatBioavailability, formatPercent } from "../../public/js/bioavailability.js";

test("a figure reads as a single percent or a range", () => {
  assert.equal(formatPercent({ percent: 76.1 }), "76.1%");
  assert.equal(formatPercent({ percent: 76.1, percentMax: null }), "76.1%");
  assert.equal(formatPercent({ percent: 60, percentMax: 80 }), "60-80%");
});

test("a node reads as its capitalized route then its figure", () => {
  assert.equal(formatBioavailability({ routeLabel: "oral", percent: 76.1 }), "Oral: 76.1%");
  assert.equal(formatBioavailability({ routeLabel: "sous-cutanée", percent: 60, percentMax: 80 }),
    "Sous-cutanée: 60-80%");
  assert.equal(formatBioavailability({ routeLabel: "", percent: 5 }), ": 5%");
});
