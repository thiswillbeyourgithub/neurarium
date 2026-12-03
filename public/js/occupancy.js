// Target occupancy (BETA): the drug panel's "Brain target occupancy" section (node kind
// drug_occupancy, data_generators/occupancy.py; mapped in js/data/drug-facts.js). One
// node per (target, measure, figures) a human PET / SPECT study measured: the dose (ED50)
// or plasma level (EC50) occupying half the target, or the occupancy at one dose. The
// measure / regimen labels come from meta.occupancy_measures / occupancy_regimens. Pure
// helpers only (no DOM), so tools/tests/occupancy.test.mjs can pin the wording.
// Built with the help of Claude Code.

const num = (v) => String(Number(v));

/**
 * The node's figure with its unit: "76-85%", "14.4 mg", "3.6 ng/mL".
 * @param {{value: number, valueMax?: ?number, unit: string}} n
 */
export function formatFigure(n) {
  const fig = num(n.value) + (n.valueMax != null ? `-${num(n.valueMax)}` : "");
  return n.unit === "%" ? `${fig}%` : `${fig} ${n.unit}`;
}

/**
 * One node as a row label, `atDose` the localized "{pct} at {dose}" template:
 * "76-85% at 75 mg (repeated dosing)", "dose for 50% occupancy (ED50): 14.4 mg".
 * @param {object} n a resolved node (drug-facts.js)
 * @param {string} atDose template with {pct} and {dose}
 */
export function formatOccupancy(n, atDose) {
  const body = n.measure === "at_dose"
    ? atDose.replace("{pct}", formatFigure(n)).replace("{dose}", `${num(n.dose)} ${n.doseUnit}`)
    : `${n.measureLabel}: ${formatFigure(n)}`;
  return n.regimenLabel ? `${body} (${n.regimenLabel})` : body;
}

/**
 * Split a drug's rows by target, first-seen order (the generator sorts them by target
 * then measure): [{target, label, rows}].
 * @param {Array<{target: string, targetName: string}>} rows
 */
export function groupOccupancy(rows) {
  const out = new Map();
  for (const r of rows || []) {
    if (!out.has(r.target)) out.set(r.target, { target: r.target, label: r.targetName, rows: [] });
    out.get(r.target).rows.push(r);
  }
  return [...out.values()];
}
