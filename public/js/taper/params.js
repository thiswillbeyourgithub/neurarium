// The taper planner's inputs read off one resolved drug (BETA): which half-life and
// time-to-peak drive the curve, which products build the doses, and which tier (A
// measured / B assumed / C fractional, see js/taper/model.js) sets the ED50. Pure, no
// DOM (tools/tests/taper_params.test.mjs). Built with the help of Claude Code.

import { halfLifeHours, oralDuration, TMAX_HOURS } from "../sim-model.js";
import { measuredEd50, bestTarget, ed50FromAnchor } from "./model.js";
import { releasesOf } from "./units.js";

/** Tier B's default assumption: the current dose occupies this share (%). */
export const DEFAULT_ANCHOR_PCT = 80;

/** Only oral releases the dose-unit corpus can hold, in vocabulary order. */
export const PLANNABLE = new Set(["ir", "xr", "dr", "odt", "sublingual"]);

/** Drugs with at least one French dose unit, by label. */
export function plannableDrugs(drugs) {
  return (drugs || [])
    .filter((d) => (d.doseUnits || []).some((u) => PLANNABLE.has(u.release)))
    .sort((a, b) => a.label.localeCompare(b.label));
}

/** The releases a drug's units come in (immediate release first). */
export function drugReleases(drug) {
  const all = releasesOf(drug.doseUnits).filter((r) => PLANNABLE.has(r));
  return all.includes("ir") ? ["ir", ...all.filter((r) => r !== "ir")] : all;
}

const formulation = (drug, release) =>
  (drug.formulations || []).find((f) => f.release === release) || null;

/**
 * The half-lives the curve can follow: the parent (the release's own formulation T½
 * first, else the molecule's), then every metabolite with one. A range is taken at its
 * midpoint (sim-model `halfLifeHours`).
 * >>> halfLifeChoices(venlafaxine, "ir").map((c) => [c.key, c.hours])
 * [["parent", 5], ["o_desmethylvenlafaxine", 11]]
 */
export function halfLifeChoices(drug, release) {
  const out = [];
  const f = formulation(drug, release);
  const parent = halfLifeHours(f && f.halfLife) || halfLifeHours(drug.halfLife);
  if (parent) out.push({ key: "parent", name: drug.label, hours: parent, metabolite: false });
  for (const m of drug.metabolites || []) {
    const h = halfLifeHours(m.halfLife);
    if (h) out.push({ key: m.id, name: m.name, hours: h, metabolite: true });
  }
  return out;
}

/**
 * The parent's time-to-peak for this release: its formulation's sourced Tmax, else (for
 * immediate release only) the molecule's oral one; an extended-release product never
 * borrows the immediate-release peak. `{hours, assumed}`, `TMAX_HOURS` when nothing is
 * sourced.
 */
export function parentTmax(drug, release) {
  const f = formulation(drug, release);
  const own = halfLifeHours(f && f.tmax)
    || (release === "ir" ? halfLifeHours(oralDuration(drug, "tmax")) : null);
  return own ? { hours: own, assumed: false } : { hours: TMAX_HOURS, assumed: true };
}

/**
 * The time-to-peak the curve uses for the chosen half-life. For a metabolite, the
 * parent's elimination is taken as its input (formation rate-limited by the parent's
 * clearance, the parent's own absorption neglected): the peak of a chain dose -> parent
 * (rate kp) -> metabolite (rate km) is ln(kp/km)/(kp-km), 1/k when the two are equal.
 */
export function curveTmax(drug, release, choice) {
  const tp = parentTmax(drug, release);
  if (!choice || !choice.metabolite) return tp;
  const parent = halfLifeChoices(drug, release).find((c) => c.key === "parent");
  if (!parent) return tp;
  const kp = Math.LN2 / parent.hours;
  const km = Math.LN2 / choice.hours;
  const hours = Math.abs(kp - km) < 1e-9 * kp ? 1 / kp : Math.log(kp / km) / (kp - km);
  return { hours: Math.max(hours, tp.hours), assumed: tp.assumed };
}

/** Whether tier A is available (a measured PET figure the model can convert). */
export const hasMeasured = (drug) => bestTarget(drug.occupancy) !== null;

/**
 * The ED50 for a tier: A from the drug's measured PET nodes on its best target, B from
 * the visitor's anchor ("`anchorDose` mg occupies `anchorPct` %"), C none.
 * Returns `{tier, ed50, target, targetName, used}` (ed50 null for C or an unusable anchor).
 */
export function resolveEd50(drug, tier, { anchorDose, anchorPct } = {}) {
  if (tier === "A") {
    const target = bestTarget(drug.occupancy);
    const m = target && measuredEd50(drug.occupancy, target);
    if (m) {
      const node = m.used[0];
      return { tier, ed50: m.ed50, target, targetName: node.targetName || target, used: m.used };
    }
  }
  if (tier === "B") {
    return { tier, ed50: ed50FromAnchor(anchorDose, anchorPct), target: null, targetName: null,
      used: [] };
  }
  return { tier: "C", ed50: null, target: null, targetName: null, used: [] };
}

/** One dose-unit row's planner label: "25 mg tablet (TERCIAN 25 mg)". */
export function unitLabel(row) {
  const product = (row.products || [])[0];
  const base = `${Number(row.amount)} ${row.unit} ${String(row.perLabel || row.per).toLowerCase()}`;
  return product ? `${base} (${product.name})` : base;
}

/** The enzymes that clear the drug (role substrate), by label, for the warning. */
export function clearingEnzymes(drug) {
  const seen = new Set();
  for (const e of drug.enzymes || []) if (e.role === "substrate") seen.add(e.label || e.enzyme);
  return [...seen];
}
