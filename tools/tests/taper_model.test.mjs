// Unit tests for public/js/taper/model.js (the taper planner maths), run by
// `node --test tools/tests/taper_model.test.mjs` and, from the Python suite, by
// tools/tests/test_js_units.py. Pure functions only: no DOM, no data files.
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  occupancy, doseForOccupancy, ed50FromAnchor, measuredEd50, bestTarget,
  occupancyTargets, fractionTargets, defaultSteps, doseTable, slotHours, rates,
  steadyProfile, fitStep, planTaper, trace, mergeSteps, kineticMix,
} from "../../public/js/taper/model.js";

const close = (a, b, tol = 1e-6) => assert.ok(Math.abs(a - b) <= tol, `${a} != ${b} (tol ${tol})`);

test("occupancy and its inverse round-trip", () => {
  close(occupancy(10, 10), 0.5);
  assert.equal(occupancy(0, 10), 0);
  close(doseForOccupancy(0.8, 7.9), 31.6);
  close(occupancy(doseForOccupancy(0.37, 3), 3), 0.37);
  assert.equal(doseForOccupancy(0, 3), 0);
});

test("ed50FromAnchor: 80% at 20 mg gives 5 mg, out-of-range percents give null", () => {
  close(ed50FromAnchor(20, 80), 5);
  assert.equal(ed50FromAnchor(20, 100), null);
  assert.equal(ed50FromAnchor(20, 0), null);
  assert.equal(ed50FromAnchor(0, 50), null);
});

test("measuredEd50 takes the geometric mean of mg ED50s and converted at-dose figures", () => {
  const nodes = [
    { target: "sert", measure: "ed50", value: 4, unit: "mg" },
    { target: "sert", measure: "at_dose", value: 80, valueMax: null, unit: "%", dose: 64, doseUnit: "mg" },
    { target: "sert", measure: "ec50", value: 3, unit: "ng/mL" },         // plasma: skipped
    { target: "net", measure: "ed50", value: 100, unit: "mg" },           // other target
  ];
  const r = measuredEd50(nodes, "sert");
  close(r.ed50, 8);                     // sqrt(4 * 16)
  assert.equal(r.used.length, 2);
  assert.equal(measuredEd50(nodes, "d2"), null);
  // A range is read at its midpoint: 70-90% at 10 mg -> 80% -> ED50 2.5 mg.
  close(measuredEd50([{ target: "d2", measure: "at_dose", value: 70, valueMax: 90,
    unit: "%", dose: 10, doseUnit: "mg" }], "d2").ed50, 2.5);
});

test("bestTarget picks the target with the most usable figures", () => {
  const n = (target, measure = "ed50") => ({ target, measure, value: 5, unit: "mg" });
  assert.equal(bestTarget([n("d2"), n("sert"), n("sert"), n("d2", "ec50")]), "sert");
  assert.equal(bestTarget([n("d2", "ec50")]), null);
});

test("measuredEd50 skips figures whose data come from a non-human species", () => {
  // A modelled monkey figure (diazepam's dose-occupancy curve) is not a measured
  // human PET / SPECT figure, so it must not light up tier A on its own.
  const monkey = { target: "gaba_a", measure: "at_dose", value: 66.9, valueMax: null,
    unit: "%", dose: 50, doseUnit: "mg", species: "monkey" };
  const human = { target: "gaba_a", measure: "at_dose", value: 50, valueMax: null,
    unit: "%", dose: 10, doseUnit: "mg", species: "human" };
  const unmarked = { target: "gaba_a", measure: "at_dose", value: 50, valueMax: null,
    unit: "%", dose: 10, doseUnit: "mg" };
  assert.equal(measuredEd50([monkey], "gaba_a"), null);
  assert.equal(bestTarget([monkey]), null);
  close(measuredEd50([monkey, human], "gaba_a").ed50, 10);   // human anchor only: 50% at 10 mg
  assert.equal(measuredEd50([monkey, human], "gaba_a").used.length, 1);
  assert.equal(bestTarget([monkey, human]), "gaba_a");
  close(measuredEd50([unmarked], "gaba_a").ed50, 10);          // unmarked still counts
});

test("occupancyTargets removes equal occupancy shares, last jump to zero included", () => {
  const t = occupancyTargets(60, 7.9, 7);
  const p0 = occupancy(60, 7.9);
  assert.equal(t.length, 7);
  const occs = [p0, ...t.map((x) => x.occ), 0];
  const gaps = occs.slice(1).map((p, i) => occs[i] - p);
  for (const g of gaps) close(g, p0 / 8);
  // Hyperbolic in mg: the first cut is far bigger than the last.
  assert.ok(60 - t[0].dose > 5 * (t[5].dose - t[6].dose));
  for (const x of t) close(occupancy(x.dose, 7.9), x.occ);
});

test("fractionTargets cuts the same fraction each step and ends on the floor", () => {
  const t = fractionTargets(100, 1, 4);
  close(t[3].dose, 1);
  close(t[0].dose / 100, t[1].dose / t[0].dose);
  close(t[1].dose, 10);
});

test("defaultSteps leaves at least five half-lives per step", () => {
  assert.equal(defaultSteps(35, 12), 11);   // 3 days a step -> floor(35/3)
  assert.equal(defaultSteps(35, 96), 1);    // fluoxetine-like: 20 days a step
  assert.equal(defaultSteps(7, 6), 3);      // 2-day minimum
  assert.equal(defaultSteps(365, 6), 12);   // capped
});

test("doseTable: a scored 37.5 mg tablet and the cheapest handful for each amount", () => {
  const units = [{ label: "37.5 mg tablet", strength: 37.5, parts: 2 },
    { label: "75 mg tablet", strength: 75, parts: 1 }];
  const t = doseTable(units, 150);
  assert.deepEqual(t.amounts.slice(0, 5), [0, 18.75, 37.5, 56.25, 75]);
  assert.equal(t.amounts.at(-1), 150);
  assert.deepEqual(t.pieces(75), [{ label: "75 mg tablet", strength: 75, parts: 1, frac: 1, count: 1 }]);
  // One box (2 1/2 x 37.5 mg) beats two (75 mg + 1/2 x 37.5 mg): a product costs more than a piece.
  assert.deepEqual(t.pieces(93.75).map((r) => r.label), ["37.5 mg tablet", "37.5 mg tablet"]);
  assert.equal(t.pieces(10), null);
  assert.deepEqual(doseTable([], 10).amounts, [0]);
});

test("doseTable: a small dose is drops alone, whole tablets still carry a big one", () => {
  const t = doseTable([{ label: "25 mg tablet", strength: 25, parts: 4, per: "tablet" },
    { label: "drop", strength: 1, parts: 1, per: "drop" }], 100);
  assert.deepEqual(t.pieces(19), [{ label: "drop", strength: 1, parts: 1, frac: 1, count: 19 }]);
  assert.deepEqual(t.pieces(62).map((r) => [r.label, r.frac, r.count]).sort(),
    [["25 mg tablet", 1, 2], ["drop", 1, 12]]);
});

test("doseTable: 1 mg drops reach every whole milligram", () => {
  const t = doseTable([{ label: "drop", strength: 1, parts: 1 }], 25);
  assert.equal(t.amounts.length, 26);
  assert.equal(t.pieces(7)[0].count, 7);
});

test("slotHours spreads intakes evenly across the allowed window", () => {
  assert.deepEqual(slotHours(8, 22, 1), [8]);
  assert.deepEqual(slotHours(8, 22, 3), [8, 15, 22]);
});

test("steadyProfile: the mean concentration of D mg/day reads D, with or without absorption", () => {
  for (const tmax of [null, 2]) {
    const k = rates(12, tmax);
    close(steadyProfile([{ t: 8, mg: 60 }], 24, k).mean, 60, 0.05);
    close(steadyProfile([{ t: 8, mg: 30 }, { t: 20, mg: 30 }], 24, k).mean, 60, 0.05);
    close(steadyProfile([{ t: 8, mg: 120 }], 48, k).mean, 60, 0.05);
  }
  // Splitting the dose flattens the swing.
  const k = rates(6, 1);
  const once = steadyProfile([{ t: 8, mg: 60 }], 24, k);
  const twice = steadyProfile([{ t: 8, mg: 30 }, { t: 20, mg: 30 }], 24, k);
  assert.ok(twice.max - twice.min < once.max - once.min);
});

test("trace converges to the steady state of a repeated dose", () => {
  const k = rates(10, 2);
  const intakes = Array.from({ length: 20 }, (_, d) => ({ t: 24 * d + 8, mg: 40 }));
  const tr = trace(intakes, 0, 20 * 24, k, null);
  const lastDay = tr.filter((p) => p.t >= 18 * 24 && p.t < 19 * 24);
  close(lastDay.reduce((a, p) => a + p.c, 0) / lastDay.length, 40, 0.5);
  assert.equal(tr[0].occ, null);
});

test("fitStep: an amount between two tablet sizes is reached by alternating days", () => {
  const amounts = doseTable([{ label: "37.5 mg", strength: 37.5, parts: 1 }], 150).amounts;
  const k = rates(48, 2);   // long half-life: alternating days barely swing
  const fit = fitStep(56.25, { amounts, window: [8, 22], maxPerDay: 1, k });
  const total = fit.intakes.reduce((a, i) => a + i.mg, 0);
  close(total / fit.cycle, 56.25, 1e-9);
  assert.equal(fit.cycle, 2);
  close(fit.mean, 56.25, 0.5);
});

test("fitStep: a target below half the smallest dose drops the drug rather than overshoot", () => {
  const amounts = doseTable([{ label: "20 mg", strength: 20, parts: 1 }], 40).amounts;
  const fit = fitStep(2, { amounts, window: [8, 22], maxPerDay: 2, maxCycle: 3, k: rates(12, 2) });
  assert.equal(fit.intakes.length, 0);
});

test("planTaper (tier A): realized occupancy steps down close to the targets", () => {
  const p = planTaper({ d0: 60, days: 28, steps: 7, ed50: 7.9, halfLifeH: 12, tmaxH: 6,
    units: [{ label: "30 mg", strength: 30, parts: 1 }, { label: "drop", strength: 1, parts: 1 }],
    window: [8, 22], maxPerDay: 2 });
  assert.equal(p.steps.length, 7);
  for (const s of p.steps) close(s.fit.mean, s.target.occ, 0.02);
  assert.ok(p.trace.at(-1).occ < 0.01);
  close(p.start.mean, occupancy(60, 7.9), 0.01);
});

test("planTaper (tier C): no ED50, fraction targets down to the smallest makeable dose", () => {
  const p = planTaper({ d0: 75, days: 20, steps: 5, ed50: null, halfLifeH: 5, tmaxH: 2,
    units: [{ label: "37.5 mg", strength: 37.5, parts: 2 }], window: [8, 22], maxPerDay: 2 });
  close(p.floor, 18.75 / 3);
  close(p.targets.at(-1).dose, p.floor);
  assert.equal(p.trace[0].occ, null);
});

test("fitStep: a one-product handful beats a cut tablet plus drops that is a hair closer", () => {
  const t = doseTable([{ label: "25 mg tablet", strength: 25, parts: 4, per: "tablet" },
    { label: "drop", strength: 1, parts: 1, per: "drop" }], 100);
  const fit = fitStep(38.6, { amounts: t.amounts, simple: t.simple, cost: t.cost,
    window: [8, 22], maxPerDay: 2, k: rates(10, 2) });
  for (const i of fit.intakes) {
    assert.deepEqual(t.pieces(i.mg).map((r) => r.label), ["drop"], `intake ${i.mg} mg`);
  }
});

test("fitStep: a dose one day already makes is never stretched over a longer cycle", () => {
  // Cyamemazine 100 mg/day from halves of a 100 mg tablet, twice a day: the 3-day
  // repeat of that same day scored a hair lower by float noise, so the schedule read
  // the same day three times.
  const amounts = doseTable([{ label: "100 mg", strength: 100, parts: 2 }, { label: "25 mg", strength: 25, parts: 4 }], 200).amounts;
  const fit = fitStep(100, { amounts, window: [8, 22], maxPerDay: 2, maxCycle: 3, k: rates(10, 2) });
  assert.equal(fit.cycle, 1);
  assert.deepEqual(fit.intakes.map((i) => i.mg), [50, 50]);
});

test("mergeSteps: two steps making the same pattern read as one longer step", () => {
  const fit = (mg) => ({ cycle: 1, intakes: [{ day: 0, hour: 8, mg }] });
  const steps = [
    { from: 0, to: 25, target: { dose: 30 }, fit: fit(37.5) },
    { from: 25, to: 50, target: { dose: 26 }, fit: fit(25) },
    { from: 50, to: 75, target: { dose: 24 }, fit: fit(25) },
    { from: 75, to: 100, target: { dose: 10 }, fit: fit(12.5) },
  ];
  const m = mergeSteps(steps);
  assert.deepEqual(m.map((s) => [s.from, s.to]), [[0, 25], [25, 75], [75, 100]]);
  assert.deepEqual(m[1].parts.map((p) => p.target.dose), [26, 24]);
  assert.equal(m[1].target.dose, 26);
  // The same dose at another hour merges (keeping the first timing); another cycle does not.
  const at20 = mergeSteps([steps[1], { ...steps[2], fit: { cycle: 1, intakes: [{ day: 0, hour: 20, mg: 25 }] } }]);
  assert.equal(at20.length, 1);
  assert.equal(at20[0].fit.intakes[0].hour, 8);
  assert.equal(mergeSteps([steps[1], { ...steps[2], fit: { cycle: 2, intakes: [{ day: 0, hour: 8, mg: 25 }] } }]).length, 2);
});

test("doseTable split: how many mg of a handful each product gives", () => {
  const ir = { label: "10 mg tablet", strength: 10, parts: 1 };
  const xr = { label: "75 mg capsule", strength: 75, parts: 1 };
  const t = doseTable([ir, xr], 300);
  // 95 needs both products: one 75 mg capsule + two 10 mg tablets.
  const parts = new Map(t.split(95).map((p) => [p.unit.label, p.mg]));
  assert.deepEqual([...parts.entries()].sort(), [["10 mg tablet", 20], ["75 mg capsule", 75]]);
  assert.deepEqual(t.split(0), []);
  assert.equal(t.split(1), null);
});

test("kineticMix: null when every product peaks alike, mg-weighted rates otherwise", () => {
  const ir = { label: "10 mg tablet", strength: 10, parts: 1 };
  const xr = { label: "40 mg capsule", strength: 40, parts: 1, tmaxH: 6 };
  const t = doseTable([ir, xr], 300);
  assert.equal(kineticMix(t.split, [ir, { ...xr, tmaxH: 2 }], 5, 2), null);
  const mix = kineticMix(t.split, [ir, xr], 5, 2);
  // 50 mg can only be one 40 mg capsule (6 h peak) + one 10 mg tablet (the plan's 2 h).
  const w = mix(50).map((m) => [m.w, m.k.ka === rates(5, 6).ka ? "xr" : "ir"]).sort();
  assert.deepEqual(w, [[0.2, "ir"], [0.8, "xr"]]);
  assert.equal(mix(50), mix(50), "memoized per amount");
});

test("planTaper: a product with its own peak curves as if the plan had that peak", () => {
  // Only one product, peaking at 8 h: the plan's own 1 h peak must not leak into its curve.
  const base = { d0: 75, days: 20, steps: 4, ed50: 10, halfLifeH: 5, window: [8, 22], maxPerDay: 2 };
  const own = planTaper({ ...base, tmaxH: 1, units: [{ label: "75 mg", strength: 75, parts: 1, tmaxH: 8 }] });
  const ref = planTaper({ ...base, tmaxH: 8, units: [{ label: "75 mg", strength: 75, parts: 1 }] });
  assert.equal(own.trace.length, ref.trace.length);
  own.trace.forEach((pt, i) => close(pt.c, ref.trace[i].c, 1e-9));
  assert.deepEqual(own.steps.map((s) => s.fit.intakes), ref.steps.map((s) => s.fit.intakes));
});

test("planTaper traceAt: a finer step agrees with the stored hourly trace at whole hours", () => {
  const p = planTaper({ d0: 60, days: 28, steps: 7, ed50: 7.9, halfLifeH: 12, tmaxH: 6,
    units: [{ label: "30 mg", strength: 30, parts: 1 }], window: [8, 22], maxPerDay: 2 });
  const fine = p.traceAt(48, 72, 0.25);
  assert.equal(fine.length, 97);
  const hourly = new Map(p.trace.map((x) => [x.t, x]));
  for (const x of fine.filter((x) => Number.isInteger(x.t))) {
    close(x.c, hourly.get(x.t).c, 1e-9);
    close(x.occ, hourly.get(x.t).occ, 1e-9);
  }
});
