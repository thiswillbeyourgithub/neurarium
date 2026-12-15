// The drug map's maths, DOM-free so it is unit tested (tools/tests/drug_map.test.mjs):
// each drug's binding profile as an affinity vector over the targets, a 2-component
// PCA of the drugs on screen, the view filter, and the point colours.
//
// Features, each drug one vector over named keys:
//   - receptors: one key per target, affinity `pKi - PKI_FLOOR` where pKi = 9 - log10(Ki
//     nM), so a Ki of 10 µM or weaker scores 0 (too weak to matter) and 1 nM scores 4.
//     With `measuredKi` (the view's default) a binding with no measured Ki (a
//     Stahl-listed one, say) is left out, so every position rests on measured
//     affinities; without it a source still states it, so it gets PKI_UNMEASURED, a
//     middling affinity. A drug with no measured Ki at all is never mapped
//     (`mappableDrugs`): its whole vector would be placeholders. `signed` multiplies it
//     by the binding's net effect (EFFECT_SIGN), so an agonist and an antagonist of one
//     receptor land on opposite sides; a binding with no stated direction then counts 0.
//   - tone: one key per transmitter system (`tone:<kind>`), the drug's signed net tone
//     (`drug.flowSystems[kind].sum`, the panel's "net neurotransmission").
//   - effects (BETA): one key per body effect the drug may produce (`effect:<id>`, the
//     derived effect index, `drug.possibleEffects`: a receptor's sourced effect joined
//     to the drug's binding direction), valued by the strongest affinity among the
//     bindings behind it (same `pKi - PKI_FLOOR` scale, `measuredKi` applies). Unsigned:
//     an effect is a possibility, it has no opposite.
//   - sleep (BETA): one key per sleep effect a review states for the drug itself
//     (`sleep:<effect>`, the drug_sleep nodes, `drug.effectNodes.sleep`), valued by the
//     drug's strongest binding affinity (same scale, `measuredKi` applies): no binding
//     stands behind a drug-level statement, so the drug's potency weighs it. Unsigned.
//   - pk (BETA): one key per pharmacokinetic / physicochemical figure the drug carries
//     (`pk:<metric>`, PK_METRICS), the axis benzodiazepines actually differ on, since
//     their binding profiles are nearly identical. Hours (half-life, Tmax) span orders of
//     magnitude, so they enter as log10(hours) and a range averages in log space (the
//     geometric mean: alprazolam's 12-15 h -> 13.4 h). Bioavailability is the oral
//     route's fraction, lipophilicity XLogP3, polarity TPSA, brain entry logBB. The six
//     units are incomparable (0.3-300 h, -2..7, 10-150 Å², 0-1), and `pca` centres its
//     columns but does not scale them, so each metric is z-scored over the whole roster
//     handed to buildProfiles (a correlation-matrix PCA): a raw PCA would be TPSA's alone.
//     Standardizing over the roster, not the filtered set, keeps the axes still when a
//     filter changes; it also makes a drug the corpora have no figure for read as
//     "average" rather than as an extreme 0. `normalize` never touches this block (unit
//     length over z-scores is meaningless, and no dose equalizes hours), and a z-score of
//     exactly 0 (a drug right at the mean) is kept, not dropped as an empty feature.
//   Any non-empty set of sources sits side by side in one vector (`sources`).
// `normalize` is one of NORM_MODES:
//   "off" (the default) / "none" in the UI: raw values, so a potent, promiscuous drug
//     sits further out than a weak, selective one.
//   "shape" ("Proportions" in the UI): each block scaled to unit length on its own, so the map places
//     drugs by the SHAPE of a profile (which targets, in what proportion), not by overall
//     potency or how many targets a corpus happened to list, and combined blocks weigh
//     the same.
//   "dose": dose-equalized occupancy. Potency alone is clinically invisible (a drug twice
//     as weak is just given at twice the dose), so each drug is "dosed" until its
//     strongest binding sits at DOSE_OCCUPANCY (80%), and every receptor / effect value
//     becomes the occupancy that dose reaches there: C = 4 Ki_main, occ_i = C / (C + Ki_i),
//     i.e. 1 / (1 + 10^(pKi_main - pKi_i) / 4). e.g. Ki_main 1 nM: a 10 nM target 0.29,
//     a 100 nM one 0.04. The anchor is the drug's strongest binding over ALL its bindings
//     (Measured Ki only applies), whatever is plotted: the dose is the drug's, not the
//     view's. It assumes that binding is the one titrated, which is not always so
//     (quetiapine binds H1 harder than D2). Tone has no Ki to dose against, so it gets
//     "shape" scaling.

/** pKi at and below which a binding counts as no binding (Ki >= 10 µM). */
export const PKI_FLOOR = 5;
/** Assumed pKi for a stated binding without a measured Ki (100 nM). */
export const PKI_UNMEASURED = 7;
/** Signed mode: a binding's net effect as a sign. A partial agonist / modulator
 *  ("modulate") counts as half an agonist; an affinity-only binding (no effect) as 0. */
export const EFFECT_SIGN = { boost: 1, block: -1, modulate: 0.5 };
export const FEATURE_SOURCES = ["receptors", "tone", "effects", "sleep", "pk"];
export const TONE_PREFIX = "tone:";
export const EFFECT_PREFIX = "effect:";
export const SLEEP_PREFIX = "sleep:";
export const PK_PREFIX = "pk:";
/** The sources whose keys carry a prefix, in FEATURE_SOURCES order: [source, prefix]. */
export const PREFIXED_SOURCES = [["tone", TONE_PREFIX], ["effects", EFFECT_PREFIX], ["sleep", SLEEP_PREFIX], ["pk", PK_PREFIX]];
/** The BETA sources (their toggle reads "(beta)"). */
export const BETA_SOURCES = new Set(["effects", "sleep", "pk"]);
/** A receptor / target feature key, as opposed to a tone, body-effect, sleep or pk key. */
export const isTargetKey = (k) => !PREFIXED_SOURCES.some(([, p]) => k.startsWith(p));

/** A figure and its optional upper bound as one number: the range's midpoint. */
const mid = (lo, hi) => (typeof lo !== "number" ? null : typeof hi === "number" ? (lo + hi) / 2 : lo);
/** Hours on the log10 axis, a range averaged there (so the midpoint is geometric). */
const logHours = (v) => {
  const lg = (h) => (typeof h === "number" && h > 0 ? Math.log10(h) : null);
  return v ? mid(lg(v.hours), lg(v.hours_max)) : null;
};
/**
 * The "pk" source's metrics, in picker order: a drug -> its value on that metric's own
 * human axis (log10 hours, a fraction, XLogP3, Å², logBB), or null when no corpus states
 * it. Read off the viewer-side drug (js/data/drug-facts.js), never the stored JSON.
 */
export const PK_VALUE = {
  half_life: (d) => logHours(d.halfLife),
  tmax: (d) => logHours(d.tmax),
  // Oral only: comparing an oral figure with an intranasal one would plot the route.
  bioavailability: (d) => {
    const oral = (d.bioavailability || []).find((x) => x.route === "oral");
    const p = oral ? mid(oral.percent, oral.percentMax) : null;
    return p == null ? null : p / 100;
  },
  xlogp: (d) => (d.xlogp ? d.xlogp.value : null),
  tpsa: (d) => (d.tpsa ? d.tpsa.value : null),
  logbb: (d) => (d.bbb ? mid(d.bbb.logbb, d.bbb.logbbMax) : null),
};
export const PK_METRICS = Object.keys(PK_VALUE);
const pkValueOf = (d, metric) => {
  const v = PK_VALUE[metric](d);
  return typeof v === "number" && Number.isFinite(v) ? v : null;
};

/**
 * Standardize the "pk" metrics over one roster: mean 0, sd 1 per metric, so six
 * incomparable units weigh the same in the PCA (see the module comment). A metric fewer
 * than two drugs carry, or one every drug agrees on (sd 0), is dropped rather than
 * divided by zero.
 * @param {object[]} drugs
 * @returns {(metric: string, value: number) => number|null} the z-score, null if dropped
 */
export function pkStandardizer(drugs) {
  const stats = new Map();
  for (const m of PK_METRICS) {
    const xs = drugs.map((d) => pkValueOf(d, m)).filter((v) => v !== null);
    if (xs.length < 2) continue;
    const mean = xs.reduce((a, b) => a + b, 0) / xs.length;
    const sd = Math.sqrt(xs.reduce((a, b) => a + (b - mean) ** 2, 0) / xs.length);
    if (sd > 0) stats.set(m, { mean, sd });
  }
  return (metric, value) => {
    const s = stats.get(metric);
    return s ? (value - s.mean) / s.sd : null;
  };
}

/** Whether a drug carries any "pk" figure at all (so the map can place it with no Ki). */
export const hasPkFeature = (d) => PK_METRICS.some((m) => pkValueOf(d, m) !== null);

export const NORM_MODES = ["off", "shape", "dose"]; // picker order, "off" first
/** "dose" normalization: the occupancy each drug's strongest binding is dosed to. */
export const DOSE_OCCUPANCY = 0.8;

const hasMeasuredKi = (b) => !!b.ki && typeof b.ki.median === "number" && b.ki.median > 0;
const affinityOf = (b) => {
  const pki = hasMeasuredKi(b) ? 9 - Math.log10(b.ki.median) : PKI_UNMEASURED;
  return Math.max(0, pki - PKI_FLOOR);
};
/** A drug's strongest binding affinity (pKi - PKI_FLOOR), over measured Ki only with
 *  `measuredKi`: the dose anchor, and what weighs a drug-level sleep statement. */
const strongestAffinity = (d, measuredKi) => Math.max(0, ...(d.bindings || [])
  .filter((b) => b.target && (!measuredKi || hasMeasuredKi(b))).map(affinityOf));

/**
 * Each drug's feature vector (see the module comment). Receptor features use
 * `drug.bindings` (which carries a prodrug's borrowed bindings, so lisdexamfetamine sits
 * by dextroamphetamine), not the separate active-metabolite bindings; a target bound
 * twice keeps its strongest value. `only` keeps just those keys (target ids,
 * `tone:<kind>`, `effect:<id>`, `sleep:<effect>` and/or `pk:<metric>`; `[]` keeps none,
 * null every one). `measuredKi`
 * drops the bindings with no measured Ki from the receptor and effect blocks. Drugs
 * whose vector is all zero get none (they cannot be placed). `normalize`: see the module
 * comment.
 * @param {object[]} drugs
 * @param {{normalize?: "shape"|"dose"|"off", signed?: boolean, sources?: string[], only?: string[]|null,
 *   measuredKi?: boolean}} [opts]
 * @returns {Map<string, Map<string, number>>} drug id -> (feature key -> value)
 */
export function buildProfiles(drugs, { normalize = "off", signed = false, sources = ["receptors"], only = null, measuredKi = false } = {}) {
  const keep = only ? new Set(only) : null;
  // Over the whole roster handed in, not the filtered subset: see the module comment.
  const pkZ = sources.includes("pk") ? pkStandardizer(drugs) : null;
  const out = new Map();
  for (const d of drugs) {
    const rec = new Map(), tone = new Map(), eff = new Map(), slp = new Map(), pk = new Map();
    if (sources.includes("receptors")) {
      for (const b of d.bindings || []) {
        if (!b.target || (measuredKi && !hasMeasuredKi(b))) continue;
        const a = affinityOf(b) * (signed ? EFFECT_SIGN[b.effect] || 0 : 1);
        if (Math.abs(a) > Math.abs(rec.get(b.target) || 0)) rec.set(b.target, a);
      }
    }
    if (sources.includes("tone")) {
      for (const [kind, f] of Object.entries(d.flowSystems || {})) {
        if (f.sum) tone.set(TONE_PREFIX + kind, f.sum);
      }
    }
    if (sources.includes("effects")) {
      for (const e of d.possibleEffects || []) {
        const a = Math.max(0, ...e.via.map(({ binding }) =>
          (measuredKi && !hasMeasuredKi(binding) ? 0 : affinityOf(binding))));
        if (a) eff.set(EFFECT_PREFIX + e.effect, a);
      }
    }
    if (sources.includes("sleep")) {
      const a = strongestAffinity(d, measuredKi);
      for (const n of (d.effectNodes || {}).sleep || []) if (a) slp.set(SLEEP_PREFIX + n.effect, a);
    }
    if (pkZ) {
      for (const m of PK_METRICS) {
        const raw = pkValueOf(d, m);
        const z = raw === null ? null : pkZ(m, raw);
        if (z !== null) pk.set(PK_PREFIX + m, z);
      }
    }
    // The affinity blocks' values are pKi - PKI_FLOOR, so the anchor is too.
    const occupancy = normalize === "dose" ? doseOccupancy(d, measuredKi) : null;
    const v = new Map();
    for (const block of [rec, tone, eff, slp, pk]) {
      // A pk z-score of 0 is a real value (the roster mean), not an absent feature.
      const kept = [...block].filter(([k, w]) => (w || block === pk) && (!keep || keep.has(k)));
      const norm = Math.hypot(...kept.map(([, w]) => w));
      const scale = block === pk || normalize === "off" ? (w) => w
        : occupancy && block !== tone ? occupancy : (w) => w / norm;
      for (const [k, w] of kept) v.set(k, scale(w));
    }
    if (v.size) out.set(d.id, v);
  }
  return out;
}

/**
 * "dose" normalization for one drug: a value (pKi - PKI_FLOOR, signed or not) -> the
 * occupancy at that affinity once the drug's strongest binding is dosed to
 * DOSE_OCCUPANCY (see the module comment), keeping its sign.
 * e.g. strongest pKi 9 (a = 4): a = 4 -> 0.8, a = 3 -> 0.29, a = -2 (blocked, pKi 7) -> -0.04
 * @param {object} d
 * @param {boolean} measuredKi
 * @returns {(w: number) => number}
 */
function doseOccupancy(d, measuredKi) {
  const top = strongestAffinity(d, measuredKi);
  const k = DOSE_OCCUPANCY / (1 - DOSE_OCCUPANCY); // C / Ki_main
  return (w) => Math.sign(w) / (1 + 10 ** (top - Math.abs(w)) / k);
}

/**
 * One selection gesture on a filter list (the class chips, the target picker). `cur`
 * null = everything selected; `keys` = what was clicked (one class, one target, or a
 * whole system's targets). "pick" narrows everything to `keys`, else toggles them (all
 * already in -> out, otherwise added); "drop" removes them from `cur` (or everything).
 * Order is kept and new keys appended, since the picker's first two are the x / y axes.
 * e.g. universe ["d2", "h1", "5ht2a"]:
 *   pickSet(null, ["d2"], "pick", u)         -> ["d2"]
 *   pickSet(["d2"], ["5ht2a"], "pick", u)    -> ["d2", "5ht2a"]
 *   pickSet(["d2", "h1"], ["h1"], "pick", u) -> ["d2"]
 *   pickSet(null, ["h1"], "drop", u)         -> ["d2", "5ht2a"]
 * @param {string[]|null} cur
 * @param {string[]} keys
 * @param {"pick"|"drop"} mode
 * @param {string[]} universe
 * @returns {string[]}
 */
export function pickSet(cur, keys, mode, universe) {
  if (mode === "drop") return (cur || universe).filter((k) => !keys.includes(k));
  if (!cur) return [...keys];
  if (keys.every((k) => cur.includes(k))) return cur.filter((k) => !keys.includes(k));
  return [...cur, ...keys.filter((k) => !cur.includes(k))];
}

/**
 * Plot one or two chosen features directly, no PCA: x = the first key's value, y =
 * the second's (0 when only one is chosen). What "5-HT2A vs D2" asks for.
 * @returns {Map<string, {x:number, y:number}>}
 */
export function directPoints(ids, profiles, keys) {
  return new Map(ids.map((id) => {
    const v = profiles.get(id);
    return [id, { x: v.get(keys[0]) || 0, y: keys[1] ? v.get(keys[1]) || 0 : 0 }];
  }));
}

/**
 * Two-component PCA of the given drugs' profiles: centre each target column over THIS
 * set, take the covariance's top two eigenvectors by power iteration with deflation.
 * Cheap enough to rerun on every view (n drugs x p targets: a p x p covariance, p ~ 150).
 * Each axis is sign-fixed so its largest loading is positive, so a small filter change
 * does not mirror the whole map.
 * @param {string[]} ids  drug ids to place (each must have a profile)
 * @param {Map<string, Map<string, number>>} profiles
 * @returns {{points: Map<string, {x:number, y:number}>,
 *   axes: {share:number, loadings:{target:string, w:number, mean:number}[]}[]}}
 *   (`mean` is the feature's raw mean over `ids`: its sign says what most of them do to it, js/drug-map/axis.js)
 */
export function pca(ids, profiles) {
  const targets = [...new Set(ids.flatMap((id) => [...profiles.get(id).keys()]))].sort();
  const p = targets.length, n = ids.length;
  const col = new Map(targets.map((t, i) => [t, i]));
  const X = ids.map((id) => {
    const row = new Float64Array(p);
    for (const [t, w] of profiles.get(id)) row[col.get(t)] = w;
    return row;
  });
  const mean = new Float64Array(p);
  for (const row of X) for (let j = 0; j < p; j++) mean[j] += row[j] / n;
  for (const row of X) for (let j = 0; j < p; j++) row[j] -= mean[j];
  const C = Array.from({ length: p }, () => new Float64Array(p));
  for (const row of X) {
    for (let i = 0; i < p; i++) {
      if (!row[i]) continue;
      for (let j = i; j < p; j++) C[i][j] += row[i] * row[j];
    }
  }
  let total = 0;
  for (let i = 0; i < p; i++) {
    for (let j = 0; j < i; j++) C[i][j] = C[j][i];
    total += C[i][i];
  }
  const axes = [];
  for (let k = 0; k < 2; k++) {
    const { vec, value } = topEigen(C, p);
    // Deflate so the next pass finds the next component.
    for (let i = 0; i < p; i++) for (let j = 0; j < p; j++) C[i][j] -= value * vec[i] * vec[j];
    let big = 0;
    for (let i = 0; i < p; i++) if (Math.abs(vec[i]) > Math.abs(vec[big])) big = i;
    if (vec[big] < 0) for (let i = 0; i < p; i++) vec[i] = -vec[i];
    axes.push({
      vec,
      share: total > 0 ? Math.max(0, value) / total : 0,
      loadings: targets.map((target, i) => ({ target, w: vec[i], mean: mean[i] }))
        .filter((l) => l.w).sort((a, b) => Math.abs(b.w) - Math.abs(a.w)),
    });
  }
  const points = new Map();
  ids.forEach((id, r) => {
    const dot = (v) => X[r].reduce((s, x, j) => s + x * v[j], 0);
    points.set(id, { x: p ? dot(axes[0].vec) : 0, y: p ? dot(axes[1].vec) : 0 });
  });
  return { points, axes: axes.map(({ share, loadings }) => ({ share, loadings })) };
}

// Dominant eigenpair of a symmetric PSD matrix by power iteration from a fixed,
// deterministic start (so the same view always draws the same map).
function topEigen(C, p) {
  let vec = Float64Array.from({ length: p }, (_, i) => 1 + (i % 7) / 10);
  let value = 0;
  for (let it = 0; it < 300 && p; it++) {
    const next = new Float64Array(p);
    for (let i = 0; i < p; i++) {
      let s = 0;
      for (let j = 0; j < p; j++) s += C[i][j] * vec[j];
      next[i] = s;
    }
    const norm = Math.hypot(...next);
    if (!norm) return { vec: new Float64Array(p), value: 0 };
    for (let i = 0; i < p; i++) next[i] /= norm;
    const delta = next.reduce((s, x, i) => s + Math.abs(x - vec[i]), 0);
    vec = next;
    value = norm;
    if (delta < 1e-10) break;
  }
  return { vec, value };
}

/** The map's default view: every class, every year, nothing hidden. */
export const DEFAULT_VIEW = Object.freeze({
  cats: null,          // null = all categories, else a Set of primary category keys
  years: null,         // null = any year, else [from, to] (drugs with no year drop out)
  hidden: new Set(),   // drug ids hidden by hand
  color: "category",   // one of COLOR_MODES
  labels: true,
  spread: true,        // nudge overlapping dots apart on screen (js/drug-map/spread.js)
  normalize: "off",    // one of NORM_MODES (see buildProfiles); presets inherit it
  signed: true,        // agonist vs antagonist on opposite signs
  marketed: true,      // only drugs with a current marketing authorisation (US or FR holder)
  measuredKi: true,    // leave out bindings with no measured Ki (see buildProfiles)
  sources: ["receptors"], // a non-empty subset of FEATURE_SOURCES, in that order
  only: null,          // null = every feature, else the chosen keys, in pick order
});

// A drug's major metabolic route: the enzymes a source calls its MAJOR substrate route,
// else its one substrate enzyme when it has only one (its only stated route).
function routeOf(d) {
  const subs = (d.enzymes || []).filter((e) => e.role === "substrate");
  const major = subs.filter((e) => e.strength === "major");
  const pick = major.length ? major : subs.length === 1 ? subs : [];
  if (!pick.length) return null;
  const names = [...new Set(pick.map((e) => e.label || e.enzyme))].sort();
  return [names.join(" + "), names.join(" + ")];
}

// Whether a drug's bindings all carry a measured Ki: "all" / "some" / "none".
function kiCoverage(d) {
  const bs = d.bindings || [];
  if (!bs.length) return null;
  const n = bs.filter(hasMeasuredKi).length;
  return n === bs.length ? "all" : n ? "some" : "none";
}

/**
 * The `sources` a `dmsrc` URL value names, in FEATURE_SOURCES order; the default when it
 * names none. An old link's "both" still reads as receptors + tone.
 * e.g. "effects,tone" -> ["tone", "effects"]; "both" -> ["receptors", "tone"]; "x" -> ["receptors"]
 * @param {string|null} value
 * @returns {string[]}
 */
export function parseSources(value) {
  const names = new Set(String(value || "").split(",").flatMap((s) => (s === "both" ? ["receptors", "tone"] : [s])));
  const out = FEATURE_SOURCES.filter((s) => names.has(s));
  return out.length ? out : [...DEFAULT_VIEW.sources];
}

/**
 * The Advanced switches that cannot change the map in this view, each with the i18n key
 * of why (shown greyed out with that reason, the stored value kept for when it applies
 * again). From buildProfiles: Signed only signs receptor bindings, Measured Ki only
 * filters bindings (read by the receptor, body-effect and sleep blocks, never by tone or
 * pk), and the "shape" normalization is skipped when one or two picked features are
 * plotted directly (unit length would put every drug on one circle; "dose" still
 * applies). A picked subset (`only`) counts too: Signed is inert with only tone / effect
 * features picked. The two normalization modes are keyed one by one
 * (`normalize.<mode>`), since a pk-only view takes neither.
 * e.g. {sources: ["effects"]} -> {signed: "drugmap.inert.signed"}
 *      {sources: ["tone"]}    -> {signed: ..., measuredKi: "drugmap.inert.measuredKi"}
 *      {sources: ["pk"]}      -> {signed: ..., measuredKi: ...,
 *                                 "normalize.shape": "drugmap.inert.normPk", "normalize.dose": ...}
 * @param {{sources: string[], only: string[]|null}} view
 * @returns {Object<string, string>}  switch key -> reason i18n key
 */
export function inertOptions(view) {
  const keys = view.only && view.only.length ? view.only : null;
  const uses = (source, test) => view.sources.includes(source) && (!keys || keys.some(test));
  const receptors = uses("receptors", isTargetKey);
  const effects = uses("effects", (k) => k.startsWith(EFFECT_PREFIX));
  const sleep = uses("sleep", (k) => k.startsWith(SLEEP_PREFIX));
  const tone = uses("tone", (k) => k.startsWith(TONE_PREFIX));
  const out = {};
  if (!receptors) out.signed = "drugmap.inert.signed";
  if (!receptors && !effects && !sleep) out.measuredKi = "drugmap.inert.measuredKi";
  if (!receptors && !effects && !sleep && !tone) {
    // Only pk features left: no normalization applies to that block at all.
    out["normalize.shape"] = "drugmap.inert.normPk";
    out["normalize.dose"] = "drugmap.inert.normPk";
  } else if (keys && keys.length <= 2) out["normalize.shape"] = "drugmap.inert.normalize";
  return out;
}

/** The drugs the map can show at all: those with at least one measured Ki, or any pk /
 *  physchem figure. A drug with neither would be placed by placeholder affinities alone,
 *  so it is left off rather than shown at a made-up spot; one with no Ki but a half-life
 *  (most benzodiazepines, barbiturates, anticonvulsants) is placeable by the "pk" source,
 *  and in a receptor view it simply gets no profile and counts as unplaced. */
export const mappableDrugs = (drugs) =>
  drugs.filter((d) => (d.bindings || []).some(hasMeasuredKi) || hasPkFeature(d));

export const COLOR_MODES = ["category", "nbn", "year", "lab", "route", "ki"];

export const primaryCategory = (d) => (d.categories && d.categories[0]) || "other";

/** The drugs a view keeps (before the profile check). */
export function filterDrugs(drugs, view) {
  return drugs.filter((d) => {
    if (view.hidden.has(d.id)) return false;
    if (view.cats && !view.cats.has(primaryCategory(d))) return false;
    // "Marketed" = someone holds a marketing authorisation today (a `holders[]` row,
    // US or France): withdrawn, discontinued and never-approved drugs drop.
    if (view.marketed && !(d.holders && d.holders.length)) return false;
    if (view.years) {
      const y = d.firstApproval && d.firstApproval.year;
      if (!y || y < view.years[0] || y > view.years[1]) return false;
    }
    return true;
  });
}

const UNKNOWN_COLOR = "#8a8f98";
// Ki coverage: every binding measured, only some, or none (a drug the map places by its
// pk figures alone, see mappableDrugs). A drug with no binding at all gets no key.
const KI_KEYS = ["all", "some", "none"];
const KI_COLORS = { all: "hsl(140, 55%, 52%)", some: "hsl(42, 80%, 55%)", none: "hsl(5, 70%, 58%)" };
// Categorical hue for the i-th key: golden-angle steps keep neighbours apart.
const hue = (i) => `hsl(${Math.round((i * 137.508) % 360)}, 62%, 56%)`;

/** A category's colour, fixed by its meta index so filtering never repaints it (the
 *  map's points and its category chips share it). */
export function categoryColor(cat, catLabels) {
  const i = Object.keys(catLabels).indexOf(cat);
  return i < 0 ? UNKNOWN_COLOR : hue(i);
}

/**
 * Give each key (a nomenclature, say) a class colour, chosen so switching the map from
 * "class" to this mode repaints as few points as possible: the (key, class) pairs that
 * share the most drugs claim their colour first, each class colour used once (a greedy
 * maximum-weight matching); keys left over take the unused class colours, then fresh hues.
 * E.g. NbN "dopamine, serotonin receptor antagonist" (mostly atypicals) inherits the
 * atypical colour, so those points keep theirs.
 * @returns {Map<string, string>} key -> colour
 */
export function matchClassColors(drugs, keys, keyOf, catLabels) {
  const overlap = new Map(); // "key\u0000cat" -> shared drugs
  for (const d of drugs) {
    const k = keyOf(d);
    if (!k) continue;
    const id = `${k[0]}\u0000${primaryCategory(d)}`;
    overlap.set(id, (overlap.get(id) || 0) + 1);
  }
  const pairs = [...overlap].map(([id, n]) => [...id.split("\u0000"), n])
    .sort((a, b) => b[2] - a[2] || a[0].localeCompare(b[0]) || a[1].localeCompare(b[1]));
  const out = new Map(), usedCats = new Set();
  for (const [k, cat] of pairs) {
    if (out.has(k) || usedCats.has(cat) || categoryColor(cat, catLabels) === UNKNOWN_COLOR) continue;
    out.set(k, categoryColor(cat, catLabels));
    usedCats.add(cat);
  }
  const spare = Object.keys(catLabels).filter((c) => !usedCats.has(c)).map((c) => categoryColor(c, catLabels));
  let fresh = Object.keys(catLabels).length;
  for (const k of keys) if (!out.has(k)) out.set(k, spare.shift() || hue(fresh++));
  return out;
}

/**
 * Colour each drug for a mode, plus the legend that explains it.
 * Categorical modes (category / nbn / lab) colour by key, in first-seen order of
 * `keyOrder` then of the drugs; `year` is a ramp, older paler, more recent stronger.
 * @param {object[]} drugs  the placed drugs
 * @param {string} mode
 * @param {{catLabels: Object<string,string>, unknown: string, t: Function}} ctx
 * @returns {{colorOf: Map<string,string>, legend: {label:string, color:string, count:number}[],
 *   ramp: {from:number, to:number}|null}}
 */
export function colorize(drugs, mode, { catLabels, unknown, t }) {
  const colorOf = new Map();
  if (mode === "year") {
    const years = drugs.map((d) => d.firstApproval && d.firstApproval.year).filter(Boolean);
    const from = Math.min(...years), to = Math.max(...years);
    for (const d of drugs) {
      const y = d.firstApproval && d.firstApproval.year;
      if (!y) { colorOf.set(d.id, UNKNOWN_COLOR); continue; }
      const f = to > from ? (y - from) / (to - from) : 1;
      colorOf.set(d.id, `hsl(212, ${Math.round(12 + 78 * f)}%, ${Math.round(74 - 26 * f)}%)`);
    }
    return { colorOf, legend: [], ramp: years.length ? { from, to } : null };
  }
  const keyOf = {
    category: (d) => [primaryCategory(d), catLabels[primaryCategory(d)] || primaryCategory(d)],
    nbn: (d) => (d.nbn ? [d.nbn, d.nbn] : null),
    lab: (d) => (d.originator && d.originator.name ? [d.originator.name, d.originator.name] : null),
    route: routeOf,
    ki: (d) => { const k = kiCoverage(d); return k ? [k, t(`drugmap.ki.${k}`)] : null; },
  }[mode];
  // Category keys follow the meta order (so a class keeps its colour across views);
  // the others by frequency, the commonest first.
  const counts = new Map();
  for (const d of drugs) {
    const k = keyOf(d);
    if (!k) continue;
    if (!counts.has(k[0])) counts.set(k[0], { label: k[1], count: 0 });
    counts.get(k[0]).count++;
  }
  const fixed = { category: Object.keys(catLabels), ki: KI_KEYS }[mode];
  const keys = fixed
    ? [...fixed, ...counts.keys()].filter((k, i, a) => counts.has(k) && a.indexOf(k) === i)
    : [...counts.keys()].sort((a, b) => counts.get(b).count - counts.get(a).count || a.localeCompare(b));
  const colorKey = mode === "nbn" ? matchClassColors(drugs, keys, keyOf, catLabels)
    : new Map(keys.map((k, i) =>
      [k, mode === "category" ? categoryColor(k, catLabels) : mode === "ki" ? KI_COLORS[k] : hue(i)]));
  for (const d of drugs) {
    const k = keyOf(d);
    colorOf.set(d.id, k ? colorKey.get(k[0]) : UNKNOWN_COLOR);
  }
  const legend = keys.map((k) => ({ key: k, label: counts.get(k).label, color: colorKey.get(k), count: counts.get(k).count }));
  const missing = drugs.filter((d) => !keyOf(d)).length;
  if (missing) legend.push({ key: null, label: unknown, color: UNKNOWN_COLOR, count: missing });
  return { colorOf, legend, ramp: null };
}
