# 3.199.3 (2026-12-05)

## Fixed

- A sourcing pass run on a few drugs now files them where a full run would, instead of at the end of its worklist, and a test reruns every such pass this way against its committed worklist (ff995d9d, 39aa4f90, 1357bf64)
  fr: Une passe de sourçage lancée sur quelques médicaments les range désormais là où le ferait une passe complète, et non plus à la fin de sa liste de travail, et un test relance ainsi chaque passe de ce type contre sa liste enregistrée (ff995d9d, 39aa4f90, 1357bf64)
- The time-to-peak scan also catches "maximum plasma level", "maximal blood concentration" and "taux plasmatique maximal" sentences, while "maximum dose" stays out; no published value changes (42cf48c8, b873107b)
  fr: La recherche du temps jusqu'au pic repère aussi les phrases « maximum plasma level », « maximal blood concentration » et « taux plasmatique maximal », sans retenir « maximum dose » ; aucune valeur publiée ne change (42cf48c8, b873107b)

## Improved

- The seizure-threshold scan reads Europe PMC abstracts through the reader the other passes share (6326ed59, 993fbe31)
  fr: La recherche sur le seuil épileptogène lit les résumés Europe PMC avec le lecteur commun aux autres passes (6326ed59, 993fbe31)
