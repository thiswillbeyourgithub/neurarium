// Diazepam equivalence (BETA): the drug panel's "Diazepam-equivalent dose" section
// (node kind drug_diazepam_equivalent, data_generators/diazepam_equivalents.py; mapped
// in js/data/drug-facts.js). One node per (drug, published table): the dose a table puts
// level with its own reference dose of diazepam, which is why a drug can carry two rows
// (Cloos 2021 tabulates against 10 mg, Horowitz 2026 against 5 mg). Each row keeps the
// figures its own table writes, so the comparable number (how many milligrams of
// diazepam one milligram of the drug stands for) is computed here, never stored.
// Pure helpers only (no DOM), so tools/tests/diazepam_equivalents.test.mjs can pin the
// wording. Built with the help of Claude Code.

import { num, numRange } from "./util.js";

/**
 * The drug-side dose with its unit: "0.5 mg", "5-7.5 mg".
 * @param {{mg: number, mgMax?: ?number}} n
 */
export function formatDose(n) {
  return `${numRange(n.mg, n.mgMax)} mg`;
}

/**
 * One node as a row label: "0.5 mg = 10 mg diazepam". `template` is drug.diazepamRow.
 * @param {{mg: number, mgMax?: ?number, diazepamMg: number}} n
 * @param {(vars: object) => string} template
 */
export function formatEquivalent(n, template) {
  return template({ dose: formatDose(n), ref: num(n.diazepamMg) });
}

/**
 * How many milligrams of diazepam one milligram of the drug stands for (a range takes
 * its mid-point, as the generator's ratio() does), or null when the dose is missing.
 * @param {{mg: number, mgMax?: ?number, diazepamMg: number}} n
 */
export function ratio(n) {
  const mg = n.mgMax != null ? (n.mg + n.mgMax) / 2 : n.mg;
  return mg > 0 ? n.diazepamMg / mg : null;
}

/**
 * The row's note: the derived strength, the route first when it is not the oral one
 * every table is about ("intravenous, 2x diazepam per mg"). `template` is
 * drug.diazepamPerMg; `routeLabel` is passed only for a non-default route.
 * @param {{mg: number, mgMax?: ?number, diazepamMg: number}} n
 */
export function formatStrength(n, template, routeLabel = null) {
  const r = ratio(n);
  if (r == null) return routeLabel || "";
  // 2 significant figures below 10 (0.67x, 1.3x), whole numbers above (20x).
  const times = num(r >= 10 ? Math.round(r) : Number(r.toPrecision(2)));
  const strength = template({ times });
  return routeLabel ? `${routeLabel}, ${strength}` : strength;
}
