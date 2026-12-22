# 3.208.7 (2026-12-20)

## Data

- Drug data: 48 new elimination half-lives from LLM-judged extraction (amnesic subagent as first judge, mistral-5-flash as second), each quote verified on its page and confirmed by the second model: baclofen 3-4 h (BDPM), codeine 3 h (BDPM), morphine 2 h (DailyMed), phenytoin 22 h (DailyMed), hydromorphone 2.3 h (DailyMed), promethazine 10-15 h (BDPM), granisetron 9 h (BDPM), and 41 more across Wikipedia, BDPM, DailyMed and held-paper sources (e9382bb2, 932815ac)
  fr: Données médicaments : 48 nouvelles demi-vies d'élimination issues d'une extraction jugée par LLM (sous-agent amnésique comme premier juge, mistral-5-flash comme second), chaque citation vérifiée sur sa page et confirmée par le second modèle : baclofène 3-4 h (BDPM), codéine 3 h (BDPM), morphine 2 h (DailyMed), phénytoïne 22 h (DailyMed), hydromorphone 2,3 h (DailyMed), prométhazine 10-15 h (BDPM), granisétron 9 h (BDPM), et 41 autres depuis Wikipédia, BDPM, DailyMed et des articles détenus

## Fixed

- Duration applier (apply_tmax.py, shared by apply_half_life.py): null entries in judged files (explicit rejections) are now skipped silently instead of crashing with AttributeError (e9382bb2)
  fr: Appliqueur de durées (apply_tmax.py, partagé par apply_half_life.py) : les entrées null dans les fichiers jugés (rejets explicites) sont désormais ignorées silencieusement au lieu de provoquer une AttributeError
