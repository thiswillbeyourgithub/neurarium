// The Food view (BETA): every drug a food or drink touches, one group per effect
// (e.g. "Grapefruit juice": raises its levels / avoid), each row the drug's own node.

const { t } = window.__I18N__;

/**
 * Populate the panel for one *food* (the Foods section, BETA, js/data/foods.js): its
 * effects in vocabulary order, each listing the drugs whose stored
 * drug_food_interactions node carries it, A->Z, with that node's own pill. The index is
 * the drugs' nodes turned around, never stored per food, as the caption says.
 */
export function showFood(P, food) {
  const { betaSection, body, clearBody, el, finishBody, linkName, nodePill, onDrugPick } = P;
  clearBody("food");
  body.appendChild(el("h2", "info-title", food.label));
  const kind = el("div", "info-group", t("food.heading"));
  kind.appendChild(el("span", "beta-tag", t("sim.beta")));
  body.appendChild(kind);
  body.appendChild(el("p", "legend-caption", t("food.hint")));

  const drugs = betaSection("foodDrugs", "food.drugs", "drug.foodCaveat",
    { grouped: true, subKey: "food.drugsSub" });
  for (const { label, rows } of food.effects) {
    const ul = drugs.group(label, "drug-cat");
    for (const { drug, node } of rows) {
      const li = el("li", "eff-row");
      li.appendChild(linkName(drug.displayName, () => onDrugPick(drug)));
      li.appendChild(nodePill(node));
      ul.appendChild(li);
    }
  }
  drugs.close();
  finishBody();
}
