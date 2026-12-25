# 3.208.13 (2026-12-25)

## Fixed

- Metabolite data: 2-oxoquazepam's PDSP assay row 9376 is no longer mis-attributed to a nicotinic target (nachr_a7); it backs a gaba_a affinity claim (Ki median 205 nM, human cloned, Pritchett 1989) (1309d57)
  fr: Données métabolites : la ligne d'essai PDSP 9376 de la 2-oxoquazépam n'est plus attribuée à tort à une cible nicotinique (nachr_a7) ; elle étaye une affirmation d'affinité gaba_a (Ki médiane 205 nM, clone humain, Pritchett 1989) (1309d57)
- Metabolite data: dextrorphan's 5-HT1B and H1 rows no longer carry a fabricated Ki parsed from a percent-inhibition cell of the Wikipedia table ("54% at 1 uM" / "95% at 1 uM", rat); the claims are kept as affinity-only rows whose note carries the percent figure and whose quote source is shown (1309d57)
  fr: Données métabolites : les lignes 5-HT1B et H1 de la dextrorphan ne portent plus un Ki fabriqué à partir d'une cellule de pourcentage d'inhibition du tableau Wikipédia (« 54 % à 1 uM » / « 95 % à 1 uM », rat) ; les affirmations sont conservées en lignes d'affinité seule dont la note porte le pourcentage et dont la source citée est affichée (1309d57)

## Improved

- Metabolite bindings applier: a binding its inputs (worklist + judged file) no longer derive is kept and named in a warning instead of being silently deleted, and hand-authored bindings are recorded in the judged file so they stay derivable (eslicarbazepine nav blocker); judged picks may carry a note instead of an action; dopamine D1/D4 Ki medians refresh from the complete PDSP assay pool (D1 2340 to 3320 nM, D4 318.1 to 180 nM) (1309d57)
  fr: Appliqueur des liaisons de métabolites : une liaison que ses entrées (liste de travail + fichier jugé) ne dérivent plus est conservée et nommée dans un avertissement au lieu d'être silencieusement supprimée, et les liaisons saisies à la main sont enregistrées dans le fichier jugé pour rester dérivables (blocage nav de l'eslicarbazépine) ; un choix jugé peut porter une note au lieu d'une action ; les Ki médians D1/D4 de la dopamine sont rafraîchis depuis l'ensemble complet des essais PDSP (D1 2340 vers 3320 nM, D4 318,1 vers 180 nM) (1309d57)
