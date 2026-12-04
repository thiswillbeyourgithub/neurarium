# 3.193.0 (2026-12-04)

## Added

- New beta page, the taper planner (linked from the Drugs section): pick a drug and your current dose, and it proposes a stepwise withdrawal that lowers brain target occupancy in even steps (hyperbolic dose cuts), from the measured PET occupancy where one is sourced, else from an occupancy you assume, else as a relative taper (932cdd02, 9b312a7b, c6aecf7f, 200390d8, 32f220e4, 1564a68d, 1b3839c6, d2bad1da)
  fr: Nouvelle page bêta, le planificateur de sevrage (accessible depuis la section Médicaments) : choisissez un médicament et votre dose actuelle, il propose une diminution par paliers qui fait baisser l'occupation de la cible cérébrale par pas réguliers (réductions de dose hyperboliques), à partir de l'occupation mesurée en TEP quand elle est sourcée, sinon d'une occupation que vous supposez, sinon en décroissance relative (932cdd02, 9b312a7b, c6aecf7f, 200390d8, 32f220e4, 1564a68d, 1b3839c6, d2bad1da)
- Each step says which French product to take, how much and at what time, within the hours you allow and over the length you choose: plain tablets may be cut in 2 or 4 with a pill cutter, capsules and extended-release forms are never cut beyond their label, and the timing does the fine tuning when the dose cannot (932cdd02, 9b312a7b, 1564a68d)
  fr: Chaque palier indique quel produit français prendre, combien et à quelle heure, dans les heures que vous autorisez et sur la durée choisie : les comprimés simples peuvent être coupés en 2 ou 4 avec un coupe-comprimé, les gélules et formes à libération prolongée ne sont jamais coupées au-delà de leur notice, et l'horaire affine ce que la dose ne peut pas (932cdd02, 9b312a7b, 1564a68d)
- The page plots the modeled drug level and occupancy over the whole taper, counts how many of each product to prescribe, and lists its caveats (enzyme variability not modeled, linear kinetics assumed, not medical advice); the whole plan lives in the link, so it can be shared (32f220e4, 1564a68d, 78838162)
  fr: La page trace le niveau modélisé du médicament et l'occupation sur toute la décroissance, compte combien de chaque produit prescrire et liste ses réserves (variabilité enzymatique non modélisée, cinétique supposée linéaire, pas un avis médical) ; tout le plan tient dans le lien, qui peut donc être partagé (32f220e4, 1564a68d, 78838162)

## Fixed

- The planner prefers one product per intake (19 drops rather than a quarter tablet plus 13 drops) and never writes an every-day pattern as a repeating multi-day one (7176407b, 3ed2eec8, 8256a09b)
  fr: Le planificateur privilégie un seul produit par prise (19 gouttes plutôt qu'un quart de comprimé et 13 gouttes) et n'écrit jamais un schéma quotidien comme un cycle de plusieurs jours (7176407b, 3ed2eec8, 8256a09b)
