# 3.208.18 (2026-12-27)

## Fixed

- Sourcing tooling: the demotion tool now covers the projection caches. A judged rejection can demote a pathway source in projection_sources.json (previously reported unreachable), and the run also prunes the matching pick from projection_judged.json so a rebuilt worklist cannot silently re-apply the demoted source; two asks the cache cannot express (a verdict naming one transmitter / sign facet, a replacement quote for a pick) are refused loudly instead of silently over-removing (dd984f7b)
  fr: Outillage de sourcing : l'outil de rétrogradation couvre désormais les caches de projections. Un rejet jugé peut rétrograder une source de voie dans projection_sources.json (auparavant signalée inatteignable), et la passe élague aussi le choix correspondant dans projection_judged.json afin qu'une liste de travail reconstruite ne réapplique pas silencieusement la source rétrogradée ; deux demandes que le cache ne peut pas exprimer (un verdict nommant une seule facette neurotransmetteur / signe, un quote de remplacement pour un choix) sont refusées bruyamment au lieu de sur-retirer silencieusement (dd984f7b)
