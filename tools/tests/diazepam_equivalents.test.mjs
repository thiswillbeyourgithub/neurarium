// Unit tests for public/js/diazepam-equivalents.js (diazepam-equivalence wording),
// run by tools/tests/test_js_units.py via `node --test`. Built with the help of Claude Code.
import test from "node:test";
import assert from "node:assert/strict";
import { formatDose, formatEquivalent, formatStrength, ratio }
  from "../../public/js/diazepam-equivalents.js";

// The two i18n templates, as en.js writes them.
const row = (v) => `${v.dose} = ${v.ref} mg diazepam`;
const perMg = (v) => `${v.times}x diazepam per mg`;

test("a dose reads as a single figure or a range", () => {
  assert.equal(formatDose({ mg: 0.5 }), "0.5 mg");
  assert.equal(formatDose({ mg: 0.5, mgMax: null }), "0.5 mg");
  assert.equal(formatDose({ mg: 5, mgMax: 7.5 }), "5-7.5 mg");
});

test("a row keeps its own table's reference dose, never a rescaled one", () => {
  // Cloos 2021 and Horowitz 2026 on alprazolam: the same strength, two figures.
  assert.equal(formatEquivalent({ mg: 0.5, diazepamMg: 10 }, row), "0.5 mg = 10 mg diazepam");
  assert.equal(formatEquivalent({ mg: 0.25, diazepamMg: 5 }, row), "0.25 mg = 5 mg diazepam");
  assert.equal(formatEquivalent({ mg: 5, mgMax: 7.5, diazepamMg: 10 }, row),
    "5-7.5 mg = 10 mg diazepam");
});

test("the strength is the comparable invariant the two tables agree on", () => {
  assert.equal(ratio({ mg: 0.5, diazepamMg: 10 }), 20);
  assert.equal(ratio({ mg: 0.25, diazepamMg: 5 }), 20);
  // A range takes its mid-point, as the generator's ratio() does.
  assert.equal(ratio({ mg: 5, mgMax: 7.5, diazepamMg: 10 }), 1.6);
  assert.equal(ratio({ mg: 0, diazepamMg: 10 }), null);
});

test("the note rounds to 2 significant figures below 10, whole numbers above", () => {
  assert.equal(formatStrength({ mg: 0.5, diazepamMg: 10 }, perMg), "20x diazepam per mg");
  assert.equal(formatStrength({ mg: 5, mgMax: 7.5, diazepamMg: 10 }, perMg),
    "1.6x diazepam per mg");
  assert.equal(formatStrength({ mg: 15, diazepamMg: 10 }, perMg), "0.67x diazepam per mg");
  assert.equal(formatStrength({ mg: 0.3, diazepamMg: 10 }, perMg), "33x diazepam per mg");
});

test("a non-oral route is named first, the oral default never is", () => {
  const iv = { mg: 5, mgMax: 7.5, diazepamMg: 10 };
  assert.equal(formatStrength(iv, perMg, "intravenous"), "intravenous, 1.6x diazepam per mg");
  assert.equal(formatStrength(iv, perMg, null), "1.6x diazepam per mg");
  // No computable strength: the route label is still worth saying.
  assert.equal(formatStrength({ mg: 0, diazepamMg: 10 }, perMg, "intravenous"), "intravenous");
  assert.equal(formatStrength({ mg: 0, diazepamMg: 10 }, perMg), "");
});
