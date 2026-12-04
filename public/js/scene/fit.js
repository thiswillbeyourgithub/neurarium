// Pure framing maths shared by the explode layout and the camera focus: where a region
// sits at a given spread, how far back the camera must sit to keep a point in view, and the regions a
// pathway-lighting focus must keep in shot. No three.js import (anything with x/y/z
// works), so the node tests load it directly.

// Explode slider is 0..1; this is how much extra radial distance the most outward
// regions travel at slider = 1 (as a multiple of their base distance from the brain
// center). Large enough that full separation spreads the regions well apart (the deep
// nuclei get plenty of room to be inspected); the camera maxDistance (see initThree) is
// comfortably beyond the farthest region so the user can zoom out to see the whole spread.
export const EXPLODE_STRENGTH = 2.5;

/** How far a region `baseLen` from the brain center is pushed out at spread `amount`. */
export const spreadDistance = (baseLen, amount) => baseLen * amount * EXPLODE_STRENGTH;

/**
 * A region's center at spread `amount`: `base + dir * spreadDistance(|base|, amount)`,
 * the position applyExplode gives it, computed without moving anything, so a focus can
 * frame the layout an auto-spread is about to reach.
 * e.g. base {x: 2, y: 0, z: 0}, dir {x: 1, y: 0, z: 0}, amount 1 -> {x: 7, y: 0, z: 0}.
 */
export function spreadCenter(base, dir, amount) {
  const d = spreadDistance(Math.hypot(base.x, base.y, base.z), amount);
  return { x: base.x + dir.x * d, y: base.y + dir.y * d, z: base.z + dir.z * d };
}

/**
 * How far along `axis.dir` (unit, target -> camera) the camera must sit from the view
 * center so the point `v` (relative to that center) lands inside the clear part of the
 * viewport: `clearH` / `clearV` are the tangents of the half-FOVs that part spans. The
 * camera fit is the max of this over every vertex framed.
 * e.g. v {x: 2, y: 0, z: 0}, axis looking down -z (dir {0, 0, 1}, right {1, 0, 0},
 * up {0, 1, 0}), clearH = clearV = 0.5 -> 2 / 0.5 = 4.
 */
export function fitDepth(v, axis, clearH, clearV) {
  const dot = (a) => v.x * a.x + v.y * a.y + v.z * a.z;
  return dot(axis.dir) + Math.max(Math.abs(dot(axis.right)) / clearH, Math.abs(dot(axis.up)) / clearV);
}

/**
 * `meshes` plus both ends of every arrow touching one of them: what a focus lighting
 * its members' pathways (selection.setCircuit with no pinned arrow) must frame, or the
 * far end of a lit pathway falls off screen. Order kept, each mesh once.
 * e.g. [caudate_R] with arrows frontal_R -> caudate_R and caudate_R -> pallidum_R
 *      -> [caudate_R, frontal_R, pallidum_R].
 */
export function withPathwayEnds(meshes, arrows) {
  const out = new Set(meshes);
  const members = new Set(meshes);
  for (const a of arrows) {
    if (members.has(a.fromMesh) || members.has(a.toMesh)) {
      if (a.fromMesh) out.add(a.fromMesh);
      if (a.toMesh) out.add(a.toMesh);
    }
  }
  return [...out];
}
