# 3.208.15 (2026-12-27)

## Fixed

- Citation walk: a claim that carries no source but is contradicted by a hand-curated denial (an enzyme tier, an enzyme row, a projection sub-claim) never had its denial citations placed, which failed the picked-citation placement test; bullet placement is now unconditional, as the receptor classification walk already did (7ace888b)
  fr: Parcours des citations : une affirmation sans source mais contredite par un déni écrit à la main (un palier d'enzyme, une ligne d'enzyme, une sous-affirmation de projection) ne voyait jamais ses citations de déni placées, ce qui faisait échouer le test de placement des citations choisies ; le placement des puces est désormais inconditionnel, comme le parcours de classification des récepteurs le faisait déjà (7ace888b)
- The 3.208.14 changelog title carried the wrong date (2026-12-25); corrected to 2026-12-27 (70d1ed7f)
  fr: Le titre du changelog 3.208.14 portait une mauvaise date (2026-12-25) ; corrigée en 2026-12-27 (70d1ed7f)

## Data

- Palonosetron: the CYP2D6 substrate tier gains a verified major source, the Wikipedia drugbox line "Metabolism | Liver, 50% (mostly CYP2D6-mediated, CYP3A4 and CYP1A2 also involved)", picked and judged by amnesic mistral-5-flash reads (70d1ed7f)
  fr: Palonosétron : le palier du substrat CYP2D6 gagne une source majeure vérifiée, la ligne du drugbox Wikipedia « Metabolism | Liver, 50% (mostly CYP2D6-mediated, CYP3A4 and CYP1A2 also involved) », choisie et jugée par des lectures amnésiques de mistral-5-flash (70d1ed7f)
- Cenobamate: the FDA XCOPRI label counts oxidation via CYP2E1, CYP2A6 and CYP2B6 among the "primary metabolic pathways" while Wikipedia says the same three enzymes "play smaller roles"; the stored minor tiers are kept and the label sentence is quoted as a contradicting source on all three, so the panel shows the orange contradicted flag with both quotes (70d1ed7f)
  fr: Cénobamate : l'étiquetage FDA de XCOPRI compte l'oxydation par CYP2E1, CYP2A6 et CYP2B6 parmi les « voies métaboliques primaires » alors que Wikipedia dit que ces trois enzymes « jouent des rôles moindres » ; les paliers mineurs stockés sont conservés et la phrase de l'étiquetage est citée comme source contredisant les trois, si bien que le panneau affiche le drapeau orange « contredit » avec les deux citations (70d1ed7f)
