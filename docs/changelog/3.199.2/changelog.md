# 3.199.2 (2026-12-05)

## Data

- Pharmacokinetic studies from Europe PMC fill gaps left by the labels and books: time to peak for alimemazine (4.5 h), nefopam (1.6 h), tianeptine (0.9 h) and indalpine (2.1 h), indalpine's half-life (10.4 h), metopimazine's oral bioavailability (22%), carpipramine's excretion in urine and faeces, and the 3% of indalpine excreted unchanged in urine (af9d9760, 01cffd11, 680bf1db, e03e9a64, 6be1e391)
  fr: Des études de pharmacocinétique d'Europe PMC comblent des lacunes laissées par les notices et les livres : temps jusqu'au pic pour l'alimémazine (4,5 h), le néfopam (1,6 h), la tianeptine (0,9 h) et l'indalpine (2,1 h), demi-vie de l'indalpine (10,4 h), biodisponibilité orale de la métopimazine (22 %), excrétion de la carpipramine dans les urines et les fèces, et les 3 % d'indalpine excrétés sous forme inchangée dans les urines (af9d9760, 01cffd11, 680bf1db, e03e9a64, 6be1e391)

## Improved

- The half-life, time-to-peak, excretion and bioavailability scans now also read hand-routed Europe PMC studies, with a parser for an abstract's terse figures ("0.94 +/- 0.47 h" is 0.94 h, never a range) (e5b2e8d4, 86c73a86)
  fr: Les recherches de demi-vie, de temps jusqu'au pic, d'excrétion et de biodisponibilité lisent aussi des études Europe PMC choisies à la main, avec un lecteur adapté aux chiffres concis d'un résumé (« 0.94 +/- 0.47 h » vaut 0,94 h, jamais un intervalle) (e5b2e8d4, 86c73a86)
