// Dose units (BETA): the drug panel's "Dose units (France)" section (node kind
// drug_dose_units, data_generators/dose_units.py; mapped in js/data/drug-facts.js). One
// node per (unit, release, mg per unit, equal parts) a French marketed oral product
// offers, e.g. {per: "tablet", release: "ir", amount: 25, parts: 2} for Tercian 25 mg.
// The taper planner (taper.html) builds every reachable daily amount out of these. Pure
// helpers only (no DOM), so tools/tests/dose_units.test.mjs can pin the wording.
// Built with the help of Claude Code.

const num = (v) => String(Number(v));

/**
 * One node's row label: "25 mg, immediate release, splits into 2 equal doses".
 * @param {{amount: number, unit: string, releaseLabel: string, parts: number}} n
 *   resolved node (drug-facts.js)
 * @param {string} split localized "{n}" template for a scored tablet
 */
export function formatDoseUnit(n, split) {
  const parts = [`${num(n.amount)} ${n.unit}`, n.releaseLabel.toLowerCase()];
  if (n.parts > 1) parts.push(split.replace("{n}", String(n.parts)));
  return parts.join(", ");
}

/** The products offering a unit, by name: "TERCIAN 25 mg, CYAMEMAZINE ARROW 25 mg". */
export function formatProducts(n) {
  return (n.products || []).map((p) => p.name).join(", ");
}

/**
 * Split a drug's rows by unit (tablet, capsule, drop...), first-seen order (the
 * generator sorts them by dose_units.PERS order).
 * @returns {{per: string, label: string, rows: object[]}[]}
 */
export function groupDoseUnits(rows) {
  const out = new Map();
  for (const r of rows || []) {
    if (!out.has(r.per)) out.set(r.per, { per: r.per, label: r.perLabel, rows: [] });
    out.get(r.per).rows.push(r);
  }
  return [...out.values()];
}
