# 3.199.4 (2026-12-05)

## Fixed
- Durations written as "between 1.5 and 3 hours", "entre 2 et 4 heures" or "23–45-hour" are now read as ranges, a decimal comma ("1,5") keeps its integer part, and a "6.5 ± 1.5 h" spread is one value, never a range; a test checks every figure is written in its sentence (6d3f38d8, 02997b0a)
  fr: Les durées écrites « between 1.5 and 3 hours », « entre 2 et 4 heures » ou « 23–45-hour » sont désormais lues comme des intervalles, une virgule décimale (« 1,5 ») garde sa partie entière, et un écart « 6,5 ± 1,5 h » est une seule valeur, jamais un intervalle ; un test vérifie que chaque chiffre est écrit dans sa phrase (6d3f38d8, 02997b0a)
- The half-lives of mescaline (2.6 to 5.3 h) and vigabatrin (5 to 8 h) now match their quotes, and a test checks every stored duration against the sentence it cites (99283351)
  fr: Les demi-vies de la mescaline (2,6 à 5,3 h) et du vigabatrin (5 à 8 h) correspondent désormais à leurs citations, et un test vérifie chaque durée enregistrée contre la phrase qu'elle cite (99283351)

## Data
- New time to peak for MDMA (1.5 to 3 h) and hydromorphone (30 to 60 min), new half-life for cannabinol (32 h) and desflurane (8 min) (941a6bec, 34a600b0, 99283351)
  fr: Nouveau délai du pic pour la MDMA (1,5 à 3 h) et l'hydromorphone (30 à 60 min), nouvelle demi-vie pour le cannabinol (32 h) et le desflurane (8 min) (941a6bec, 34a600b0, 99283351)

## Improved
- The active-metabolite binding scan now covers nortropatepine, and the seizure-threshold worklist is checked to rebuild identically (896d75fb, f588bffe)
  fr: La recherche des liaisons des métabolites actifs couvre désormais la nortropatépine, et la liste de travail du seuil épileptogène est vérifiée pour se reconstruire à l'identique (896d75fb, f588bffe)
