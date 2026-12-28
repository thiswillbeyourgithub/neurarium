// The taper planner model (BETA): pure functions, no DOM, so the maths is tested on
// its own (node --test, tools/tests/taper_model.test.mjs) and the page
// (js/taper/main.js) only draws what comes out of here. Built with the help of
// Claude Code.
//
// WHAT IT DOES: given a drug, the daily dose taken now, the dose sizes that can be
// made from the products on sale, the hours intakes are allowed and the total
// duration, it proposes a stepwise withdrawal where every step removes the SAME
// share of target occupancy (a "hyperbolic" taper: big cuts in mg early, tiny ones at
// the end), then fits each step's ideal dose to what the products allow, using the
// timing of intakes (two a day, one every other day, ...) to reach in-between
// averages a single pill cannot.
//
// HOW THE OCCUPANCY CURVE IS KNOWN, the three tiers (the page always says which):
//   A. a measured human PET / SPECT figure (node kind drug_occupancy): an ED50 in mg,
//      or an occupancy at a dose, converted with `ed50FromAnchor`;
//   B. an assumed anchor: "dose X occupies about Y%" (a reference dose and a class
//      occupancy), same conversion, shown as an assumption the visitor can edit;
//   C. no anchor: each step cuts the same FRACTION of the dose (`fractionTargets`),
//      ending on the smallest dose that can be made.
//
// SHORTCUTS, every one of them (the page's warnings repeat them):
//   1. One target, hyperbolic occupancy occ = C / (C + ED50) (Hill slope 1): no other
//      receptor, no competition, no regional difference.
//   2. One-compartment first-order kinetics with ONE half-life (parent or an active
//      metabolite, the visitor picks), absorption from the sourced time-to-peak
//      (sim-model `absorptionRate`). Concentration is expressed in "daily-dose
//      equivalents": the steady-state mean of D mg/day reads D, so an ED50 in mg/day
//      applies with no clearance, volume or bioavailability needed.
//   3. Equal occupancy decrements; receptor adaptation (why withdrawal symptoms lag
//      the dose) is NOT modeled: step length is only checked against the half-life.
//   4. The products are the ones marketed in France (BDPM), split in equal parts by the
//      cutting rule of js/taper/units.js (any immediate-release tablet in 2 or 4 with a
//      pill cutter, capsules and extended-release forms never beyond their label),
//      drops counted whole.

import { absorptionRate } from "../sim-model.js";

const LN2 = Math.log(2);
const SCALE = 1000;           // amounts are compared in integer micro-units of mg
const MAX_CELLS = 40000;      // cap on the dose-combination table
const SS_SAMPLES = 96;        // samples per day for a steady-state profile
export const MAX_CYCLE_DAYS = 3;

// ---- occupancy ----------------------------------------------------------------

/** Share (0..1) of the target occupied at concentration `c` (same unit as `ed50`). */
export function occupancy(c, ed50) {
  return c > 0 ? c / (c + ed50) : 0;
}

/** The concentration (or steady daily dose) occupying share `p` (0..1). */
export function doseForOccupancy(p, ed50) {
  if (!(p > 0)) return 0;
  return ed50 * p / (1 - p);
}

/** ED50 from one anchor "`dose` occupies `pct` %": dose·(100-pct)/pct. */
export function ed50FromAnchor(dose, pct) {
  if (!(dose > 0) || !(pct > 0) || !(pct < 100)) return null;
  return dose * (100 - pct) / pct;
}

/**
 * Tier A: the ED50 (mg) a drug's measured nodes imply for one target, the geometric
 * mean of every mg ED50 and every at-dose figure converted (a range at its midpoint).
 * Plasma EC50s are skipped (no clearance in the data to turn them into a dose).
 * Returns `{ed50, used: [nodes]}` or null.
 */
export function measuredEd50(nodes, target) {
  const used = [];
  const logs = [];
  for (const n of nodes || []) {
    if (n.target !== target) continue;
    // A non-human species marker means the figure was not measured in humans
    // (a modelled primate curve), so it never anchors tier A; the visitor can
    // still anchor tier B themselves.
    if (n.species && n.species !== "human") continue;
    const v = n.valueMax != null ? (n.value + n.valueMax) / 2 : n.value;
    let e = null;
    if (n.measure === "ed50" && n.unit === "mg") e = v;
    else if (n.measure === "at_dose" && n.doseUnit === "mg") e = ed50FromAnchor(n.dose, v);
    if (e > 0) { used.push(n); logs.push(Math.log(e)); }
  }
  if (!logs.length) return null;
  return { ed50: Math.exp(logs.reduce((a, b) => a + b, 0) / logs.length), used };
}

/** The target with the most usable tier-A figures (first seen wins a tie), or null. */
export function bestTarget(nodes) {
  const counts = new Map();
  for (const n of nodes || []) {
    if (measuredEd50([n], n.target)) counts.set(n.target, (counts.get(n.target) || 0) + 1);
  }
  let best = null;
  for (const [t, c] of counts) if (best === null || c > counts.get(best)) best = t;
  return best;
}

// ---- step targets -------------------------------------------------------------

/**
 * Tier A/B: `steps` daily-dose targets removing equal occupancy shares, the last
 * jump (to zero, after the plan) as big as the others. From 60 mg with ED50 7.9 and
 * 7 steps: occupancy 88% -> 77, 66, 55, 44, 33, 22, 11% -> 0.
 */
export function occupancyTargets(d0, ed50, steps) {
  const p0 = occupancy(d0, ed50);
  const out = [];
  for (let i = 0; i < steps; i++) {
    const p = p0 * (steps - i) / (steps + 1);
    out.push({ dose: doseForOccupancy(p, ed50), occ: p });
  }
  return out;
}

/**
 * Tier C: `steps` targets cutting the same fraction each time, the last one being
 * `floor` (the smallest dose that can be made), from which the plan stops.
 */
export function fractionTargets(d0, floor, steps) {
  const f = Math.min(floor, d0);
  const r = Math.pow(f / d0, 1 / steps);
  const out = [];
  for (let i = 1; i <= steps; i++) out.push({ dose: d0 * Math.pow(r, i), occ: null });
  return out;
}

/**
 * Default step count: one step per `minDays` (at least 5 half-lives so a step reaches
 * its steady state, and at least 2 days), clamped to 1..12.
 */
export function defaultSteps(days, halfLifeH) {
  const minDays = Math.max(2, Math.ceil(5 * (halfLifeH || 24) / 24));
  return Math.max(1, Math.min(12, Math.floor(days / minDays)));
}

// ---- dose units ---------------------------------------------------------------

/**
 * What preparing one intake costs, so the planner prefers the simplest handful: a fixed
 * price per distinct product (opening a second box is the real nuisance), then per piece
 * (a drop is counted, a whole tablet taken, a cut piece made). 19 drops (1 + 1.9) thus
 * beat a quarter tablet + 13 drops (2 + 2.3), while 2 tablets + 12 drops (2 + 2.2) still
 * beat 62 drops (1 + 6.2).
 */
const PRODUCT_COST = 1;
const pieceCost = (unit, frac) => (unit.per === "drop" ? 0.1 : frac < 1 ? 1 : 0.5);
/** Products one intake may mix (more is never practical; the full set is the fallback). */
const MAX_PRODUCTS = 3;
/** Score weight of a day's handful price in `fitStep`: a simpler handful may miss by ~1%. */
const HANDLING = 0.005;

/**
 * The amounts (mg) one intake can hold, from the products' units, each with its cheapest
 * handful (`PRODUCT_COST`, `pieceCost`). `units`: `[{label, strength, parts, per?}]`,
 * `parts` = how many equal pieces it splits into (2 for a scored tablet, 1 otherwise),
 * `per` = "drop" for a liquid. Returns `{amounts, simple, cost(mg), pieces(mg) ->
 * [{label, strength, parts, frac, count}], split(mg) -> [{unit, mg}]}`: `amounts` every
 * reachable mg ascending (0 first), `simple` those one product alone makes, `cost` an
 * amount's handful price, `split` how many mg of the handful each unit gives.
 * >>> doseTable([{label: "37.5 mg tablet", strength: 37.5, parts: 2}], 75).amounts
 * [0, 18.75, 37.5, 56.25, 75]
 */
export function doseTable(units, maxMg) {
  const list = (units || []).filter((u) => u.strength > 0);
  const portions = list.flatMap((u, ui) => {
    const parts = Math.max(1, u.parts || 1);
    return Array.from({ length: parts }, (_, j) => ({
      unit: u, ui, frac: (j + 1) / parts, size: Math.round(u.strength * (j + 1) / parts * SCALE),
      cost: pieceCost(u, (j + 1) / parts),
    }));
  });
  if (!portions.length) return { amounts: [0], pieces: () => [], split: () => [] };
  const g = portions.map((p) => p.size).reduce(gcd);
  const cells = Math.min(MAX_CELLS, Math.floor(Math.round(maxMg * SCALE) / g));
  const tables = productSubsets(list.length).map((mask) =>
    cheapest(portions.filter((p) => mask & (1 << p.ui)), g, cells, PRODUCT_COST * popcount(mask)));
  const pick = (c) => {
    let best = null;
    for (const tb of tables) if (tb.cost[c] < Infinity && (!best || tb.cost[c] < best.cost[c])) best = tb;
    return best;
  };
  const single = tables.filter((tb) => tb.products === 1);
  const amounts = [], simple = [];
  for (let c = 0; c <= cells; c++) {
    if (c === 0 || pick(c)) amounts.push(c * g / SCALE);
    if (c === 0 || single.some((tb) => tb.cost[c] < Infinity)) simple.push(c * g / SCALE);
  }
  const cell = (mg) => {
    const c = Math.round(mg * SCALE / g);
    return Math.abs(c * g - mg * SCALE) > 1 || c < 0 || c > cells ? -1 : c;
  };
  const cost = (mg) => {
    const c = cell(mg);
    const tb = c > 0 ? pick(c) : null;
    return tb ? tb.cost[c] : 0;
  };
  /** The portions of `mg`'s cheapest handful, `[]` for 0, null when unreachable. */
  const handful = (mg) => {
    let c = cell(mg);
    if (c < 0) return null;
    const tb = c > 0 ? pick(c) : null;
    if (c > 0 && !tb) return null;
    const out = [];
    for (; c > 0; c -= tb.portions[tb.via[c]].size / g) out.push(tb.portions[tb.via[c]]);
    return out;
  };
  /** Group a handful's portions by `keyOf`, folding each group with `add(row, portion)`. */
  const tally = (mg, keyOf, init, add) => {
    const ps = handful(mg);
    if (!ps) return null;
    const rows = new Map();
    for (const p of ps) {
      const key = keyOf(p);
      if (!rows.has(key)) rows.set(key, init(p));
      add(rows.get(key), p);
    }
    return [...rows.values()];
  };
  const pieces = (mg) => tally(mg, (p) => `${p.unit.label}|${p.frac}`,
    (p) => ({ label: p.unit.label, strength: p.unit.strength, parts: p.unit.parts || 1,
      frac: p.frac, count: 0 }),
    (row) => { row.count += 1; });
  const split = (mg) => tally(mg, (p) => p.ui, (p) => ({ unit: p.unit, mg: 0 }),
    (row, p) => { row.mg += p.size / SCALE; });
  return { amounts, simple, cost, pieces, split };
}

/** Bit masks of every product subset of up to `MAX_PRODUCTS`, plus the full set. */
function productSubsets(n) {
  const all = (1 << n) - 1;
  const out = [];
  for (let m = 1; m <= all; m++) if (popcount(m) <= MAX_PRODUCTS || m === all) out.push(m);
  return out;
}

function popcount(m) {
  let k = 0;
  for (; m; m &= m - 1) k++;
  return k;
}

/** Cheapest handful per cell from these portions alone (unbounded knapsack on cost). */
function cheapest(portions, g, cells, fixed) {
  const cost = new Float64Array(cells + 1).fill(Infinity);
  const via = new Int32Array(cells + 1).fill(-1);
  cost[0] = 0;
  for (let c = 1; c <= cells; c++) {
    for (let i = 0; i < portions.length; i++) {
      const s = portions[i].size / g;
      if (s > c || cost[c - s] === Infinity) continue;
      const v = cost[c - s] + portions[i].cost;
      if (v < cost[c]) { cost[c] = v; via[c] = i; }
    }
  }
  for (let c = 1; c <= cells; c++) cost[c] += fixed;
  return { cost, via, portions, products: fixed / PRODUCT_COST };
}

function gcd(a, b) {
  while (b) [a, b] = [b, a % b];
  return a;
}

/** `n` intake hours spread evenly over the allowed window `[start, end]` (hours). */
export function slotHours(start, end, n) {
  if (n <= 1) return [start];
  const span = end - start;
  return Array.from({ length: n }, (_, i) => start + span * i / (n - 1));
}

// ---- kinetics -----------------------------------------------------------------

/** `{ke, ka}` per hour from a half-life and a time-to-peak (hours); ka null = bolus. */
export function rates(halfLifeH, tmaxH) {
  const ke = LN2 / halfLifeH;
  if (!(tmaxH > 0)) return { ke, ka: null };
  let ka = absorptionRate(ke, tmaxH);
  if (Math.abs(ka - ke) < 1e-9 * ke) ka = ke * 1.001;
  return { ke, ka };
}

/**
 * Concentration (daily-dose equivalents, mg/day) `dt` hours after one intake of
 * 1 mg: area-normalized so a steady mean of D mg/day reads D.
 */
function kernel(dt, { ke, ka }) {
  if (dt <= 0) return 0;
  const shape = ka ? ka / (ka - ke) * (Math.exp(-ke * dt) - Math.exp(-ka * dt))
    : Math.exp(-ke * dt);
  return 24 * ke * shape;
}

/**
 * One intake's contribution given a per-rate response `f(k)`: an intake made of several
 * products absorbing at different speeds (`mix: [{w, k}]`, weights summing to 1, see
 * `kineticMix`) sums each share's response, any other intake uses the plan's `k`.
 */
const dosed = (it, k, f) =>
  it.mg * (it.mix ? it.mix.reduce((a, m) => a + m.w * f(m.k), 0) : f(k));

/**
 * `mg -> [{w, k}]` for plans mixing products with different times-to-peak (an
 * immediate-release tablet with an extended-release capsule): each unit's share of the
 * intake's mg absorbs at its own rate. A unit's `tmaxH` defaults to the plan's; null
 * when every unit shares it (every intake then uses the plan's `k`, the fast path).
 * >>> kineticMix(table, [ir50 (tmaxH 2), xr75 (tmaxH 6)], 5, 2)(125)
 * [{w: 0.6, k: rates(5, 6)}, {w: 0.4, k: rates(5, 2)}]
 */
export function kineticMix(split, units, halfLifeH, tmaxH) {
  const tm = (u) => (u.tmaxH > 0 ? u.tmaxH : tmaxH);
  if (units.every((u) => tm(u) === tmaxH)) return null;
  const ks = new Map(units.map((u) => [u, rates(halfLifeH, tm(u))]));
  const memo = new Map();
  return (mg) => {
    if (!memo.has(mg)) {
      const parts = split(mg) || [];
      const total = parts.reduce((a, p) => a + p.mg, 0);
      memo.set(mg, total > 0 ? parts.map((p) => ({ w: p.mg / total, k: ks.get(p.unit) })) : null);
    }
    return memo.get(mg);
  };
}

/** Steady-state version of `kernel` for a pattern repeating every `period` hours. */
function kernelSteady(dt, period, { ke, ka }) {
  const e = (k) => Math.exp(-k * dt) / (1 - Math.exp(-k * period));
  const shape = ka ? ka / (ka - ke) * (e(ke) - e(ka)) : e(ke);
  return 24 * ke * shape;
}

/**
 * Steady-state profile of a repeating pattern: `intakes` `[{t, mg, mix?}]` within one
 * `period` (hours). Returns `{mean, min, max}` of concentration, or of occupancy when
 * `ed50` is given.
 */
export function steadyProfile(intakes, period, k, ed50 = null) {
  const n = Math.round(SS_SAMPLES * period / 24);
  let sum = 0, min = Infinity, max = -Infinity;
  for (let s = 0; s < n; s++) {
    const t = period * (s + 0.5) / n;   // mid-interval: a left sum would miss the peaks
    let c = 0;
    for (const it of intakes) {
      const dt = ((t - it.t) % period + period) % period || period;
      c += dosed(it, k, (kk) => kernelSteady(dt, period, kk));
    }
    const v = ed50 ? occupancy(c, ed50) : c;
    sum += v;
    if (v < min) min = v;
    if (v > max) max = v;
  }
  return { mean: sum / n, min, max };
}

// ---- fitting a step to the products -------------------------------------------

/** Indices (of `n` slots) holding the `k` larger amounts, spread evenly (Bresenham). */
function spread(n, k) {
  const out = new Set();
  for (let i = 0; i < k; i++) out.add(Math.floor((i + 0.5) * n / k));
  return out;
}

/**
 * The best way to take `target` mg/day with these amounts: over a cycle of 1..
 * `maxCycle` days, with 1..`maxPerDay` intakes a day at evenly spread allowed hours,
 * every intake one of two neighbouring amounts (so the doses stay even), placed
 * evenly, the neighbours taken on the full ladder and on `simple` (one product). Scored
 * on the steady state: mean error first, then swing, then the number of intakes, the
 * cycle length and the handful price (`cost(mg)`). `ed50` scores in occupancy, else in
 * relative dose; `mix` (see `kineticMix`) gives each amount its products' absorption.
 * Returns `{intakes: [{day, hour, mg}], cycle, perDay, mean, min, max}` (mean / min /
 * max in occupancy, or mg/day without an ED50).
 */
export function fitStep(target, { amounts, simple = null, cost = null, window, maxPerDay,
  maxCycle = MAX_CYCLE_DAYS, k, mix = null, ed50 = null }) {
  if (!(target > 0)) return { intakes: [], cycle: 1, perDay: 0, mean: 0, min: 0, max: 0 };
  const goal = ed50 ? occupancy(target, ed50) : target;
  const norm = ed50 ? 1 : target;
  let best = null;
  // The one-product ladder is tried too: its two neighbours may miss by a hair yet need
  // one box where the full ladder's need a cut tablet plus drops.
  const ladders = simple && simple.length > 1 ? [amounts, simple] : [amounts];
  for (const ladder of ladders) for (let cycle = 1; cycle <= maxCycle; cycle++) {
    for (let perDay = 1; perDay <= maxPerDay; perDay++) {
      const hours = slotHours(window[0], window[1], perDay);
      const slots = cycle * perDay;
      const each = target * cycle / slots;
      let hi = ladder.findIndex((a) => a >= each);
      if (hi < 0) hi = ladder.length - 1;
      const lo = Math.max(0, ladder[hi] > each ? hi - 1 : hi);
      const aLo = ladder[lo], aHi = ladder[hi];
      const nHi = aHi > aLo
        ? Math.max(0, Math.min(slots, Math.round((target * cycle - slots * aLo) / (aHi - aLo))))
        : slots;
      const big = spread(slots, nHi);
      const intakes = [];
      for (let s = 0; s < slots; s++) {
        const mg = big.has(s) ? aHi : aLo;
        if (mg > 0) intakes.push({ day: Math.floor(s / perDay), hour: hours[s % perDay], mg });
      }
      if (!intakes.length) continue;
      const prof = steadyProfile(intakes.map((i) => ({ t: 24 * i.day + i.hour, mg: i.mg,
        mix: mix && mix(i.mg) })), 24 * cycle, k, ed50);
      const score = Math.abs(prof.mean - goal) / norm
        + 0.5 * (prof.max - prof.min) / norm
        + 0.002 * intakes.length / cycle
        // A longer cycle is harder to follow: it must beat a shorter one by more than float
        // noise (a 3-day repeat of an exact 1-day pattern otherwise won by 1e-16).
        + 0.001 * (cycle - 1)
        + HANDLING * (cost ? intakes.reduce((a, i) => a + cost(i.mg), 0) : 0) / cycle;
      if (!best || score < best.score) {
        best = { score, intakes, cycle, perDay, ...prof };
      }
    }
  }
  if (!best) return { intakes: [], cycle: 1, perDay: 0, mean: 0, min: 0, max: 0 };
  // Dropping the drug altogether beats a pattern that misses by more than it gives.
  if (Math.abs(best.mean - goal) > goal) {
    return { intakes: [], cycle: 1, perDay: 0, mean: 0, min: 0, max: 0 };
  }
  delete best.score;
  return best;
}

// ---- the whole plan -----------------------------------------------------------

/**
 * A full taper. `opts`: `{d0, days, steps, ed50 (null = tier C), halfLifeH, tmaxH,
 * units, window: [startH, endH], maxPerDay}`, a unit's own `tmaxH` overriding the plan's
 * for its share of an intake (see `kineticMix`). Returns `{targets, steps: [{from, to,
 * target, fit, parts}], intakes: [{t, mg}], trace: [{t, c, occ}], floor}` with
 * `from`/`to` in days (day 0 = the first reduced day), `intakes` every taper intake from
 * day 0 (hours), `trace` hourly from 3 days before to the washout (`traceAt(t0, t1, step)`
 * the same at any resolution). Steps that make the
 * same pattern are merged (see mergeSteps), so `steps.length` may be below `opts.steps`.
 */
export function planTaper(opts) {
  const { d0, days, steps, ed50 = null, halfLifeH, tmaxH, units, window, maxPerDay } = opts;
  const k = rates(halfLifeH, tmaxH);
  const table = doseTable(units, d0 * 2);
  const floor = table.amounts.find((a) => a > 0) / MAX_CYCLE_DAYS;
  const targets = ed50 ? occupancyTargets(d0, ed50, steps) : fractionTargets(d0, floor, steps);
  const mix = kineticMix(table.split, units, halfLifeH, tmaxH);
  const fitOpts = { amounts: table.amounts, simple: table.simple, cost: table.cost,
    window, maxPerDay, k, mix, ed50 };
  const len = days / steps;
  const out = mergeSteps(targets.map((tg, i) => ({
    from: i * len, to: (i + 1) * len, target: tg, fit: fitStep(tg.dose, fitOpts),
  })));
  const start = fitStep(d0, fitOpts);
  const intakes = [];
  const lead = Math.max(3, Math.ceil(7 * halfLifeH / 24));
  pushPattern(intakes, start, -lead, 0, mix);
  for (const s of out) pushPattern(intakes, s.fit, s.from, s.to, mix);
  const tail = Math.max(2, Math.ceil(5 * halfLifeH / 24));
  return { targets, steps: out, start, pieces: table.pieces, floor,
    intakes: intakes.filter((i) => i.t >= 0),
    trace: trace(intakes, -Math.min(lead, 3) * 24, (days + tail) * 24, k, ed50),
    // The same curve at any resolution, for a zoomed plot: hourly points smear a peak.
    traceAt: (t0, t1, step) => trace(intakes, t0, t1, k, ed50, step) };
}

/**
 * Do two fitted patterns take the same doses over the same cycle? Hours and days are
 * ignored: the fitter may place one 12.5 mg intake at 08:00 for one target and at 22:00
 * for the next by a hair of score, which is not a change worth a new step.
 */
function samePattern(a, b) {
  const doses = (f) => f.intakes.map((i) => i.mg).sort((x, y) => x - y);
  const da = doses(a), db = doses(b);
  return a.cycle === b.cycle && da.length === db.length
    && da.every((mg, n) => Math.abs(mg - db[n]) < 1e-9);
}

/**
 * Fold consecutive steps whose fitted pattern is identical into one longer step: two
 * 25-day steps that both make 25 mg/day read as one 50-day step, since the patient does
 * the same thing throughout (and a multi-day cycle then runs on across the old boundary
 * instead of restarting). The merged step follows the first step's timing and keeps its
 * original targets as `parts: [{from, to, target}]`; `target` is the first part's.
 */
export function mergeSteps(steps) {
  const out = [];
  for (const s of steps) {
    const part = { from: s.from, to: s.to, target: s.target };
    const prev = out.at(-1);
    if (prev && samePattern(prev.fit, s.fit)) {
      prev.to = s.to;
      prev.parts.push(part);
    } else {
      out.push({ ...s, parts: [part] });
    }
  }
  return out;
}

/** Repeat a fitted pattern over days [from, to) as absolute intakes `{t, mg, mix?}`. */
function pushPattern(into, fit, from, to, mix = null) {
  if (!fit.intakes.length) return;
  for (let d0 = Math.ceil(from); d0 < to; d0 += fit.cycle) {
    for (const i of fit.intakes) {
      const day = d0 + i.day;
      if (day < to) into.push(mix ? { t: 24 * day + i.hour, mg: i.mg, mix: mix(i.mg) }
        : { t: 24 * day + i.hour, mg: i.mg });
    }
  }
}

/**
 * `{t, c, occ}` every `step` hours (hourly by default) from `t0` to `t1` (occ null
 * without an ED50). An intake stops counting after ten half-lives (plus ten absorption
 * time constants) of the slowest rate any intake uses.
 */
export function trace(intakes, t0, t1, k, ed50, step = 1) {
  const ks = [k, ...new Set(intakes.flatMap((i) => (i.mix ? i.mix.map((m) => m.k) : [])))];
  const horizon = Math.max(...ks.map((r) => 10 * LN2 / r.ke + (r.ka ? 10 / r.ka : 0)));
  const out = [];
  let first = 0;
  // t from the index, not summed: a fractional step must not drift over a long range.
  for (let n = 0, t = t0; t <= t1 + 1e-9; n += 1, t = t0 + n * step) {
    while (first < intakes.length && t - intakes[first].t > horizon) first += 1;
    let c = 0;
    for (let i = first; i < intakes.length && intakes[i].t < t; i++) {
      c += dosed(intakes[i], k, (kk) => kernel(t - intakes[i].t, kk));
    }
    out.push({ t, c, occ: ed50 ? occupancy(c, ed50) : null });
  }
  return out;
}
