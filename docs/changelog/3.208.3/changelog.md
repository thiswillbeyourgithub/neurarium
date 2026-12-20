# 3.208.3 (2026-12-20)

## Improved

- Sourcing: `mistral-5-flash` is now a registered judge model (`SOURCING_LLMS`, ranked just below sonnet), so quotes picked and judged by Mistral Vibe carry an honest stamp; the judging rule is now sonnet/opus/mistral-5-flash, never haiku (79a490d)
  fr: Sourcing : `mistral-5-flash` est désormais un modèle juge enregistré (`SOURCING_LLMS`, classé juste sous sonnet), si bien que les citations choisies et jugées par Mistral Vibe portent un tampon honnête ; la règle de jugement est désormais sonnet/opus/mistral-5-flash, jamais haiku
- Fixed doc-drift guards and the llms.txt link that still pointed at the renamed CLAUDE.md (now AGENTS.md) (79a490d)
  fr: Correction des gardes-fous de dérive documentaire et du lien llms.txt qui pointaient encore vers l'ancien CLAUDE.md (désormais AGENTS.md)

## Fixed

- Drug data: removed the metopimazine (2 h) and periciazine (12 h) half-life entries added in 3.208.1: their quotes ("approximately two hours", "12 h") are not readable by the shared duration parser, so the stored-duration guard failed; both return to the gap list for the judged pipeline (BDPM wins for metopimazine) (79a490d)
  fr: Données médicaments : retrait des demi-vies de la métopimazine (2 h) et de la périciazine (12 h) ajoutées en 3.208.1 : leurs citations (« approximately two hours », « 12 h ») ne sont pas lisibles par le parseur de durées partagé, si bien que la garde des durées stockées échouait ; les deux retournent à la liste des manques pour le pipeline jugé (BDPM l'emporte pour la métopimazine)
