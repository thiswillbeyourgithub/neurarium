# 3.194.0 (2026-12-04)

## Added

- Taper planner: every French product of every release is listed as a checkbox, all ticked by default; untick one (out of stock, not tolerated) and the plan is recomputed without it, and the choice is kept in the link. Immediate and extended release products may now share one intake, each absorbing at its own time to peak (bbff9467)
  fr: Planificateur de sevrage : chaque produit français de chaque forme est listé avec une case à cocher, toutes cochées par défaut ; décochez-en un (rupture de stock, mal toléré) et le plan est recalculé sans lui, et le choix est gardé dans le lien. Les formes à libération immédiate et prolongée peuvent maintenant partager une prise, chacune absorbée à son propre délai jusqu'au pic (bbff9467)
- Taper planner: a notice above the form says the page is purely a thought experiment so far, not a recommendation (91091314)
  fr: Planificateur de sevrage : un avertissement au-dessus du formulaire précise que la page n'est pour l'instant qu'une expérience de pensée, pas une recommandation (91091314)

## Improved

- Taper planner: consecutive steps that take the same doses are merged into one longer step (3009f291)
  fr: Planificateur de sevrage : les paliers consécutifs qui prennent les mêmes doses sont fusionnés en un seul palier plus long (3009f291)

## Fixed

- Taper planner: the nonlinear kinetics warning now uses the same test as the drug panel, so it fires for every drug the panel flags (e15523bd)
  fr: Planificateur de sevrage : l'avertissement de cinétique non linéaire utilise maintenant le même test que le panneau du médicament, et s'affiche donc pour chaque médicament que le panneau signale (e15523bd)
