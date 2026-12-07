// The Foods browse list (BETA): the drug-level effect kinds that group their effects
// (meta drug_effect_kinds `groups`, today only food interactions), turned around so a
// food lists every drug it touches. Derived from the drugs' own nodes, never stored.

/**
 * One entry per group (food) some drug carries a node for, in the vocabulary's order:
 * `{id, label, name (= label, the URL opener's fallback), field, effects: [{effect, label, rows: [{drug, node}]}], drugCount,
 * keywords}`, `effects` in vocabulary order and each effect's rows A->Z by drug.
 * E.g. grapefruit -> {id: "grapefruit", label: "Grapefruit juice", effects:
 * [{effect: "grapefruit_raises", rows: [{drug: <quetiapine>, node}, ...]}, ...]}.
 * @param {object[]} drugs resolved drugs (their `effectNodes`, js/data/drug-facts.js)
 * @param {object[]} drugEffectKinds meta drug_effect_kinds, localized (js/data/vocab.js)
 * @returns {object[]}
 */
export function indexFoods(drugs, drugEffectKinds) {
  const out = [];
  for (const k of drugEffectKinds || []) {
    for (const [id, label] of Object.entries(k.groups || {})) {
      const effects = Object.keys(k.labels)
        .filter((e) => k.effectGroups[e] === id)
        .map((effect) => ({
          effect, label: k.labels[effect],
          rows: drugs.flatMap((drug) => ((drug.effectNodes || {})[k.field] || [])
            .filter((n) => n.effect === effect).map((node) => ({ drug, node })))
            .sort((a, b) => a.drug.displayName.localeCompare(b.drug.displayName)),
        }))
        .filter((e) => e.rows.length);
      if (!effects.length) continue;
      const drugCount = new Set(effects.flatMap((e) => e.rows.map((r) => r.drug.id))).size;
      out.push({ id, label, name: label, field: k.field, effects, drugCount,
        keywords: [id.replace(/_/g, " "), label].join(" ").toLowerCase() });
    }
  }
  return out;
}
