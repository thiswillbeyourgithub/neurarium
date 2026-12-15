# 3.207.0 (2026-12-15)

## Added

- Drug panels: a "Diazepam-equivalent dose" section under Prescribing says what a published table puts level with a dose of diazepam ("0.25 mg = 5 mg diazepam", "20x diazepam per mg"), with the route when it is not oral (9988d235, cead3562)
  fr: Fiches médicament : une section « Dose équivalente au diazépam » dans Prescription indique la dose qu'une table publiée met au niveau d'une dose de diazépam (« 0.25 mg = 5 mg de diazépam », « 20x le diazépam par mg »), avec la voie d'administration quand elle n'est pas orale (9988d235, cead3562)

## Data

- 35 new sourced nodes over 25 benzodiazepines and z-drugs, read off two open-access equivalence tables (Cloos 2021, Horowitz 2026): each keeps its own reference dose, 10 or 5 mg, so a row says what its table says, and the comparable ratio is computed rather than stored (7405d415, cead3562)
  fr: 35 nouveaux nœuds sourcés sur 25 benzodiazépines et apparentés, lus dans deux tables d'équivalence en accès libre (Cloos 2021, Horowitz 2026) : chacune garde sa propre dose de référence, 10 ou 5 mg, donc une ligne dit ce que dit sa table, et le rapport comparable est calculé plutôt que stocké (7405d415, cead3562)

## Improved

- Administration routes (oral, intravenous, ...) now come from one shared vocabulary, so bioavailability and the new equivalence rows name and translate them the same way (a82deb27, 9988d235)
  fr: Les voies d'administration (orale, intraveineuse, ...) viennent maintenant d'un vocabulaire partagé : la biodisponibilité et les nouvelles lignes d'équivalence les nomment et les traduisent de la même façon (a82deb27, 9988d235)
