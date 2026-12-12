#!/usr/bin/env python
"""Tiny static dev server that forbids the browser from caching responses.

Why this exists: neurarium is a no-build static site whose JavaScript is loaded
as ES modules (``<script type="module">`` + relative ``import``s). The stock
``python -m http.server`` sends no ``Cache-Control`` header, so the browser falls
back to *heuristic* caching and may serve a stale module (say an old
``js/labels.js``) next to a freshly fetched one. A mismatched pair like that
crashes in confusing ways, e.g. a new ``main.js`` calling
``createLabels(meshes, arrows, parentEl)`` against an old two-argument
``createLabels(meshes, parentEl)`` throws ``parentEl.appendChild is not a
function`` (the ``arrows`` array lands in the ``parentEl`` slot). A normal reload
does not reliably fix it because only some files get revalidated.

Serving every response with ``Cache-Control: no-store`` makes the browser refetch
each module on every load, so a plain reload always runs the code currently on
disk. Use this instead of ``python -m http.server`` while developing.

It serves the short page addresses (``/taper``, ``/drugs-map``, see ``CLEAN_PAGES``) as
prod does. It also serves ``/derived/effects.json``, the viewer's effect index, which is never
committed nor under ``public/``: rebuilt from ``<root>/data`` by
``render_api.write_effects`` (the same writer the Docker image runs at build time)
whenever a file under ``<root>/data`` changed since the last build, so a fresh
``generate_data.py`` run shows up on reload. The writer renames a finished file into
place, so a concurrent request never reads a half-written one. Any other ``/derived/``
path answers 404.

It also sends the security headers of the prod Caddyfile's top-level ``header { }``
block (the CSP above all), read from ``docker/Caddyfile`` at startup, so a script or
style the CSP would block in prod is blocked here too instead of surfacing after a
deploy. ``{$VAR:default}`` placeholders take their default (no analytics origin
locally) and removals such as ``-Server`` are skipped.

Stdlib-only on purpose (like ``generate_data.py``): it must run with a bare
``python`` interpreter and no third-party packages.

Usage
-----
    python tools/serve.py                 # serve public/ on http://localhost:8000/
    python tools/serve.py --port 9000     # different port
    python tools/serve.py --root .        # serve a different directory
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render_api  # noqa: E402 (write_effects: the build-time effect index)

DERIVED = "/derived/"
EFFECTS = "effects.json"
# The pages served at a short address without their `.html`, as the prod Caddyfile's
# `rewrite /<page> /<page>.html` lines do (tools/tests/test_serve.py holds the two in step).
CLEAN_PAGES = ("drugs-map", "taper")
CADDYFILE = Path(__file__).resolve().parent.parent / "docker" / "Caddyfile"
# The site block's own `header { ... }` (one tab deep), its `Name value` or
# `Name "value"` lines, and the `{$VAR:default}` env placeholders inside a value.
HEADER_BLOCK = re.compile(r"^\theader\s*\{\n(.*?)^\t\}", re.M | re.S)
HEADER_LINE = re.compile(r'^\s*([A-Za-z][A-Za-z-]*)\s+(?:"([^"]*)"|(\S+))\s*$', re.M)
PLACEHOLDER = re.compile(r"\{\$[A-Z_]+:([^}]*)\}")


def read_headers(caddyfile: Path) -> dict[str, str]:
    """The headers Caddy sets on every response, for dev parity.

    Returns ``{name: value}`` with placeholders resolved to their defaults and runs of
    whitespace collapsed (an empty default leaves a double space), or ``{}`` when the
    file is unreadable or has no such block, in which case ``main`` says so.
    """
    try:
        text = re.sub(r"(?m)^\s*#.*$", "", caddyfile.read_text(encoding="utf-8"))
    except OSError:
        return {}
    block = HEADER_BLOCK.search(text)
    if not block:
        return {}
    return {name: re.sub(r"\s+", " ", PLACEHOLDER.sub(r"\1", quoted or bare)).strip()
            for name, quoted, bare in HEADER_LINE.findall(block.group(1))}


class NoCacheHandler(SimpleHTTPRequestHandler):
    """A static file handler whose caching mirrors the prod Caddyfile.

    ``end_headers`` is the single choke point every response passes through, so
    setting the caching headers there covers static files, directory listings and
    error pages alike, without having to override each ``do_*`` method.

    Cache-Control is split by path:

    - **/data/\\*** (the dataset + shapes): ``no-cache`` -> the browser stores it
      but MUST revalidate before every use, so a stale dataset is never served;
      ``SimpleHTTPRequestHandler`` sends ``Last-Modified`` and answers a matching
      ``If-Modified-Since`` with ``304 Not Modified``, so an unchanged file is not
      re-downloaded. Keeps dev honest about freshness while staying cheap.
    - **everything else** (the ES modules etc.): ``no-store`` -> always refetched,
      so a plain reload never runs a stale module next to a fresh one (see the
      module docstring above).

    Deliberately STRICTER than prod, which sends ``no-cache`` everywhere (see
    docker/Caddyfile): in dev the files under the editor change constantly and a
    round trip costs nothing, so paying for a guaranteed-current module beats
    debugging a revalidation subtlety.
    """

    # Python's mimetypes does not know `.jsonl` any more than Go's table does, so
    # pin it here too, matching the prod Caddyfile (see its @jsonl matcher for why
    # text/plain rather than a JSON type).
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".jsonl": "text/plain; charset=utf-8",
    }

    # Set per server (see main): the prod headers (read_headers) sent on every answer.
    prod_headers: dict[str, str] = {}
    # Set per server (see main): the scratch dir /derived/effects.json is served from.
    derived_dir: Path | None = None
    _derive_lock = threading.Lock()
    _built_from: tuple | None = None    # the data signature effects.json was built from

    @staticmethod
    def _derived_name(path: str) -> str | None:
        clean = path.split("?", 1)[0].split("#", 1)[0]
        return clean[len(DERIVED):] if clean.startswith(DERIVED) else None

    def _effects(self) -> Path:
        """``effects.json``, rebuilt only when a file under ``<root>/data`` changed."""
        data = Path(self.directory) / "data"
        out = self.derived_dir / EFFECTS
        with self._derive_lock:
            sig = tuple(sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size)
                               for p in data.iterdir() if p.is_file()))
            if sig != NoCacheHandler._built_from or not out.exists():
                render_api.write_effects(data, out)
                NoCacheHandler._built_from = sig
        return out

    def send_head(self):
        """404 for any ``/derived/`` path but ``effects.json`` (no listing, no scratch
        file); everything else is the stock handler."""
        name = self._derived_name(self.path)
        if self.derived_dir is not None and name is not None and name != EFFECTS:
            self.send_error(404, "File not found")
            return None
        return super().send_head()

    def translate_path(self, path: str) -> str:
        """``/derived/effects.json`` maps into the scratch dir; every other path is the
        stock lookup under ``--root``."""
        if self.derived_dir is not None and self._derived_name(path) == EFFECTS:
            return str(self._effects())
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.lstrip("/") in CLEAN_PAGES:
            path = f"{clean}.html"
        return super().translate_path(path)

    def end_headers(self) -> None:
        for name, value in self.prod_headers.items():
            self.send_header(name, value)
        if self.path.startswith("/data/"):
            # no-cache: cache but revalidate (304 when unchanged, see class doc).
            self.send_header("Cache-Control", "no-cache")
        else:
            # no-store: never cache; Pragma / Expires cover older heuristics.
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        super().end_headers()


def main() -> None:
    """Parse ``--port`` / ``--root`` and serve until interrupted (Ctrl-C)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--port", type=int, default=8000, help="Port to listen on (default: 8000)."
    )
    parser.add_argument(
        "--root",
        type=Path,
        # Default to the served site (public/); this file lives in tools/.
        default=Path(__file__).resolve().parent.parent / "public",
        help="Directory to serve (default: the public/ site root).",
    )
    args = parser.parse_args()

    # `directory` is bound per-handler so the server can serve any root without
    # chdir'ing the whole process.
    NoCacheHandler.prod_headers = read_headers(CADDYFILE)
    if not NoCacheHandler.prod_headers:
        print(f"warning: no header block read from {CADDYFILE}; serving without the prod CSP.")
    derived = tempfile.TemporaryDirectory(prefix="neurarium-derived-")
    NoCacheHandler.derived_dir = Path(derived.name)
    handler = partial(NoCacheHandler, directory=str(args.root))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(
        f"Serving {args.root} at http://localhost:{args.port}/ "
        "with caching disabled (Ctrl-C to stop)."
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        server.server_close()
        derived.cleanup()


if __name__ == "__main__":
    main()
