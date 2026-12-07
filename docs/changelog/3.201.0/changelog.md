# 3.201.0 (2026-12-07)

## Added
- Food interactions (beta): each drug panel gains a "Food interactions" section after Bioavailability, listing what a meal, grapefruit juice, alcohol, St John's wort, tyramine-rich foods and a few others do to the drug, each row quoted from the French label or the pharmacokinetics prose (8fcbce55)
  fr: Interactions alimentaires (bêta) : chaque fiche de médicament gagne une section « Interactions alimentaires » après la biodisponibilité, qui indique ce que font un repas, le jus de pamplemousse, l'alcool, le millepertuis, les aliments riches en tyramine et quelques autres au médicament, chaque ligne citée depuis le RCP français ou la prose de pharmacocinétique
- A new Foods section in the browse list: click a food such as grapefruit juice to see every drug it affects, grouped by effect (8fcbce55)
  fr: Une nouvelle section Aliments dans la liste : cliquez sur un aliment comme le jus de pamplemousse pour voir tous les médicaments qu'il affecte, regroupés par effet

## Data
- 568 food interaction rows over 252 drugs, every quote checked by a second model; 25 of the first 830 picks were dropped, for instance an "avoid alcohol" warning is not taken as proof that alcohol strengthens the drug (36ec69be)
  fr: 568 lignes d'interactions alimentaires sur 252 médicaments, chaque citation vérifiée par un second modèle ; 25 des 830 premiers choix ont été écartés, par exemple un conseil « éviter l'alcool » n'est pas pris comme preuve que l'alcool renforce le médicament

## Fixed
- A sentence already checked for one claim and newly cited for another no longer stops the data build (311849c5)
  fr: Une phrase déjà vérifiée pour une affirmation et nouvellement citée pour une autre n'interrompt plus la génération des données
