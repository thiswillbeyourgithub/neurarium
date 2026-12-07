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
from viewer_source import PAGES, TOOLS  # noqa: E402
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

    def test_robots_lists_the_api_sitemap(self):
        # The /api/ pages are only discoverable by a search engine through it (text/plain
        # links are not followed); tools/render_api.py writes it into the image.
        self.assertIn(f"Sitemap: {SITE}/api/sitemap.xml", (PUBLIC / "robots.txt").read_text(encoding="utf-8"))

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

    def test_api_pages_are_plain_text_unless_markdown_is_asked_for(self):
        # Google indexes text/plain but not text/markdown, and Gemini answers from its index.
        plain = re.search(r"@md_plain \{.*?\n\t\}", self.caddy, re.S).group(0)
        self.assertIn("not header_regexp Accept", plain)
        self.assertIn('header @md_plain Content-Type "text/plain; charset=utf-8"', self.caddy)
        self.assertIn('header @md_asked Content-Type "text/markdown; charset=utf-8"', self.caddy)

    def test_link_header_and_aliases(self):
        self.assertRegex(self.caddy, r'header @viewer_shell Link `</llms.txt>; rel="alternate"; type="text/markdown"')
        for alias in ("/.well-known/llms.txt", "/llms-full.txt", "/index.html.md"):
            self.assertIn(alias, self.caddy)

    def test_negotiation_varies_and_spares_search_engines(self):
        self.assertIn('Vary "Accept, User-Agent"', self.caddy)
        agent_re = re.search(r"@agent_md \{.*?\n\t\}", self.caddy, re.S).group(0)
        self.assertIn("text/(x-)?markdown", agent_re)
        # Serving Googlebot different content than a browser would be cloaking.
        for bot in ("Googlebot", "bingbot", "facebookexternalhit"):
            self.assertNotIn(bot, agent_re)


class ToolReadmeTwinTest(unittest.TestCase):
    """Each tool page points an agent at its own README first, at every layer.

    An agent that reads only the first link should land on the page it fetched, not on the
    viewer's overview (llms.txt), so the README leads the <head> alternates and the Link
    header, sits in the JSON-LD distribution, and answers the guessed `.md` addresses and
    content negotiation.
    """

    def setUp(self):
        self.caddy = (ROOT / "docker" / "Caddyfile").read_text(encoding="utf-8")

    def test_readme_exists(self):
        for tool in TOOLS:
            for name in ("README.md", "README.fr.md"):
                self.assertTrue((PUBLIC / tool / name).is_file(), f"{tool}/{name}")

    def test_head_leads_with_readme(self):
        for tool in TOOLS:
            with self.subTest(tool=tool):
                text, page = _parse(f"{tool}.html")
                md = [a["href"] for a in page.alternates if a.get("type") == "text/markdown"]
                self.assertEqual(md[0], f"{tool}/README.md")
                urls = [d["contentUrl"] for d in page.ld_json[0]["distribution"]]
                self.assertEqual(urls[0], f"{SITE}/{tool}.md")
                for block in (r'<div id="agent-note".*?</div>', r"<noscript>.*?</noscript>"):
                    self.assertIn(f"{SITE}/{tool}.md", re.search(block, text, re.S).group(0))

    def test_caddy_serves_readme(self):
        agent = re.search(r"handle @agent_md \{.*?\n\t\}", self.caddy, re.S).group(0)
        for tool in TOOLS:
            with self.subTest(tool=tool):
                alias = re.search(rf"@(\w+) path /{tool}\.md /{tool}\.html\.md\n", self.caddy)
                self.assertIsNotNone(alias, f"no /{tool}.md alias")
                self.assertIn(f"rewrite @{alias.group(1)} /{tool}/README.md", self.caddy)
                shell = re.search(rf"@(\w+) path /{tool} /{tool}\.html\n", self.caddy)
                self.assertIsNotNone(shell, f"no @..._shell matcher for /{tool}")
                self.assertRegex(self.caddy, rf'header @{shell.group(1)} Link `</{tool}\.md>; rel="alternate"')
                self.assertRegex(agent, rf"rewrite @\w+ /{tool}/README\.md")


if __name__ == "__main__":
    unittest.main()
