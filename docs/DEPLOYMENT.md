# Deployment & git hooks

> Reference detail moved out of [`CLAUDE.md`](../CLAUDE.md) to keep that file a terse map. This is the full text for this subsystem.

## Deployment

A hardened Caddy container (`docker/docker-compose.yml`): non-root UID 1000,
`cap_drop: ALL`, `no-new-privileges`, read-only rootfs (writable paths via
`size=`-capped tmpfs), CPU + memory + `pids` limits (all under
`deploy.resources.limits` so `pids` isn't double-defined, which compose rejects),
`mem_swappiness: 0`, rotated `json-file` logging, and a `healthcheck` that fetches `/version.js` with busybox `wget` (so `docker ps` shows `unhealthy` when Caddy runs but serves nothing). Listens `:8359`, published
`127.0.0.1:8359` so a host reverse proxy terminates TLS in front. The image
(`docker/Dockerfile`, built from the repo root as context, allowlisted by `.dockerignore`) is a three-stage build: a `python:3.13-alpine` `api` stage renders the `/api/` Markdown pages from `public/data` (`tools/render_api.py`, baked into the image at `/opt/neurarium/api`, so they refresh only on a rebuild) plus the viewer's effect index (`--effects-out`, at `/opt/neurarium/derived/effects.json`, served as `/derived/effects.json`); a `caddy:2-builder-alpine` stage
`xcaddy build`s a custom binary with the `github.com/mholt/caddy-ratelimit` module
(Caddy has no built-in rate limiting, so `docker compose build` needs network on
the deploy host), dropped into a `caddy:2-alpine` runtime stage that also strips
the binary's `cap_net_bind_service` (else `exec` fails under `no-new-privileges`);
`public/` is bind-mounted read-only at `/srv`. The `Caddyfile` adds a generous
per-client `rate_limit` flood guard keyed on `{client_ip}`, which relies on the
host reverse proxy forwarding `X-Forwarded-For` (trusted via `trusted_proxies`); if
it does not, rate-limit at the front proxy instead. The actual deploy procedure is
in `CLAUDE.local.md`.

## Markdown for LLM agents

The viewer is a JavaScript-drawn canvas, so an agent fetching `https://neurarium.olicorne.org/` reads almost no text. No single convention is honoured by every LLM or harness, so the Markdown twin (`/llms.txt` + the `/api/` pages) is signposted at every layer an agent might look at, each layer independent of the others. `tools/tests/test_agent_discovery.py` guards them (a text check; the Caddy behaviour was probed against a real Caddy 2.11 binary).

- **HTTP headers** (`docker/Caddyfile`, on `/`, `/index.html`, `/drugs-map`, `/drugs-map.html`, `/taper`, `/taper.html`): `Link: </llms.txt>; rel="alternate"; type="text/markdown"` (+ `/api/`) on the viewer, `</drugs-map.md>` / `</taper.md>` first (+ `llms.txt`, `/api/drug/`) on the map and the taper planner, so each page names its own twin first, `X-Llms-Txt: /llms.txt`, `Vary: Accept, User-Agent`.
- **Content negotiation** (`@agent_md`): those shells answer Markdown (`llms.txt`, or the tool's own `drugs-map/README.md` / `taper/README.md`) when the request sends `Accept: text/markdown`, or its User-Agent is a named AI agent (`ChatGPT-User`, `Claude-User`, `PerplexityBot`, ...) or a bare HTTP library (`curl/`, `python-requests/`, `node`, ...). Browsers, search engines and link-preview bots keep the HTML: serving Googlebot different content than a browser would be cloaking. A new agent UA is one more alternative in that regexp.
- **Guessed addresses**: `/.well-known/llms.txt`, `/llms-full.txt`, `/llm.txt`, `/llms.md`, `/index.md`, `/index.html.md` alias to `/llms.txt`; `/drugs-map.md` and `/drugs-map.html.md` to the map's README, `/taper.md` and `/taper.html.md` to the taper planner's. `/api/target/<id>` redirects to `/api/receptor/<id>` when that page exists, since the viewer's `#tabs=target:<id>` names receptors too.
- **404**: any unknown path outside `/api/` answers a short Markdown page pointing at `llms.txt` and `/api/` (`handle_errors`, which drops the main route's headers, hence its own `nosniff`).
- **Inside the HTML** (`public/index.html`, `public/drugs-map.html`, `public/taper.html`; a tool page names its own README first in each): a visually hidden `#agent-note` is the first element of `<body>` (clipped, never `display:none`, so HTML-to-text converters and screen readers keep it) with the absolute URLs and the `#tabs=kind:id` -> `/api/kind/id` mapping; `rel="alternate" type="text/markdown"` links; the `description` / `og:description` / `twitter:description` meta tags end with the `llms.txt` URL (title and description survive every HTML-to-text extractor, even one that drops the note as boilerplate; the cost is that search snippets show it too); a JSON-LD `Dataset` whose `distribution` is the Markdown twin; the links again in `<noscript>`.
- **Credit**: the `llms.txt` summary and every `/api/` page (the `/api/` 404 included) carry the author byline plus `llms_txt.CITE`, asking the agent to name "Neurarium by Olivier Cornelis, a psychiatrist and developer" and link the page when it relays a claim, framed as letting its reader check the quote behind it. The tool READMEs (`public/drugs-map/`, `public/taper/`) state the same credit themselves (`test_llms_txt.ToolReadmeCreditTest`).
- **Search-engine indexing**: the `/api/` pages (and every other `.md`) are typed `text/plain`, `text/markdown` only for a request whose `Accept` asks for it (`@md_plain` / `@md_asked`, `Vary: Accept`), because Google indexes plain text but not `text/markdown` (absent from its indexable file types) and Gemini answers from Google's index. Plain-text links are not followed, so `tools/render_api.py` also writes `/api/sitemap.xml` (every listing and item page, no per-section page), listed in `robots.txt`. After a deploy, `python tools/indexnow.py` pushes every URL of the live sitemaps to IndexNow (Bing, Yandex, Naver, Seznam, Yep; Google does not take part and reads the sitemaps instead); its key is the public `public/<32 hex>.txt` file.
- **Crawler files**: `sitemap.xml` lists `llms.txt`; `robots.txt` names it in a comment and gives person-triggered assistants (`ChatGPT-User`, `Claude-User`, ...) their own group without the `/data/` disallow, since `llms.txt` links to those files and Claude's fetcher honours `robots.txt`.

The absolute URLs in the note, the JSON-LD and the 404 page are more hardcoded spots of the site URL (see the SEO trap in `CLAUDE.md`).

## Git hooks

Shipped under `tools/git-hooks/` (tracked = single source of truth), activated
per-clone once: `git config core.hooksPath tools/git-hooks` (not committed; every
fresh clone runs it). Current:

- `pre-push`: refuses any ref but `main`. On `main` it always runs
  `tools/check_js.py` (under a second, no author-side data, so no prompt and no way
  past it) and aborts on an unbound JS reference; it always runs the JS unit tests
  (`node --test tools/tests/*.test.mjs`, skipped with a message when `node` is missing) and
  aborts on a failure; it likewise always runs
  `tools/check_data.py --only freshness` (committed files only) and aborts when an
  editable online corpus is cited from a download over 12 months old; it always runs
  `tools/tests/test_generated_artifacts_fresh.py` (offline, about two seconds) and aborts when
  any committed generated artifact (`public/data/`, `public/llms.txt`, the README stats blocks,
  the baked-mesh hashes) differs from what its generator writes; then it prompts on the terminal
  (`y/N`, via `/dev/tty`) to run `tools/check_data.py`; a check that reports
  **errors** aborts the push (warnings pass). A non-interactive push skips the prompt.
  `NEURARIUM_DATA_CHECK=y` (or `n`) answers it in advance, with or without a terminal; the local
  deploy script sets it from its own answer when it pushes for you (see `CLAUDE.local.md`).
