// The taper planner's product adapter (BETA): turns a drug's French dose units (node
// kind drug_dose_units, js/data/drug-facts.js) into the `units` js/taper/model.js
// `doseTable` combines, and counts what a whole plan needs to be prescribed. Pure, no
// DOM (tools/tests/taper_units.test.mjs). Built with the help of Claude Code.
//
// THE CUTTING RULE (a planning assumption, stated on the page):
//   - an immediate-release TABLET may be cut in 2 or 4 whatever its label says (the
//     patient is assumed to own a pill cutter): parts 4, which also allows halves;
//   - a capsule is never assumed openable, and an orally disintegrating, gastro-
//     resistant or sublingual form is never cut: parts 1;
//   - an extended-release form keeps only what its own label sources (a scored LP
//     tablet whose RCP says it splits in 2), never more;
//   - a drop is a whole unit (1 drop = its sourced mg).

/** How many equal pieces the planner may cut one unit of `row` into. */
export const CUTTER_PARTS = 4;

export function plannerParts(row) {
  if (row.per === "tablet" && row.release === "ir") return CUTTER_PARTS;
  if (row.release === "xr" && row.per === "tablet") return Math.max(1, row.parts || 1);
  return 1;
}

/** The releases a drug's units come in, first-seen order (`["ir", "xr"]`). */
export function releasesOf(rows) {
  return [...new Set((rows || []).map((r) => r.release))];
}

/**
 * Stable key of one dose-unit row: "tablet:ir:25:2". The label split is part of it, since
 * one strength can come as two rows (a plain and a scored 0.25 mg alprazolam tablet), and
 * a shared key let unticking one silently drop the other.
 */
export const unitKey = (r) => `${r.per}:${r.release}:${Number(r.amount)}:${r.parts || 1}`;

/**
 * The planner units of these releases, in their order: `[{key, label, strength, parts,
 * per, release, row}]`, `label` naming the form and its first product ("25 mg tablet
 * (TERCIAN 25 mg)"). `skip` is a Set of unit keys the visitor unticked.
 * @param {string[]} releases the releases to keep (`["ir", "xr"]`)
 * @param {(row: object) => string} labelOf localized label of a row
 */
export function plannerUnits(rows, releases, labelOf, skip = new Set()) {
  return releases.flatMap((release) => (rows || [])
    .filter((r) => r.release === release && !skip.has(unitKey(r)))
    .map((r) => ({ key: unitKey(r), label: labelOf(r), strength: Number(r.amount),
      parts: plannerParts(r), per: r.per, release, row: r })));
}

/**
 * Units to prescribe for a whole plan. `intakes` `[{mg}]` (every intake of the taper),
 * `pieces(mg)` from `doseTable`. A cut unit's leftover pieces serve later intakes, so
 * each form's total is the summed fraction rounded up: two quarter-tablet intakes need
 * one tablet, not two.
 * Returns `[{label, strength, units, pieces}]`, largest strength first, and the number
 * of intakes no combination could make (`unmade`, 0 when the plan only uses amounts the
 * table holds).
 * >>> prescription([{mg: 6.25}, {mg: 6.25}], pieces).rows  // 25 mg tablet in 4
 * [{label: "25 mg tablet", strength: 25, units: 1, pieces: 2}]
 */
export function prescription(intakes, pieces) {
  const byLabel = new Map();
  let unmade = 0;
  for (const it of intakes || []) {
    if (!(it.mg > 0)) continue;
    const ps = pieces(it.mg);
    if (!ps) { unmade += 1; continue; }
    for (const p of ps) {
      const row = byLabel.get(p.label) || { label: p.label, strength: p.strength, share: 0, pieces: 0 };
      row.share += p.frac * p.count;
      row.pieces += p.count;
      byLabel.set(p.label, row);
    }
  }
  const rows = [...byLabel.values()]
    // 1e-9: 4 quarters summed in floating point must not round up to 2 tablets.
    .map((r) => ({ label: r.label, strength: r.strength, units: Math.ceil(r.share - 1e-9),
      pieces: r.pieces }))
    .sort((a, b) => b.strength - a.strength);
  return { rows, unmade };
}

/**
 * How one intake is made, for the schedule table: "1 × 25 mg tablet + ¼ × 25 mg tablet".
 * `frac` 1 reads as the whole unit, a fraction as ½ / ¼ / ¾.
 */
const FRACTIONS = { 0.25: "¼", 0.5: "½", 0.75: "¾" };
export function describePieces(ps) {
  return (ps || [])
    .slice()
    .sort((a, b) => b.strength * b.frac - a.strength * a.frac)
    .map((p) => `${p.count} × ${p.frac === 1 ? "" : `${FRACTIONS[p.frac] || p.frac} `}${p.label}`)
    .join(" + ");
}
