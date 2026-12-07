# 3.205.0 (2026-12-07)

## Improved
- Search engines can now index the text version of every page under /api/, so assistants that answer from a search index (Google's Gemini) can find Neurarium's drug, receptor and region pages. The pages are now served as plain text, a format Google indexes (a client that asks for Markdown still gets Markdown), and a new /api/sitemap.xml lists them all (f41cc69b, 64abd23d, 56d7c352)
  fr: Les moteurs de recherche peuvent désormais indexer la version texte de chaque page sous /api/, si bien que les assistants qui répondent à partir d'un index de recherche (Gemini de Google) trouvent les pages de Neurarium sur les médicaments, les récepteurs et les régions. Ces pages sont maintenant servies en texte brut, un format que Google indexe (un client qui demande du Markdown en reçoit toujours), et un nouveau /api/sitemap.xml les recense toutes
