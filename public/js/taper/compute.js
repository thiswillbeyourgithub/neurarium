// The taper planner's one pure entry (BETA): form state + one resolved drug -> the plan,
// the prescription and the warnings the page draws. No DOM, so the whole page logic is
// tested in node (tools/tests/taper_compute.test.mjs); js/taper/main.js only draws what
// comes out. Built with the help of Claude Code.

import { planTaper, defaultSteps } from "./model.js";
import { plannerUnits, prescription } from "./units.js";
import { hasNonLinearPk } from "../data/pk.js";
import {
  drugReleases, halfLifeChoices, curveTmax, hasMeasured, resolveEd50, clearingEnzymes,
  DEFAULT_ANCHOR_PCT,
} from "./params.js";

/** The form's defaults, the values a URL key is left out for. */
export const DEFAULTS = Object.freeze({
  weeks: 8, window: [8, 22], maxPerDay: 2,
});

/** A step shorter than this many half-lives never reaches its own steady state. */
const STEADY_HALF_LIVES = 5;
/** The current dose counts as "not makeable" when its best fit misses by more. */
const START_TOLERANCE = 0.1;

/** The default current dose: the largest ticked unit (150 for venlafaxine LP). */
export function defaultDose(units) {
  return units.reduce((m, u) => Math.max(m, u.strength), 0) || null;
}

/** The tier the page opens on: A when a measured figure exists, else C. */
export const defaultTier = (drug) => (hasMeasured(drug) ? "A" : "C");

/**
 * Everything the page shows for one drug and form state.
 * `state`: `{dose?, weeks?, steps?, window?, maxPerDay?, hl?, tier?, anchor?: {dose,
 * pct}, skip?: Set}`, any field left out taking its default. Every release's units are
 * offered (the visitor unticks what is not at hand, `skip`), each absorbing at its own
 * release's time-to-peak; the half-lives are the first release's (immediate release when
 * there is one), since elimination belongs to the molecule.
 * `labelOf(row)` names a dose-unit row (js/taper/params.js `unitLabel`); `addonsBySlot`
 * (js/data/addons.js) lets an authored nonlinear-kinetics addon raise its caveat.
 * Returns `{error}` (`"noUnits"` / `"noHalfLife"`) or `{releases, allUnits, units,
 * choices, choice, tmax, assumedTmax, d0, days, steps, ed, plan, rx, warnings: [{key,
 * params}]}`, `tmax` the first ticked unit's peak (the plan's reference), `assumedTmax`
 * the first ticked unit's peak that had to be assumed (null when all are sourced).
 */
export function computeTaper(drug, state, labelOf, addonsBySlot = null) {
  const releases = drugReleases(drug);
  const allUnits = plannerUnits(drug.doseUnits, releases, labelOf);
  const ticked = plannerUnits(drug.doseUnits, releases, labelOf, state.skip || new Set());
  const base = { releases, allUnits, units: ticked };
  if (!ticked.length) return { ...base, error: "noUnits" };
  const choices = halfLifeChoices(drug, releases[0]);
  if (!choices.length) return { ...base, error: "noHalfLife" };
  const choice = choices.find((c) => c.key === state.hl) || choices[0];
  const peaks = new Map(releases.map((r) => [r, curveTmax(drug, r, choice)]));
  const units = ticked.map((u) => ({ ...u, tmaxH: peaks.get(u.release).hours }));
  const tmax = peaks.get(units[0].release);
  const assumed = units.find((u) => peaks.get(u.release).assumed);
  const assumedTmax = assumed ? { ...peaks.get(assumed.release),
    form: assumed.row.releaseLabel || assumed.release } : null;
  const d0 = state.dose > 0 ? state.dose : defaultDose(units);
  const days = Math.round((state.weeks > 0 ? state.weeks : DEFAULTS.weeks) * 7);
  const steps = state.steps > 0 ? Math.round(state.steps) : defaultSteps(days, choice.hours);
  const anchor = state.anchor || { dose: d0, pct: DEFAULT_ANCHOR_PCT };
  const ed = resolveEd50(drug, state.tier || defaultTier(drug),
    { anchorDose: anchor.dose, anchorPct: anchor.pct });
  const window = state.window || DEFAULTS.window;
  const plan = planTaper({
    d0, days, steps, ed50: ed.ed50, halfLifeH: choice.hours, tmaxH: tmax.hours, units,
    window, maxPerDay: state.maxPerDay || DEFAULTS.maxPerDay,
  });
  const rx = prescription(plan.intakes, plan.pieces);
  const out = { ...base, units, choices, choice, tmax, assumedTmax, d0, days, steps, anchor, ed,
    window, plan, rx };
  return { ...out, warnings: warningsFor(drug, { ...out, addonsBySlot }) };
}

/** Mean daily dose (mg/day) of one fitted pattern: what it delivers per cycle, per day. */
export const patternDose = (fit) =>
  fit.intakes.reduce((a, i) => a + i.mg, 0) / (fit.cycle || 1);

/**
 * The page's caveats, `[{key, params}]` (i18n keys under `taper.warn.`): the
 * thought-experiment disclaimer heads the list, then the most specific ones; the
 * shortcuts every plan shares close it.
 */
export function warningsFor(drug, r) {
  const w = [];
  const add = (key, params = {}) => w.push({ key, params });
  add("experiment");
  if (Math.abs(patternDose(r.plan.start) - r.d0) > START_TOLERANCE * r.d0) {
    add("startOff", { dose: r.d0, made: round(patternDose(r.plan.start)) });
  }
  const dropped = r.plan.steps.map((s, i) => (s.fit.intakes.length ? null : i + 1))
    .filter((n) => n !== null);
  if (dropped.length) add("unreachable", { steps: dropped.join(", ") });
  if (r.rx.unmade) add("unmade", { n: r.rx.unmade });
  const stepHours = 24 * r.days / r.steps;
  if (stepHours < STEADY_HALF_LIVES * r.choice.hours) {
    add("shortSteps", { days: round(r.days / r.steps), need: round(STEADY_HALF_LIVES * r.choice.hours / 24) });
  }
  if (r.assumedTmax) add("tmaxAssumed", { h: r.assumedTmax.hours, form: r.assumedTmax.form });
  if (r.choice.metabolite) add("metabolite", { name: r.choice.name });
  if (r.ed.tier === "B") add("tierB", { dose: r.anchor.dose, pct: r.anchor.pct });
  if (r.ed.tier === "C") add("tierC");
  if (hasNonLinearPk(drug, r.addonsBySlot)) add("nonlinear");
  add("linear");
  const enzymes = clearingEnzymes(drug);
  add(enzymes.length ? "enzymes" : "enzymesNone", { list: enzymes.join(", ") });
  add("adaptation");
  add("notAdvice");
  return w;
}

const round = (x) => Number(x.toPrecision(3));
