// Unit tests for public/js/drug-map/model.js: affinity profiles (Ki floor, unmeasured
// default, normalization, signed / tone / subset features), the 2-component PCA, the pk z-scores, the view filter, the colouring, label placement and the overlap spread.
// Run by tools/tests/test_js_units.py via `node --test`.
import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_VIEW, PKI_FLOOR, PKI_UNMEASURED, PK_PREFIX, buildProfiles, colorize, directPoints, filterDrugs, mappableDrugs, parseSources, pca, pickSet } from "../../public/js/drug-map/model.js";
import { placeLabels, sizesFor, FONT_PX } from "../../public/js/drug-map/layout.js";
import { spreadPoints } from "../../public/js/drug-map/spread.js";

const b = (target, ki) => ({ target, ki: ki === undefined ? null : { median: ki } });
const drug = (id, bindings, extra = {}) => ({ id, name: id, bindings, categories: ["x"], ...extra });

test("affinity: Ki floor, unmeasured default, strongest duplicate", () => {
  const raw = buildProfiles([
    drug("a", [b("d2", 1), b("h1", 20000), b("m1"), b("d2", 100)]),
  ], { normalize: "off" }).get("a");
  assert.equal(raw.get("d2"), 9 - PKI_FLOOR);       // 1 nM, the stronger duplicate
  assert.equal(raw.has("h1"), false);              // 20 µM: below the floor
  assert.equal(raw.get("m1"), PKI_UNMEASURED - PKI_FLOOR);
});

test("measuredKi leaves unmeasured bindings out; a drug with no measured Ki is not mappable", () => {
  const drugs = [drug("some", [b("d2", 1), b("m1")]), drug("none", [b("gaba_a"), b("h1")]), drug("empty", [])];
  const p = buildProfiles(drugs, { normalize: "off", measuredKi: true });
  assert.deepEqual([...p.get("some").keys()], ["d2"]);
  assert.equal(p.has("none"), false);
  assert.equal(DEFAULT_VIEW.measuredKi, true);
  assert.deepEqual(mappableDrugs(drugs).map((d) => d.id), ["some"]);
});

test("pk: hours enter as log10 and a range averages geometrically", () => {
  // 12-15 h (alprazolam) reads as sqrt(12*15) = 13.4164 h, not as the arithmetic 13.5.
  const drugs = [
    drug("range", [], { halfLife: { hours: 12, hours_max: 15 } }),
    drug("point", [], { halfLife: { hours: Math.sqrt(180) } }),
    drug("short", [], { halfLife: { hours: 1 } }),
    drug("long", [], { halfLife: { hours: 100 } }),
  ];
  const p = buildProfiles(drugs, { sources: ["pk"] });
  const z = (id) => p.get(id).get(PK_PREFIX + "half_life");
  assert.ok(Math.abs(z("range") - z("point")) < 1e-12);
  // z-scored over the roster: 1 h and 100 h sit symmetrically around the mean of 0, 1, 2...
  const logs = [Math.log10(Math.sqrt(180)), Math.log10(Math.sqrt(180)), 0, 2];
  const mean = logs.reduce((a, b) => a + b, 0) / logs.length;
  const sd = Math.sqrt(logs.reduce((a, b) => a + (b - mean) ** 2, 0) / logs.length);
  assert.ok(Math.abs(z("short") - (0 - mean) / sd) < 1e-12);
  assert.ok(Math.abs(z("long") - (2 - mean) / sd) < 1e-12);
  // A metric no drug carries is absent, not a column of zeroes.
  assert.deepEqual([...p.get("short").keys()], [PK_PREFIX + "half_life"]);
});

test("pk: a drug right at the roster mean keeps its 0, and needs no Ki to be mappable", () => {
  const drugs = [
    drug("mid", [], { halfLife: { hours: 10 } }),
    drug("lo", [], { halfLife: { hours: 1 } }),
    drug("hi", [], { halfLife: { hours: 100 } }),
  ];
  const p = buildProfiles(drugs, { sources: ["pk"] });
  // log10 1, 10, 100 -> 0, 1, 2: "mid" is exactly the mean, a real value the map must keep.
  assert.equal(p.get("mid").get(PK_PREFIX + "half_life"), 0);
  assert.equal(p.size, 3);
  // No binding at all, yet placeable: this is what puts the benzodiazepines on the map.
  assert.deepEqual(mappableDrugs(drugs).map((d) => d.id), ["mid", "lo", "hi"]);
  assert.equal(mappableDrugs([drug("bare", [b("gaba_a")])]).length, 0);
});

test("pk: the oral bioavailability only, and no normalization touches the block", () => {
  const drugs = [
    drug("oral", [b("d2", 1)], { bioavailability: [{ route: "intranasal", percent: 95 }, { route: "oral", percent: 40, percentMax: 60 }] }),
    drug("nose", [b("d2", 1)], { bioavailability: [{ route: "intranasal", percent: 95 }] }),
    drug("full", [b("d2", 1)], { bioavailability: [{ route: "oral", percent: 100 }] }),
  ];
  const p = buildProfiles(drugs, { sources: ["receptors", "pk"], normalize: "shape" });
  const key = PK_PREFIX + "bioavailability";
  // 40-60% -> 0.5 raw; the roster is {0.5, 1.0}, so mean 0.75, sd 0.25.
  assert.equal(p.get("oral").get(key), -1);
  assert.equal(p.get("full").get(key), 1);
  assert.equal(p.get("nose").has(key), false);     // an intranasal figure is not an oral one
  // "shape" scaled the affinity block to unit length and left the z-score alone.
  assert.equal(p.get("oral").get("d2"), 1);
});

test("normalize scales each profile to unit length; drugs with nothing drop out", () => {
  const p = buildProfiles([drug("a", [b("d2", 1), b("m1", 1)]), drug("none", [b("h1", 1e6)])], { normalize: "shape" });
  assert.ok(Math.abs(Math.hypot(...p.get("a").values()) - 1) < 1e-12);
  assert.equal(p.has("none"), false);
});

test("dose normalization: strongest binding at 80%, others at the occupancy that dose reaches", () => {
  const close = (a, x) => assert.ok(Math.abs(a - x) < 1e-9, `${a} vs ${x}`);
  // Ki 1 nM is the anchor: C = 4 nM, so 10 nM -> 4/14, 100 nM -> 4/104.
  const strong = drug("strong", [b("d2", 1), b("h1", 10), b("m1", 100)]);
  const p = buildProfiles([strong], { normalize: "dose" }).get("strong");
  close(p.get("d2"), 0.8); close(p.get("h1"), 4 / 14); close(p.get("m1"), 4 / 104);
  // Potency drops out: the same profile 10x weaker lands on the same values.
  const weak = drug("weak", [b("d2", 10), b("h1", 100), b("m1", 1000)]);
  assert.deepEqual([...buildProfiles([weak], { normalize: "dose" }).get("weak").values()], [...p.values()]);
  // The anchor is the drug's, not the view's: picking only H1 keeps D2 as the dose.
  close(buildProfiles([strong], { normalize: "dose", only: ["h1"] }).get("strong").get("h1"), 4 / 14);
  // Signed keeps the sign: a blocked target reads as negative occupancy.
  const sp = buildProfiles([drug("s", [{ ...b("d2", 1), effect: "block" }, { ...b("h1", 10), effect: "boost" }])],
    { normalize: "dose", signed: true }).get("s");
  close(sp.get("d2"), -0.8); close(sp.get("h1"), 4 / 14);
});

test("pca separates two binding families along PC1, deterministically", () => {
  const drugs = [
    drug("hal", [b("d2", 1)]), drug("flu", [b("d2", 2), b("h1", 5000)]),
    drug("ssri", [b("sert", 1)]), drug("parox", [b("sert", 0.1), b("m1", 1000)]),
  ];
  const prof = buildProfiles(drugs);
  const ids = drugs.map((d) => d.id);
  const { points, axes } = pca(ids, prof);
  const x = (id) => points.get(id).x;
  assert.ok(Math.sign(x("hal")) === Math.sign(x("flu")));
  assert.ok(Math.sign(x("ssri")) === Math.sign(x("parox")));
  assert.ok(Math.sign(x("hal")) !== Math.sign(x("ssri")));
  assert.ok(axes[0].share > 0.5 && axes[0].share <= 1);
  assert.ok(axes[0].loadings[0].w > 0);             // sign-fixed
  assert.deepEqual(pca(ids, prof).points, points);  // same view, same map
});

test("filter: categories, year range (unknown year drops), hidden", () => {
  const drugs = [
    drug("old", [], { categories: ["ap"], firstApproval: { year: 1955 } }),
    drug("new", [], { categories: ["ap"], firstApproval: { year: 2015 } }),
    drug("nod", [], { categories: ["ad"] }),
  ];
  const ids = (v) => filterDrugs(drugs, { ...DEFAULT_VIEW, marketed: false, ...v }).map((d) => d.id);
  assert.deepEqual(ids({}), ["old", "new", "nod"]);
  assert.deepEqual(ids({ cats: new Set(["ap"]) }), ["old", "new"]);
  assert.deepEqual(ids({ years: [1950, 1999] }), ["old"]);
  assert.deepEqual(ids({ hidden: new Set(["new"]) }), ["old", "nod"]);
});

test("colorize: category hue stable across filters, unknown last, year ramp", () => {
  const catLabels = { ap: "Antipsychotic", ad: "Antidepressant" };
  const all = [drug("a", [], { categories: ["ap"] }), drug("b", [], { categories: ["ad"] })];
  const full = colorize(all, "category", { catLabels, unknown: "?" });
  const only = colorize([all[1]], "category", { catLabels, unknown: "?" });
  assert.equal(only.colorOf.get("b"), full.colorOf.get("b"));
  const lab = colorize([...all, drug("c", [], { originator: { name: "Janssen" } })], "lab",
    { catLabels, unknown: "?" });
  assert.deepEqual(lab.legend.map((l) => l.label), ["Janssen", "?"]);
  const yr = colorize([drug("o", [], { firstApproval: { year: 1950 } }),
    drug("n", [], { firstApproval: { year: 2020 } })], "year", { catLabels, unknown: "?" });
  assert.deepEqual(yr.ramp, { from: 1950, to: 2020 });
});

const act = (target, ki, effect) => ({ ...b(target, ki), effect });

test("signed: agonist and antagonist get opposite signs, direction-less counts 0", () => {
  const p = buildProfiles([
    drug("ago", [act("d2", 1, "boost"), act("h1", 1)]),
    drug("ant", [act("d2", 1, "block")]),
    drug("part", [act("d2", 1, "modulate")]),
  ], { normalize: "off", signed: true });
  assert.equal(p.get("ago").get("d2"), 4);
  assert.equal(p.get("ago").has("h1"), false);
  assert.equal(p.get("ant").get("d2"), -4);
  assert.equal(p.get("part").get("d2"), 2);
});

test("tone and combined sources: tone keys, each block normalized on its own", () => {
  const flow = { dopamine: { sum: -0.6 }, serotonin: { sum: 0.8 } };
  const d = drug("a", [b("d2", 1)], { flowSystems: flow });
  const tone = buildProfiles([d], { sources: ["tone"], normalize: "off" }).get("a");
  assert.deepEqual([...tone], [["tone:dopamine", -0.6], ["tone:serotonin", 0.8]]);
  const both = buildProfiles([d], { sources: ["receptors", "tone"], normalize: "shape" }).get("a");
  assert.equal(both.get("d2"), 1);                 // receptor block alone: unit length
  assert.ok(Math.abs(Math.hypot(both.get("tone:dopamine"), both.get("tone:serotonin")) - 1) < 1e-12);
});

test("effects: the strongest affinity behind each possible effect, measuredKi applies", () => {
  const d2 = b("d2", 1), h1 = b("h1", 100);
  const d = drug("a", [d2, h1], {
    possibleEffects: [{ effect: "sedation", via: [{ binding: h1 }, { binding: d2 }] },
      { effect: "weight_gain", via: [{ binding: h1 }] }, { effect: "dizziness", via: [{ binding: { target: "x" } }] }],
  });
  const p = buildProfiles([d], { sources: ["effects"], normalize: "off", measuredKi: true }).get("a");
  assert.equal(p.get("effect:sedation"), 4);       // the D2 Ki of 1 nM, not H1's 100 nM
  assert.equal(p.get("effect:weight_gain"), 2);
  assert.equal(p.has("effect:dizziness"), false);  // its only binding has no measured Ki
  assert.equal(p.has("d2"), false);                // receptors not asked for
});

test("sleep: each stated sleep effect weighted by the drug's strongest affinity", () => {
  const d = drug("a", [b("d2", 1), b("h1", 100), { target: "m1" }],
    { effectNodes: { sleep: [{ effect: "sedation" }, { effect: "rem_suppression" }] } });
  const p = buildProfiles([d], { sources: ["sleep"], normalize: "off", measuredKi: true }).get("a");
  assert.deepEqual([...p], [["sleep:sedation", 4], ["sleep:rem_suppression", 4]]); // D2's 1 nM
  // No sleep node, no sleep feature: the drug cannot be placed on this source.
  assert.equal(buildProfiles([drug("b", [b("d2", 1)])], { sources: ["sleep"] }).has("b"), false);
  assert.deepEqual(parseSources("sleep,receptors"), ["receptors", "sleep"]);
});

test("parseSources: URL order-free, old 'both' kept, default when empty", () => {
  assert.deepEqual(parseSources("effects,tone"), ["tone", "effects"]);
  assert.deepEqual(parseSources("both"), ["receptors", "tone"]);
  assert.deepEqual(parseSources("nope"), ["receptors"]);
  assert.deepEqual(parseSources(null), ["receptors"]);
});

test("only + directPoints: 5-HT2A vs D2 as raw axes, a drug lacking both drops", () => {
  const drugs = [drug("a", [b("d2", 1), b("5ht2a", 10), b("h1", 1)]), drug("b", [b("d2", 10)]), drug("c", [b("h1", 1)])];
  const p = buildProfiles(drugs, { only: ["5ht2a", "d2"], normalize: "off" });
  assert.equal(p.has("c"), false);
  assert.equal(p.get("a").has("h1"), false);
  const pts = directPoints(["a", "b"], p, ["5ht2a", "d2"]);
  assert.deepEqual(pts.get("a"), { x: 3, y: 4 });
  assert.deepEqual(pts.get("b"), { x: 0, y: 3 });
});

test("colorize: metabolic route (major, else sole substrate) and Ki coverage", () => {
  const sub = (label, strength) => ({ enzyme: label, label, role: "substrate", strength });
  const drugs = [
    drug("major", [], { enzymes: [sub("CYP2D6", "major"), sub("CYP3A4", "minor")] }),
    drug("sole", [], { enzymes: [sub("CYP2D6")] }),
    drug("many", [], { enzymes: [sub("CYP2D6"), sub("CYP1A2")] }),
  ];
  const route = colorize(drugs, "route", { catLabels: {}, unknown: "?", t: (k) => k });
  assert.equal(route.colorOf.get("major"), route.colorOf.get("sole"));
  assert.deepEqual(route.legend.map((r) => [r.label, r.count]), [["CYP2D6", 2], ["?", 1]]);
  const ki = colorize([
    drug("all", [b("d2", 1)]), drug("some", [b("d2", 1), b("h1")]), drug("empty", []),
  ], "ki", { catLabels: {}, unknown: "?", t: (k) => k });
  assert.deepEqual(ki.legend.map((r) => r.label), ["drugmap.ki.all", "drugmap.ki.some", "?"]);
});

test("layout: name size follows crowding, within its range", () => {
  const grid = (step) => Array.from({ length: 25 }, (_, i) => ({ x: (i % 5) * step, y: Math.floor(i / 5) * step }));
  assert.equal(sizesFor(grid(100)).font, FONT_PX[1]);
  assert.equal(sizesFor(grid(5)).font, FONT_PX[0]);
  const mid = sizesFor(grid(30)).font;
  assert.ok(mid > FONT_PX[0] && mid < FONT_PX[1]);
});

test("layout: names never overlap a dot or each other, and fall back to another side", () => {
  const measure = (s) => s.length * 7;
  const o = { font: 12, r: 5, width: 400, height: 300, measure };
  // A close right neighbour blocks the right slot of one, so its name goes elsewhere.
  const pts = [{ id: "a", x: 200, y: 150, text: "Alpha" }, { id: "b", x: 215, y: 150, text: "Beta" }];
  const out = placeLabels(pts, o);
  const box = (id) => {
    const at = out.get(id), p = pts.find((q) => q.id === id);
    return { x: at.x, y: at.y - 12, w: measure(p.text), h: 12 * 1.3 };
  };
  const hit = (a, c) => a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h;
  assert.equal(out.size, 2);
  for (const id of ["a", "b"]) for (const p of pts) assert.ok(!hit(box(id), { x: p.x - 5, y: p.y - 5, w: 10, h: 10 }));
  assert.ok(!hit(box("a"), box("b")));
  // A name with no room at all inside the frame is dropped rather than overlapping.
  assert.equal(placeLabels([{ id: "c", x: 2, y: 2, text: "Long name here" }], { ...o, width: 20, height: 20 }).size, 0);
});

test("layout: a crowded dot floats its name on a leader that crosses no name", () => {
  const measure = (s) => s.length * 7;
  const o = { font: 12, r: 4, width: 600, height: 400, measure };
  // A tight 3 x 3 block: the centre dot's 8 touching positions are all covered, so it
  // can only be named on a farther ring, through a leader.
  const pts = [];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) pts.push({ id: `p${i}${j}`, x: 300 + i * 12, y: 200 + j * 12, text: `N${i}${j}` });
  const out = placeLabels(pts, o);
  assert.equal(out.size, 9);
  const floated = [...out.values()].filter((v) => v.leader);
  assert.ok(floated.length > 0);
  const boxes = [...out].map(([id, v]) => ({ id, x: v.x, y: v.y - 12, w: measure(pts.find((p) => p.id === id).text), h: 12 * 1.3 }));
  const hit = (a, c) => a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h;
  for (const a of boxes) for (const c of boxes) if (a !== c) assert.ok(!hit(a, c), `${a.id} vs ${c.id}`);
  // No leader runs through another name (sampled along the line).
  for (const [id, v] of out) {
    if (!v.leader) continue;
    const L = v.leader;
    for (let s = 0; s <= 20; s++) {
      const x = L.x1 + (L.x2 - L.x1) * s / 20, y = L.y1 + (L.y2 - L.y1) * s / 20;
      for (const c of boxes) if (c.id !== id) assert.ok(!hit({ x, y, w: 0.01, h: 0.01 }, c), `${id} leader over ${c.id}`);
    }
  }
});

test("layout: the repair pass names more dots, and `avoid` boxes stay clear", () => {
  const measure = (s) => s.length * 7;
  const o = { font: 12, r: 4, width: 400, height: 300, measure, rings: 1 };
  // A dense random cloud (fixed seed): moving one blocking name aside frees room.
  let seed = 1;
  const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const cloud = Array.from({ length: 60 }, (_, i) => ({ id: `c${i}`, x: 50 + rnd() * 300, y: 50 + rnd() * 200, text: `Name${i}` }));
  const withRepair = placeLabels(cloud, o), without = placeLabels(cloud, { ...o, repair: false });
  assert.ok(withRepair.size > without.size, `${withRepair.size} vs ${without.size}`);
  const boxes = [...withRepair].map(([id, v]) => ({ x: v.x, y: v.y - 12, w: measure(cloud.find((p) => p.id === id).text), h: 12 * 1.3 }));
  const hit = (a, c) => a.x < c.x + c.w && c.x < a.x + a.w && a.y < c.y + c.h && c.y < a.y + a.h;
  for (const a of boxes) for (const c of boxes) if (a !== c) assert.ok(!hit(a, c));
  for (const a of boxes) for (const p of cloud) assert.ok(!hit(a, { x: p.x - 4, y: p.y - 4, w: 8, h: 8 }));
  // A name never lands on an avoided box (the watermark).
  const solo = [{ id: "x", x: 200, y: 150, text: "Xx" }];
  const right = placeLabels(solo, o).get("x");
  const moved = placeLabels(solo, { ...o, avoid: [{ x: 200, y: 130, w: 60, h: 40 }] }).get("x");
  assert.ok(right.x > 200 && moved.x < 200);
});

test("colorize nbn: each nomenclature takes the class colour it shares most drugs with", () => {
  const catLabels = { atyp: "Atypical", ssri: "SSRI", other: "Other" };
  const d = (id, cat, nbn) => drug(id, [], { categories: [cat], nbn });
  const drugs = [
    d("a1", "atyp", "DS-RAn"), d("a2", "atyp", "DS-RAn"), d("a3", "atyp", "D-RAn"),
    d("s1", "ssri", "S-RI"), d("s2", "ssri", "S-RI"), d("x", "atyp", "S-RI"),
  ];
  const ctx = { catLabels, unknown: "?", t: (k) => k };
  const cls = colorize(drugs, "category", ctx).colorOf, nbn = colorize(drugs, "nbn", ctx).colorOf;
  // DS-RAn keeps the atypical colour, S-RI the SSRI one; D-RAn takes a spare colour.
  for (const id of ["a1", "a2", "s1", "s2"]) assert.equal(nbn.get(id), cls.get(id));
  assert.notEqual(nbn.get("a3"), nbn.get("a1"));
  assert.notEqual(nbn.get("a3"), nbn.get("s1"));
});

test("filter: marketed keeps only drugs with a current holder", () => {
  const drugs = [drug("on", [], { holders: [{ market: "us" }] }), drug("off", []), drug("empty", [], { holders: [] })];
  const ids = filterDrugs(drugs, { ...DEFAULT_VIEW, hidden: new Set(), marketed: true }).map((d) => d.id);
  assert.deepEqual(ids, ["on"]);
  assert.equal(filterDrugs(drugs, { ...DEFAULT_VIEW, hidden: new Set(), marketed: false }).length, 3);
  assert.equal(DEFAULT_VIEW.marketed, true, "the map opens on marketed drugs only");
});

test("pickSet: pick narrows from all, then toggles; drop removes; axis order kept", () => {
  const u = ["d2", "h1", "5ht2a"];
  assert.deepEqual(pickSet(null, ["d2"], "pick", u), ["d2"]);
  assert.deepEqual(pickSet(["d2"], ["5ht2a"], "pick", u), ["d2", "5ht2a"]);
  assert.deepEqual(pickSet(["d2", "h1"], ["h1"], "pick", u), ["d2"]);
  assert.deepEqual(pickSet(null, ["h1"], "drop", u), ["d2", "5ht2a"]);
  // A whole group: added when partly in, removed when fully in.
  assert.deepEqual(pickSet(["h1"], ["d2", "h1"], "pick", u), ["h1", "d2"]);
  assert.deepEqual(pickSet(["h1", "d2"], ["d2", "h1"], "pick", u), []);
});

test("only: [] keeps no feature (the picker's None), null keeps every one", () => {
  const drugs = [drug("a", [b("d2", 1), b("h1", 1)])];
  assert.equal(buildProfiles(drugs, { only: [] }).size, 0);
  assert.equal(buildProfiles(drugs, { only: null }).get("a").size, 2);
});

test("spread: touching dots move apart, by at most one diameter each", () => {
  const r = 4;
  const pts = [{ id: "a", x: 100, y: 100 }, { id: "b", x: 102, y: 100 }, { id: "far", x: 300, y: 300 }];
  const out = spreadPoints(pts, r);
  assert.ok(!out.has("far"), "a dot touching nothing stays put");
  const at = (p) => out.get(p.id) || p;
  const [a, b] = [at(pts[0]), at(pts[1])];
  assert.ok(Math.hypot(a.x - b.x, a.y - b.y) >= 2 * r + 1 - 1e-6, "they end a dot width apart");
  for (const p of pts.slice(0, 2)) {
    const q = at(p);
    assert.ok(Math.hypot(q.x - p.x, q.y - p.y) <= 2 * r + 1e-6, "each moves at most one diameter");
  }
  // The direction survives: a stays left of b.
  assert.ok(a.x < b.x);
});

test("spread: dots already a dot width apart do not move", () => {
  assert.equal(spreadPoints([{ id: "a", x: 0, y: 0 }, { id: "b", x: 9, y: 0 }], 4).size, 0);
});

test("spread: a big coincident lump unfolds with no two dots overlapping", () => {
  // e.g. 15 benzodiazepines with identical profiles share one pixel.
  const r = 4, pts = Array.from({ length: 15 }, (_, i) => ({ id: `bz${i}`, x: 200, y: 200 }));
  const q = [...spreadPoints(pts, r).values()];
  assert.equal(q.length, 15);
  for (let i = 0; i < q.length; i++) {
    for (let j = i + 1; j < q.length; j++) {
      assert.ok(Math.hypot(q[i].x - q[j].x, q[i].y - q[j].y) >= 2 * r, `dots ${i} and ${j} overlap`);
    }
  }
});

test("spread: coincident dots fan out, deterministically by id", () => {
  const pts = ["c", "a", "b"].map((id) => ({ id, x: 50, y: 50 }));
  const one = spreadPoints(pts, 4), two = spreadPoints([...pts].reverse(), 4);
  assert.equal(one.size, 3);
  for (const id of ["a", "b", "c"]) assert.deepEqual(one.get(id), two.get(id));
  const q = [...one.values()];
  for (let i = 0; i < q.length; i++) {
    for (let j = i + 1; j < q.length; j++) assert.ok(Math.hypot(q[i].x - q[j].x, q[i].y - q[j].y) > 4);
  }
});

test("inertOptions: the Advanced switches that cannot change this view", async () => {
  const { inertOptions } = await import("../../public/js/drug-map/model.js");
  const v = (sources, only = null) => inertOptions({ sources, only });
  assert.deepEqual(v(["receptors"]), {});
  assert.deepEqual(Object.keys(v(["effects"])), ["signed"]);
  assert.deepEqual(Object.keys(v(["tone"])), ["signed", "measuredKi"]);
  assert.deepEqual(v(["receptors", "effects"]), {});
  assert.deepEqual(Object.keys(v(["sleep"])), ["signed"]); // its weight reads Measured Ki
  // A picked subset counts: only tone / effect features picked leaves Signed inert.
  assert.deepEqual(Object.keys(v(["receptors", "tone"], ["tone:serotonin", "tone:dopamine", "tone:gaba"])), ["signed", "measuredKi"]);
  assert.deepEqual(v(["receptors", "effects"], ["d2", "h1", "effect:sedation"]), {});
  // One or two picked features are plotted raw: Normalize is inert.
  assert.deepEqual(Object.keys(v(["receptors"], ["d2", "h1"])), ["normalize.shape"]);
  // Kinetics alone: no affinity switch applies, and neither normalization touches the block.
  assert.deepEqual(v(["pk"]), {
    signed: "drugmap.inert.signed",
    measuredKi: "drugmap.inert.measuredKi",
    "normalize.shape": "drugmap.inert.normPk",
    "normalize.dose": "drugmap.inert.normPk",
  });
  // Mixed with receptors, both normalizations apply again (to the affinity block).
  assert.deepEqual(v(["receptors", "pk"]), {});
});
