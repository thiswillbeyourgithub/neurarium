# 3.208.0 (2026-12-15)

## Added

- DrugsMap: a "Kinetics" input (beta) places drugs by half-life, time to peak, oral bioavailability, lipophilicity, polar surface area and brain entry instead of (or alongside) their binding profile. It is the axis benzodiazepines actually differ on, their receptor profiles being nearly identical, and it puts on the map the drugs that have no measured Ki at all (ee418f12, c8d0988d)
  fr: DrugsMap : une entrée « Cinétique » (bêta) place les substances selon leur demi-vie, leur délai du pic, leur biodisponibilité orale, leur lipophilie, leur surface polaire et leur passage cérébral, au lieu de (ou en plus de) leur profil de liaison. C'est l'axe sur lequel les benzodiazépines diffèrent réellement, leurs profils de récepteurs étant presque identiques, et il fait apparaître sur la carte les substances sans aucun Ki mesuré (ee418f12, c8d0988d)

## Improved

- DrugsMap: the Normalize switch now greys out per mode, so a view that normalization cannot touch says so on the mode itself rather than on the whole switch (ee418f12)
  fr: DrugsMap : l'interrupteur Normaliser se grise maintenant mode par mode, donc une vue que la normalisation ne peut pas modifier le dit sur le mode lui-même plutôt que sur l'interrupteur entier (ee418f12)
