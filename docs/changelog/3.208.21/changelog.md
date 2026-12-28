# 3.208.21 (2026-12-28)

## Data

- Carpipramine gains ten bindings from the Yonemura 1998 affinity table: nine measured Ki values (D1, D4, 5-HT1A, 5-HT2A, 5-HT3, alpha1, alpha2, H1, sigma1) plus a tentative muscarinic row carrying the Ach ceiling (Ki > 1300 nM), every transcription confirmed by three amnesic vision judges (d47d319f)
  fr: La carpipramine gagne dix liaisons issues de la table d'affinité de Yonemura 1998 : neuf valeurs de Ki mesurées (D1, D4, 5-HT1A, 5-HT2A, 5-HT3, alpha1, alpha2, H1, sigma1) et une ligne muscarinique tentative portant le plafond Ach (Ki > 1300 nM), chaque transcription confirmée par trois juges vision amnésiques (d47d319f)
- Diazepam gains four modelled GABA-A occupancy figures (50 mg -> 66.9%, 24.9 mg -> 50.2%, 12.4 mg -> 33.5%, 5.0 mg -> 16.7%), each marked as monkey data and attested by the paper's Figure 2 caption, which names the baboon study behind the curve (dffad011, cd7901e5)
  fr: Le diazépam gagne quatre chiffres d'occupation GABA-A modélisés (50 mg -> 66,9 %, 24,9 mg -> 50,2 %, 12,4 mg -> 33,5 %, 5 mg -> 16,7 %), chacun marqué comme données de singe et attesté par la légende de la figure 2 de l'article, qui nomme l'étude sur babouins derrière la courbe (dffad011, cd7901e5)
- Nefopam (36% oral) and tianeptine (99% oral) gain absolute-bioavailability sources whose route is read off their page (5983d376)
  fr: La néfopam (36 % par voie orale) et la tianeptine (99 % par voie orale) gagnent des sources de biodisponibilité absolue dont la voie est lue sur leur page (5983d376)

## Added

- An occupancy node can carry a non-human species marker backed by its own attestation citation; the drug panel and the node browser show the species on the row (23d1ab8d, d8912fc9, 16669123, b1d039e8)
  fr: Un noeud d'occupation peut porter un marqueur d'espèce non humaine appuyé par sa propre citation d'attestation ; le panneau du médicament et le navigateur de noeuds affichent l'espèce sur la ligne (23d1ab8d, d8912fc9, 16669123, b1d039e8)
- mistral-large-4 joins the accepted quote judges, ranked between mistral-5-flash and sonnet, giving image-transcribed quotes a vision-capable judge (6d3f7feb)
  fr: mistral-large-4 rejoint les juges de citations acceptés, classé entre mistral-5-flash et sonnet, offrant aux citations transcrites d'images un juge capable de vision (6d3f7feb)

## Improved

- The bioavailability pass offers a route-less F-value line when its page names exactly one extravascular route, and the row states that the route was inferred (5983d376)
  fr: La passe de biodisponibilité propose une ligne de valeur F sans voie quand sa page ne nomme qu'une seule voie extravasculaire, et la ligne indique que la voie a été déduite (5983d376)
- The taper planner never anchors its measured tier on a species-marked occupancy figure, so a modelled primate curve cannot pass for a human measurement (b1d039e8)
  fr: Le planificateur de sevrage n'ancre jamais son palier mesuré sur un chiffre d'occupation marqué d'une espèce, si bien qu'une courbe modélisée sur primates ne peut pas passer pour une mesure humaine (b1d039e8)
- Re-fetching a held paper preserves a hand transcription block instead of silently overwriting it (3a6cf376)
  fr: Ré-extraire un article détenu préserve un bloc de transcription manuelle au lieu de l'écraser silencieusement (3a6cf376)

## Fixed

- The claim walk no longer crashes on an affinity-only binding, and ki-quoted uncertainty bullets are placed at their own sites so a judge sees them (5ed5fd91)
  fr: La marche des citations ne plante plus sur une liaison à affinité seule, et les puces d'incertitude citées du Ki sont placées sur leurs propres sites pour qu'un juge les voie (5ed5fd91)
