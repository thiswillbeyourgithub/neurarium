# 3.204.1 (2026-12-07)

## Data
- Zuclopenthixol now has measured affinities: a Ki of 3.1 nM at D2 and 480 nM at D1. The PDSP database files it under its chemical name cis-clopenthixol, which the join had missed (ae990a17)
  fr: Le zuclopenthixol a désormais des affinités mesurées : un Ki de 3,1 nM au récepteur D2 et de 480 nM au D1. La base PDSP le range sous son nom chimique cis-clopenthixol, que la jointure ne reconnaissait pas

## Fixed
- 28 drugs (among them fluoxetine, paroxetine, cariprazine, morphine and methylphenidate) no longer claim that a meal has no effect on them. Each was backed only by an instruction such as "may be taken with or without food", which says how to take the drug, not what food does to its absorption. Drugs with a measured finding keep it, for example pramipexole ("AUC unaltered") and tapentadol ("differences not clinically significant") (87edaa46)
  fr: 28 médicaments (dont la fluoxétine, la paroxétine, la cariprazine, la morphine et le méthylphénidate) n'affirment plus qu'un repas est sans effet sur eux. Chacun ne reposait que sur une consigne du type « peut être pris au cours ou en dehors des repas », qui dit comment prendre le médicament et non ce que l'alimentation change à son absorption. Les médicaments appuyés par une mesure la conservent, par exemple le pramipexole (« ASC inchangée ») et le tapentadol (« différences non cliniquement significatives »)
