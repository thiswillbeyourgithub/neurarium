# 3.208.12 (2026-12-23)

## Fixed

- Drug data: a DailyMed title naming both an oral dosage form and a non-oral release (AKYNZEO's two-product title) is no longer mis-classified as an injection formulation (e506a14)
  fr: Données médicaments : un titre DailyMed nommant à la fois une forme orale et une libération non orale (le titre à deux produits d'AKYNZEO) n'est plus classé à tort comme formulation injectable (e506a14)

## Improved

- Drug data: the formulation placement pass moves 37 Tmax / half-life claims under their formulation and creates 4 formulation nodes (atropine injection, bromazepam IR, carbidopa IR, promethazine IR); two Tmax claims the judges could not support are withdrawn rather than shipped (palonosetron, prazepam) (64984b9)
  fr: Données médicaments : la passe de placement sous formulation déplace 37 affirmations de Tmax / demi-vie sous leur formulation et crée 4 nœuds de formulation (atropine injectable, bromazépam LI, carbidopa LI, prométhazine LI) ; deux affirmations de Tmax que les juges n'ont pas pu étayer sont retirées plutôt que livrées (palonosetron, prazépam) (64984b9)
- Drug data: 94 existing brand names gain their BDPM product source (French market attestation), which places 69 of them under their formulation release (Zypadhera depot, Exelon transdermal, Dicodin LP, Zomigoro ODT, ...); the 37 brand citations moved to their formulation sites are re-judged by mistral-5-flash via amnesic subagents and stamped (e943ef9)
  fr: Données médicaments : 94 noms de marque existants gagnent leur source produit BDPM (attestation du marché français), ce qui place 69 d'entre eux sous leur formulation (Zypadhera dépôt, Exelon transdermique, Dicodin LP, Zomigoro ODT, ...) ; les 37 citations de marque déplacées vers leurs sites de formulation sont re-jugées par mistral-5-flash via des sous-agents amnésiques et tamponnées (e943ef9)
