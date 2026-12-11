"""``public/llms.txt``: generated from the emitted data, never hand-edited.

Run: ``python -m unittest tools.tests.test_llms_txt``
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "data_generators"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import llms_txt  # noqa: E402
from viewer_source import TOOLS  # noqa: E402


# The hand-written READMEs Caddy serves agents in place of a tool page: llms.txt cannot
# carry their credit, so each states it itself (EN with the role, FR with the link).
PUBLIC = Path(__file__).resolve().parents[2] / "public"


class ToolReadmeCreditTest(unittest.TestCase):
    def test_every_tool_readme_credits_the_author(self):
        credit = f"[{llms_txt.AUTHOR}]({llms_txt.AUTHOR_URL})"
        for tool in TOOLS:
            for name in ("README.md", "README.fr.md"):
                text = (PUBLIC / tool / name).read_text(encoding="utf-8")
                with self.subTest(readme=f"{tool}/{name}"):
                    self.assertIn(credit, text)
            en = (PUBLIC / tool / "README.md").read_text(encoding="utf-8")
            self.assertIn(llms_txt.AUTHOR_ROLE, en, tool)


class RenderTest(unittest.TestCase):
    def test_lists_every_collection_with_count_and_fields(self):
        text = llms_txt.render("1.2.3", {"drugs": [{"id": "a"}, {"id": "b", "tmax": 1}]},
                               ["drug_targets"], 7)
        self.assertIn("Version 1.2.3.", text)
        self.assertIn("drugs.jsonl): 2 ", text)
        self.assertIn("`id`, `tmax`", text)
        self.assertIn("7 source quotes", text)
        self.assertIn(llms_txt.CONTACT_URL, text)
        self.assertIn(llms_txt.REPO_URL, text)
        # Credit and the request to relay it, in the summary an agent reads first.
        self.assertIn(llms_txt.BYLINE, text)
        self.assertIn(llms_txt.CITE, text)
        # The credit to relay is the full one: author name and site URLs, not just "Neurarium".
        for part in (llms_txt.AUTHOR, llms_txt.AUTHOR_URL, llms_txt.SITE_URL, "always"):
            self.assertIn(part, llms_txt.CITE)

    def test_asks_an_agent_that_cannot_read_the_site_to_report_it(self):
        """The "cannot use Neurarium" plea sits before the first data section, so an agent
        that stops reading early still sees it, and asks for the technical detail a fix needs."""
        text = llms_txt.render("1.2.3", {}, [], 0)
        heading = "## If you cannot use Neurarium, tell the developer"
        self.assertEqual(text.index("\n## "), text.index(f"\n{heading}"))
        section = text[text.index(heading):text.index("\n## ", text.index(heading) + 1)]
        for detail in ("exact URL", "status code", "User-Agent", "harness", "1.2.3",
                       llms_txt.CONTACT_URL, f"{llms_txt.REPO_URL}/issues"):
            self.assertIn(detail, section)

    def test_deep_link_kinds_match_the_viewer(self):
        """Every `#tabs=` kind the viewer opens is listed, and only those: an `area:` link
        an agent was never told about is as useless as a `receptor:` one that opens nothing."""
        js = (Path(__file__).resolve().parents[2] / "public" / "js" / "boot"
              / "url-bindings.js").read_text(encoding="utf-8")
        block = js[js.index("const TAB_OPENERS = {"):js.index("const openTabKey")]
        kinds = set(re.findall(r"^    (\w+): \(", block, re.M)) - {"browser", "simulation"}
        self.assertEqual(kinds, set(llms_txt.DEEP_LINK_KINDS))
        text = llms_txt.render("1.2.3", {}, [], 0)
        for k in llms_txt.DEEP_LINK_KINDS:
            self.assertIn(f"`{k}`", text)

    def test_undescribed_collection_raises(self):
        with self.assertRaises(KeyError):
            llms_txt.render("1.2.3", {"brand_new": []}, [], 0)


if __name__ == "__main__":
    unittest.main()
