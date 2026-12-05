// Tiny dependency-free helpers shared across the viewer (no DOM, no three.js), so
// the data loader, the panels and the node-testable modules import one copy.

/**
 * Group a list into a Map of arrays, keys and members both in first-seen order.
 * @template T, K
 * @param {Iterable<T>} list
 * @param {(item: T) => K} keyFn
 * @returns {Map<K, T[]>}
 */
export function groupBy(list, keyFn) {
  const out = new Map();
  for (const item of list) {
    const k = keyFn(item);
    const bucket = out.get(k);
    if (bucket) bucket.push(item);
    else out.set(k, [item]);
  }
  return out;
}

/** `accumbens_R` -> `accumbens`: side-stripped base id. A hemisphere
 * rendering detail, so anything keyed by region (expression, search rows, deep
 * links) keys by base. */
export function stripSide(id) {
  return String(id == null ? "" : id).replace(/_[LR]$/, "");
}

/** A projection's route with the hemisphere dropped, so a pathway and its mirror
 * twin share it: {from: "caudate_R", to: "globus_pallidus_R"} -> "caudate->globus_pallidus". */
export const baseRoute = (proj) => `${stripSide(proj.from)}->${stripSide(proj.to)}`;

/**
 * The distinct routes among `projs`, one projection per baseRoute (the first seen,
 * so the picked side leads): what a connection panel lists when one name covers
 * several pathways (Striatopallidal runs from the caudate and from the putamen, each
 * on both sides: four arrows, two routes).
 * @param {object[]} projs
 * @returns {object[]}
 */
export const distinctRoutes = (projs) => [...groupBy(projs, baseRoute).values()].map((g) => g[0]);

/**
 * A structure id's left/right twin (a midline id, with no suffix, maps to
 * itself), following the data + viewer's `_R`/`_L` convention.
 * @param {string} id
 * @returns {string}
 */
export const mirrorId = (id) =>
  id.endsWith("_R") ? `${id.slice(0, -2)}_L`
    : id.endsWith("_L") ? `${id.slice(0, -2)}_R`
      : id;

// Fold a drug / metabolite name for joining ("Desmethyldiazepam (nordazepam)" ->
// "desmethyldiazepamnordazepam").
export const normName = (s) => (s || "").toLowerCase().replace(/[^a-z0-9]/g, "");

// A stored figure the shortest way (5 -> "5", 37.5 -> "37.5"), as the panels show it.
export const num = (v) => String(Number(v));

// `lo`, or `lo-hi` when a top is given: "76.1", "60-80".
export const numRange = (lo, hi) => num(lo) + (hi != null ? `-${num(hi)}` : "");

/**
 * Rate-limit `fn` to one call per `ms`, always on the latest arguments: a burst of
 * calls runs `fn` once (at most `ms` after the previous run) with the last ones.
 * e.g. 1000 pointer moves in one second run a 50 ms-throttled `fn` ~20 times.
 * @template {unknown[]} A
 * @param {(...args: A) => void} fn
 * @param {number} ms
 * @returns {(...args: A) => void}
 */
export function throttleLatest(fn, ms) {
  let args = null, timer = null, last = -Infinity;
  const run = () => {
    timer = null;
    last = Date.now();
    fn(...args);
  };
  return (...next) => {
    args = next;
    if (timer === null) timer = setTimeout(run, Math.max(0, last + ms - Date.now()));
  };
}
