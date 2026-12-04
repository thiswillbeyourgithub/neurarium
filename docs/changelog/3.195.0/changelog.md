# 3.195.0 (2026-12-04)

## Added

- Structure collectives: textbook names for groups of structures (striatum, ventral striatum, basal ganglia, brainstem, ...) are searchable, listed atop Brain structures, light their members and open a panel listing the pathways entering, leaving and inside the group (e6c24e83, 65ac1615, 49ebc673, d60c7d94)
  fr: Ensembles de structures : les noms que les manuels donnent à un groupe de structures (striatum, striatum ventral, noyaux gris centraux, tronc cérébral, ...) se recherchent, sont listés en tête des Structures, allument leurs membres et ouvrent un panneau listant les voies entrantes, sortantes et internes (e6c24e83, 65ac1615, 49ebc673, d60c7d94)
- A Tools section (beta), last in the panel, gathers the taper planner, the simulation and the drugs map; the beta lists (Effects, Functional areas, Networks) now sit together just before it (05c890d2)
  fr: Une section Outils (bêta), en dernier dans le panneau, regroupe le planificateur de sevrage, la simulation et la carte des substances ; les listes en bêta (Effets, Aires fonctionnelles, Réseaux) sont maintenant regroupées juste avant (05c890d2)
- Taper planner: the plots zoom (mouse wheel, pinch, drag to pan, double-click or double-tap to reset) and a day-by-day view shows one midnight-to-midnight day at a time, stepped with the arrows, a swipe or the day field; both are kept in the link (af26c112)
  fr: Planificateur de sevrage : les courbes se zooment (molette, pincement, glisser pour se déplacer, double-clic ou double-tap pour revenir) et une vue jour par jour montre une journée de minuit à minuit à la fois, parcourue avec les flèches, un glissement ou le champ du jour ; les deux sont gardés dans le lien (af26c112)

## Improved

- Opening a panel section collapses the 3D controls and glides the section's header to the top, and the open header stays pinned while its list scrolls, so it can always be closed (05c890d2)
  fr: Ouvrir une section du panneau replie les contrôles 3D et fait glisser son en-tête en haut, et l'en-tête ouvert reste épinglé pendant le défilement de sa liste, pour pouvoir toujours la refermer (05c890d2)
- Taper planner: the drug is picked by typing its name, with suggestions as in the simulation (d29d27c3)
  fr: Planificateur de sevrage : la substance se choisit en tapant son nom, avec des suggestions comme dans la simulation (d29d27c3)
- The taper planner and the drugs map have clean addresses, /taper and /drugs-map (434328a5)
  fr: Le planificateur de sevrage et la carte des substances ont des adresses propres, /taper et /drugs-map (434328a5)

## Fixed

- Taper planner: two products of the same strength (a plain and a scored tablet) shared one checkbox state, so unticking one also dropped the other while it still showed ticked (8d479737)
  fr: Planificateur de sevrage : deux produits du même dosage (un comprimé simple et un comprimé sécable) partageaient l'état de leur case, si bien que décocher l'un retirait aussi l'autre alors qu'il restait affiché coché (8d479737)
- Taper planner: the form fields line up on one grid, their labels, inputs and hints level across each row (b580de76)
  fr: Planificateur de sevrage : les champs du formulaire s'alignent sur une même grille, libellés, champs et aides à la même hauteur sur chaque ligne (b580de76)
