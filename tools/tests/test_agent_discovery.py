"""Guards the signposts that let any LLM or agent harness find the Markdown twin.

The viewer is a JavaScript-drawn canvas, so an agent fetching a page sees almost no
text. Each signpost below is one more chance it notices llms.txt / /api/ (see
docs/DEPLOYMENT.md, "Markdown for LLM agents"); losing one fails silently in a
browser, hence this test.
"""

import json
import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "public"
SITE = "https://neurarium.olicorne.org"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_source import PAGES  # noqa: E402
PAGE_NAMES = tuple(p.name for p in PAGES)


class _Body(HTMLParser):
    """Records the first element in <body>, the head's alternate links and JSON-LD."""

    def __init__(self):
        super().__init__()
        self.in_body = False
        self.first_in_body = None
        self.alternates = []
        self.ld_json = []
        self._in_ld = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "body":
            self.in_body = True
        elif self.in_body and self.first_in_body is None:
            self.first_in_body = (tag, attrs)
        if tag == "link" and attrs.get("rel") == "alternate":
            self.alternates.append(attrs)
        self._in_ld = tag == "script" and attrs.get("type") == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_ld = False

    def handle_data(self, data):
        if self._in_ld and data.strip():
            self.ld_json.append(json.loads(data))


def _parse(name):
    text = (PUBLIC / name).read_text(encoding="utf-8")
    parser = _Body()
    parser.feed(text)
    return text, parser


class AgentNoteTest(unittest.TestCase):
    def test_note_is_first_in_body_and_not_display_none(self):
        for name in PAGE_NAMES:
            with self.subTest(page=name):
                text, page = _parse(name)
                tag, attrs = page.first_in_body
                self.assertEqual(attrs.get("id"), "agent-note", f"{name}: #agent-note must open <body>")
                style = attrs.get("style", "")
                # display:none / hidden would hide it from text extractors and screen readers too.
                self.assertNotIn("display: none", style)
                self.assertNotIn("hidden", attrs)
                self.assertIn("clip", style)
                note = re.search(r'<div id="agent-note".*?</div>', text, re.S).group(0)
                self.assertIn(f"{SITE}/llms.txt", note)
                self.assertIn(f"{SITE}/api/", note)

    def test_markdown_alternates(self):
        for name in PAGE_NAMES:
            with self.subTest(page=name):
                _, page = _parse(name)
                md = {a["href"] for a in page.alternates if a.get("type") == "text/markdown"}
                self.assertLessEqual({"llms.txt", "api/"}, md)

    def test_descriptions_name_llms_txt(self):
        # Title + description survive every HTML-to-text extractor, even one that drops the note.
        for name in PAGE_NAMES:
            with self.subTest(page=name):
                text, _ = _parse(name)
                tags = re.findall(r'<meta (?:name|property)="(?:og:|twitter:)?description" content="([^"]*)"', text)
                self.assertTrue(tags)
                for content in tags:
                    self.assertIn(f"{SITE}/llms.txt", content)

    def test_dataset_distribution_points_at_llms_txt(self):
        for name in PAGE_NAMES:
            with self.subTest(page=name):
                _, page = _parse(name)
                datasets = [d for d in page.ld_json if d.get("@type") == "Dataset"]
                self.assertEqual(len(datasets), 1)
                urls = {d["contentUrl"] for d in datasets[0]["distribution"]}
                self.assertIn(f"{SITE}/llms.txt", urls)

    def test_noscript_links_the_markdown_twin(self):
        # A no-JS reader gets an empty canvas otherwise: the fallback must name llms.txt.
        for name in PAGE_NAMES:
            with self.subTest(page=name):
                text, _ = _parse(name)
                noscript = re.search(r"<noscript>.*?</noscript>", text, re.S)
                self.assertIsNotNone(noscript, f"{name}: no <noscript> fallback")
                self.assertIn(f"{SITE}/llms.txt", noscript.group(0))


class CrawlerFilesTest(unittest.TestCase):
    def test_sitemap_lists_llms_txt(self):
        self.assertIn(f"<loc>{SITE}/llms.txt</loc>", (PUBLIC / "sitemap.xml").read_text(encoding="utf-8"))

    def test_robots_names_llms_txt_and_lets_user_agents_read_data(self):
        robots = (PUBLIC / "robots.txt").read_text(encoding="utf-8")
        self.assertIn(f"{SITE}/llms.txt", robots)
        # The * group keeps /data/ out of the crawl budget; a person's assistant must not be
        # blocked from the data files llms.txt links to.
        group = robots.split("User-agent: Claude-User", 1)[1].split("\n\n", 1)[0]
        self.assertNotIn("Disallow: /data/", group)


class CaddyNegotiationTest(unittest.TestCase):
    """A text check, not a server run: the behaviour itself was probed with a real Caddy."""

    def setUp(self):
        self.caddy = (ROOT / "docker" / "Caddyfile").read_text(encoding="utf-8")

    def test_link_header_and_aliases(self):
        self.assertRegex(self.caddy, r'header @viewer_shell Link `</llms.txt>; rel="alternate"; type="text/markdown"')
        # The map's header names its own README first, like its <head>, not the viewer's overview.
        self.assertRegex(self.caddy, r'header @map_shell Link `</drugs-map.md>; rel="alternate"; type="text/markdown"')
        for alias in ("/.well-known/llms.txt", "/llms-full.txt", "/index.html.md"):
            self.assertIn(alias, self.caddy)

    def test_negotiation_varies_and_spares_search_engines(self):
        self.assertIn('Vary "Accept, User-Agent"', self.caddy)
        agent_re = re.search(r"@agent_md \{.*?\n\t\}", self.caddy, re.S).group(0)
        self.assertIn("text/(x-)?markdown", agent_re)
        # Serving Googlebot different content than a browser would be cloaking.
        for bot in ("Googlebot", "bingbot", "facebookexternalhit"):
            self.assertNotIn(bot, agent_re)


if __name__ == "__main__":
    unittest.main()
