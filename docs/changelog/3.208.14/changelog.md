# 3.208.14 (2026-12-27)

## Fixed

- Prodrug applier: a null judgment in prodrug_judged.json (valpromide, meprobamate, written explicitly by the French-drugs judging round) crashed apply() with an AttributeError before anything was written; a non-dict entry is now reported as "judged no prodrug claim" and skipped (8c0cd2bb)
  fr: Appliqueur de prodrogue : un jugement nul dans prodrug_judged.json (valpromide, méprobamate, écrit explicitement lors de la ronde de jugement des médicaments français) faisait planter apply() avec une AttributeError avant toute écriture ; une entrée non-dict est maintenant signalée comme « jugé sans affirmation de prodrogue » et ignorée (8c0cd2bb)
- CYP sources applier: re-running it on the committed caches re-attributed 594 judgments to the --llm CLI value (default opus) although mistral-5-flash had judged them; a re-derived row now keeps its quote's existing stamp and --llm only marks quotes the caches do not cite yet (ac9d176c)
  fr: Appliqueur des sources CYP : le relancer sur les caches commités réattribuait 594 jugements à la valeur --llm de la ligne de commande (opus par défaut) alors que mistral-5-flash les avait jugés ; une ligne re-dérivée conserve désormais le tampon de sa citation et --llm ne marque que les citations absentes des caches (ac9d176c)
- GtoPdb Ki applier: a no-op re-run rewrote 48 drug records because strip/rebuild moved every binding key to the end of its dict; the binding's key order is now captured on entry and restored after the merge (e1a4a892)
  fr: Appliqueur des Ki GtoPdb : une relance sans changement réécrivait 48 fiches de médicaments car le strip/rebuild déplaçait chaque clé de liaison en fin de dictionnaire ; l'ordre des clés est maintenant capturé à l'entrée et restauré après la fusion (e1a4a892)

## Data

- Tramadol: the delta agonist binding added by the French RCP binding-gaps pass gains its measured affinity, GtoPdb's pKi 8.03 (9.33 nM, human OPRD1, PMID 19027293); PDSP has no tramadol delta assay, so GtoPdb is the corpus of record (81828650)
  fr: Tramadol : la liaison agoniste delta ajoutée par la passe de comblement des liaisons du RCP français gagne son affinité mesurée, le pKi 8,03 de GtoPdb (9,33 nM, OPRD1 humain, PMID 19027293) ; PDSP n'a pas d'essai delta du tramadol, GtoPdb fait donc foi (81828650)
- Palonosetron: the oral Tmax (4-5 h, AKYNZEO capsules) withdrawn by the formulation placement pass is restored at molecule level, and the same label's IV sentence (peak at the end of the 30-minute infusion) is quoted as a denying source, so the panel shows the orange contradicted flag with both quotes instead of hiding the route discrepancy; both quotes freshly judged by amnesic mistral-5-flash reads (56bb85e0)
  fr: Palonosétron : le Tmax oral (4-5 h, gélules AKYNZEO) retiré par la passe de placement des formulations est restauré au niveau de la molécule, et la phrase IV du même étiquetage (pic en fin de perfusion de 30 minutes) est citée comme source déniante : le panneau affiche le drapeau orange « contredit » avec les deux citations au lieu de masquer la divergence de voie ; les deux citations ont été jugées à nouveau par des lectures amnésiques de mistral-5-flash (56bb85e0)
