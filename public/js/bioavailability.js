// Bioavailability (BETA): the drug panel's "Bioavailability" section (node kind
// drug_bioavailability, data_generators/bioavailability.py; mapped in
// js/data/drug-facts.js). One node per (drug, route): the share of a dose that reaches
// the circulation by that route, a single figure or a range, the route labels coming
// from meta.bioavailability_routes. Pure helpers only (no DOM), so
// tools/tests/bioavailability.test.mjs can pin the wording.
// Built with the help of Claude Code.

const num = (v) => String(Number(v));

/**
 * The node's figure: "76.1%", "60-80%".
 * @param {{percent: number, percentMax?: ?number}} n
 */
export function formatPercent(n) {
  return num(n.percent) + (n.percentMax != null ? `-${num(n.percentMax)}` : "") + "%";
}

/**
 * One node as a row label, the route capitalized: "Oral: 76.1%".
 * @param {{routeLabel: string, percent: number, percentMax?: ?number}} n
 */
export function formatBioavailability(n) {
  const r = n.routeLabel || "";
  return `${r.charAt(0).toUpperCase()}${r.slice(1)}: ${formatPercent(n)}`;
}
