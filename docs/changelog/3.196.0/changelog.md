# 3.196.0 (2026-12-05)

## Added

- The 3D controls (Separate, See-through, animation speed, scene toggles, colour mode) now float over the brain: tap the sliders icon in the corner of the brain view to open them. They stay at hand on every panel and work live during an animation, and on a phone they open as a sheet over the panel so the brain stays visible while you move them (8dcbdf75)
  fr: Les contrôles 3D (Séparer, Transparence, vitesse d'animation, options de scène, mode de couleur) flottent désormais au-dessus du cerveau : touchez l'icône de curseurs dans le coin de la vue du cerveau pour les ouvrir. Ils restent accessibles sur tous les panneaux et agissent en direct pendant une animation, et sur téléphone ils s'ouvrent en volet par-dessus le panneau pour que le cerveau reste visible pendant que vous les réglez (8dcbdf75)

## Improved

- The panel header keeps only the cube: tapping it offers a choice between the fullscreen panel (hiding the brain) and collapsing the panel, and the tutorial walks through both menus (8dcbdf75, bc3d4879)
  fr: L'en-tête du panneau ne garde que le cube : le toucher propose de passer le panneau en plein écran (en masquant le cerveau) ou de le replier, et le tutoriel présente ces deux menus (8dcbdf75, bc3d4879)

## Fixed

- Opening a link or a search result (such as the dorsal striatum) could leave the Separate slider at 100% while the brain stayed assembled; slider and brain now always move together (8f490a60)
  fr: Ouvrir un lien ou un résultat de recherche (comme le striatum dorsal) pouvait laisser le curseur Séparer à 100 % alors que le cerveau restait assemblé ; curseur et cerveau bougent désormais toujours ensemble (8f490a60)
- A tutorial step could ring a section or menu that never opened, because the tutorial's guard against stray taps also swallowed its own clicks (bc3d4879)
  fr: Une étape du tutoriel pouvait entourer une section ou un menu resté fermé, car la protection du tutoriel contre les touches involontaires bloquait aussi ses propres clics (bc3d4879)
