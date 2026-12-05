# 3.199.5 (2026-12-05)

## Improved
- Under the hood: one shared reader and writer for figures (a decimal or thousands comma, ranges like "60-80") replaces the copies the data tools and the viewer panels each carried, with no change to anything shown (b261ecb0, 5304ac2b)
  fr: En coulisses : un seul lecteur et un seul rédacteur de chiffres (virgule décimale ou séparateur de milliers, intervalles comme « 60-80 ») remplacent les copies que les outils de données et les panneaux du visualiseur portaient chacun, sans rien changer à l'affichage (b261ecb0, 5304ac2b)
- Under the hood: the French drug database pages (summaries of product characteristics and dose units) now share one header builder, byte for byte the same pages as before (69d572ec)
  fr: En coulisses : les pages de la base de données publique des médicaments (résumés des caractéristiques du produit et unités de dose) partagent désormais un seul générateur d'en-tête, pages identiques octet pour octet (69d572ec)
