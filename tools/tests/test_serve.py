"""Tests for ``tools/serve.py``'s ``/derived/`` route: effects.json is built once per
data change, renamed into place, and nothing else under ``/derived/`` is served.

Built with the help of Claude Code.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import render_api  # noqa: E402
import serve  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "public" / "data"


class DerivedRouteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name) / "site"
        (root / "data").mkdir(parents=True)
        for p in DATA.iterdir():
            if p.is_file():
                shutil.copy2(p, root / "data" / p.name)
        self.data = root / "data"
        derived = Path(tmp.name) / "derived"
        derived.mkdir()
        self.builds = 0
        real = render_api.write_effects

        def counting(data_dir, path):
            self.builds += 1
            return real(data_dir, path)
        render_api.write_effects = counting
        self.addCleanup(setattr, render_api, "write_effects", real)
        serve.NoCacheHandler.derived_dir = derived
        serve.NoCacheHandler._built_from = None
        self.addCleanup(setattr, serve.NoCacheHandler, "derived_dir", None)
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(serve.NoCacheHandler, directory=str(root)))
        serve.NoCacheHandler.log_message = lambda *a, **k: None
        self.addCleanup(delattr, serve.NoCacheHandler, "log_message")
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        url = f"http://127.0.0.1:{self.server.server_address[1]}{path}"
        try:
            with urllib.request.urlopen(url) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, b""

    def test_effects_built_once_until_the_data_changes(self):
        status, body = self.get("/derived/effects.json")
        self.assertEqual(status, 200)
        json.loads(body)
        self.get("/derived/effects.json?x=1")
        self.assertEqual(self.builds, 1)
        drugs = self.data / "drugs.jsonl"
        st = drugs.stat()
        os.utime(drugs, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
        self.assertEqual(self.get("/derived/effects.json")[0], 200)
        self.assertEqual(self.builds, 2)

    def test_nothing_else_under_derived_is_served(self):
        self.get("/derived/effects.json")
        (serve.NoCacheHandler.derived_dir / "secret.txt").write_text("x", encoding="utf-8")
        for path in ("/derived/", "/derived/secret.txt", "/derived/effects.json.tmp",
                     "/derived/../data/meta.json"):
            with self.subTest(path):
                self.assertEqual(self.get(path)[0], 404)

    def test_the_writer_renames_a_finished_file_into_place(self):
        out = serve.NoCacheHandler.derived_dir / "effects.json"
        render_api.write_effects(self.data, out)
        self.assertTrue(out.exists())
        self.assertFalse(out.with_name("effects.json.tmp").exists())


class CleanPagesTest(unittest.TestCase):
    """``/taper`` serves ``taper.html`` in dev exactly as the prod Caddyfile rewrites it, so a
    link written with the short address works in both."""

    CADDY = Path(__file__).resolve().parents[2] / "docker" / "Caddyfile"

    def test_every_clean_page_is_rewritten_by_caddy_too(self):
        caddy = self.CADDY.read_text(encoding="utf-8")
        for page in serve.CLEAN_PAGES:
            with self.subTest(page):
                self.assertIn(f"rewrite /{page} /{page}.html", caddy)
                self.assertIn(f"redir /{page}/ /{page} 308", caddy)

    def test_the_short_address_serves_the_page(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for page in serve.CLEAN_PAGES:
            (root / f"{page}.html").write_text(f"<p>{page}</p>", encoding="utf-8")
            (root / page).mkdir()  # a same-named folder (public/drugs-map/) must not win
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(serve.NoCacheHandler, directory=str(root)))
        serve.NoCacheHandler.log_message = lambda *a, **k: None
        self.addCleanup(delattr, serve.NoCacheHandler, "log_message")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for page in serve.CLEAN_PAGES:
            with self.subTest(page):
                url = f"http://127.0.0.1:{server.server_address[1]}/{page}"
                with urllib.request.urlopen(url) as r:
                    self.assertEqual(r.read().decode(), f"<p>{page}</p>")



class ProdHeadersTest(unittest.TestCase):
    """The dev server sends the prod Caddyfile's security headers, so a resource the CSP
    blocks in prod is blocked in dev too."""

    def test_reads_bare_quoted_placeholder_and_skips_removals_and_comments(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        caddy = Path(tmp.name) / "Caddyfile"
        caddy.write_text(
            ":8359 {\n"
            "\t# header { Fake \"from a comment\" }\n"
            "\theader {\n"
            "\t\tX-Frame-Options DENY\n"
            "\t\t-Server\n"
            "\t\t# X-Commented out\n"
            "\t\tContent-Security-Policy \"script-src 'self' {$ANALYTICS_ORIGIN:}; img-src 'self'\"\n"
            "\t}\n"
            "\theader Cache-Control \"no-cache\"\n"
            "}\n", encoding="utf-8")
        self.assertEqual(serve.read_headers(caddy), {
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "script-src 'self' ; img-src 'self'",
        })

    def test_missing_file_gives_no_headers(self):
        self.assertEqual(serve.read_headers(Path("/nonexistent/Caddyfile")), {})

    def test_the_real_caddyfile_headers_are_served(self):
        headers = serve.read_headers(serve.CADDYFILE)
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        (Path(tmp.name) / "index.html").write_text("<p>x</p>", encoding="utf-8")
        serve.NoCacheHandler.prod_headers = headers
        self.addCleanup(setattr, serve.NoCacheHandler, "prod_headers", {})
        serve.NoCacheHandler.log_message = lambda *a, **k: None
        self.addCleanup(delattr, serve.NoCacheHandler, "log_message")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(serve.NoCacheHandler, directory=tmp.name))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_address[1]}/index.html") as r:
            for name, value in headers.items():
                with self.subTest(name):
                    self.assertEqual(r.headers.get(name), value)


if __name__ == "__main__":
    unittest.main()
