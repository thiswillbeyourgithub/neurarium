# 3.190.0 (2026-12-02)

## Added
- AI assistants and agents now find the Markdown version of the site far more easily: the pages announce it in their HTTP headers, in a hidden note at the top of the page, in structured data, in the sitemap and in robots.txt; a request asking for Markdown (or coming from a known AI agent or a command-line tool) gets it directly, common guesses such as /.well-known/llms.txt or /index.html.md lead to it, and an unknown address answers with a pointer to it (0c332d7b, 4f9283b2)
  fr: Les assistants et agents d'IA trouvent désormais bien plus facilement la version Markdown du site : les pages l'annoncent dans leurs en-têtes HTTP, dans une note cachée en haut de page, dans les données structurées, dans le plan du site et dans robots.txt ; une requête qui demande du Markdown (ou qui vient d'un agent d'IA connu ou d'un outil en ligne de commande) le reçoit directement, les adresses devinées comme /.well-known/llms.txt ou /index.html.md y mènent, et une adresse inconnue répond en l'indiquant
- An /api/target/ address naming a receptor now leads to that receptor's page, matching the viewer's shared links (0c332d7b)
  fr: Une adresse /api/target/ qui nomme un récepteur mène désormais à la page de ce récepteur, comme les liens partagés du visualiseur
