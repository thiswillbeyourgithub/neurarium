# 3.189.2 (2026-11-28)

## Fixed
- The quote recheck no longer keeps a flag open once the claim it rejected has already lost that quote, which cleared three stale flags whose citations were already corrected (e8530e9d)
  fr: La revérification des citations ne garde plus un signalement ouvert une fois que l'affirmation rejetée a déjà perdu cette citation, ce qui a levé trois signalements périmés dont les citations étaient déjà corrigées
