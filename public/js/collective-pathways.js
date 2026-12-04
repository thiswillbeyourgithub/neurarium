// Structure collectives: split the pathways touching a set of structures into those
// entering it, leaving it and running inside it. Derived at runtime, never stored, so a
// new projection shows on every collective it touches with no data edit. No DOM, no
// three.js, so it is unit-tested (tools/tests/collective_pathways.test.mjs).

/**
 * @param {object[]} projections  every (mirrored) projection, `{from, to, bidirectional}`
 * @param {string[]} members  the collective's sided structure ids
 * @returns {{incoming: object[], outgoing: object[], internal: object[]}}  a
 *   bidirectional pathway crossing the boundary goes both ways, so it is in both lists
 */
export function partitionPathways(projections, members) {
  const inside = new Set(members);
  const incoming = [];
  const outgoing = [];
  const internal = [];
  for (const p of projections) {
    const from = inside.has(p.from);
    const to = inside.has(p.to);
    if (from && to) internal.push(p);
    else if (from || to) {
      if (to || p.bidirectional) incoming.push(p);
      if (from || p.bidirectional) outgoing.push(p);
    }
  }
  return { incoming, outgoing, internal };
}
