# 3.197.0 (2026-12-05)

## Improved

- Every panel now browses its sections the same way the drug panel does: each section opens and closes with the same slide, its heading stays pinned at the top while you scroll through it, and a one-line summary under each heading says what it holds (11c82d4f, b73b12d6, e4472e01, 88cbd886, af664914, b537ca6e, a80c5c34)
  fr: Tous les panneaux parcourent désormais leurs sections comme le panneau des substances : chaque section s'ouvre et se ferme avec le même glissement, son titre reste épinglé en haut pendant que vous la parcourez, et une ligne sous chaque titre résume ce qu'elle contient (11c82d4f, b73b12d6, e4472e01, 88cbd886, af664914, b537ca6e, a80c5c34)
- Section headings no longer carry a count in brackets, and a section with nothing to show is the same greyed bar in every panel (b73b12d6, e4472e01, 88cbd886, af664914)
  fr: Les titres de section n'affichent plus de compte entre parenthèses, et une section sans contenu est la même barre grisée dans tous les panneaux (b73b12d6, e4472e01, 88cbd886, af664914)

## Added

- Groups inside a section (such as each subtype of a receptor family) are now foldable sections of their own, pinned under their parent heading while you scroll, remembered and carried in the page link (11c82d4f, e4472e01, 49b12114)
  fr: Les groupes à l'intérieur d'une section (comme chaque sous-type d'une famille de récepteurs) sont désormais des sections repliables à part entière, épinglées sous le titre parent pendant le défilement, mémorisées et transmises dans le lien de la page (11c82d4f, e4472e01, 49b12114)
- A link can now point at any section of any panel (adding `sec=` and the section's name), which opens, scrolls to and highlights it (11c82d4f, 49b12114)
  fr: Un lien peut désormais pointer vers n'importe quelle section de n'importe quel panneau (en ajoutant `sec=` et le nom de la section), qui s'ouvre, défile jusqu'à elle et la met en évidence (11c82d4f, 49b12114)
