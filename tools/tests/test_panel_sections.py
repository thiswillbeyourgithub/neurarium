"""Every panel section goes through the shared builders, so the panels stay alike.

A section heading built by hand (a bare `heading("h3", ...)` or `el("h3", ...)`) skips
what panelSection / betaSection give every section for free: the one-line lead, the
`data-tour-sec` key the URL and the section memory read, the greyed empty bar. So outside
the two builder modules (panel/dom.js, panel/sections.js) no panel file may build an h3
itself. The builders are also where a heading would grow a "(n)" count, which the panels
deliberately never show, so a count placeholder in a section-heading string fails too.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "public" / "js" / "panel"
BUILDERS = {"dom.js", "sections.js"}
RAW_H3 = re.compile(r'\b(?:heading|el)\(\s*"h3"')
# A heading key's English text ending in a "({n})" style count.
COUNT = re.compile(r'"([a-zA-Z]+\.[A-Za-z0-9_.]+)":\s*"[^"]*\(\{\w+\}\)"')
# Keys that are no panel section heading (the drug map's feature picker).
COUNT_ALLOWED = {"drugmap.pickSumAll"}


class PanelSectionBuilderTest(unittest.TestCase):
    def test_no_hand_built_section_heading(self):
        hits = []
        for path in sorted(PANEL.rglob("*.js")):
            if path.name in BUILDERS:
                continue
            for n, line in enumerate(path.read_text().splitlines(), 1):
                if RAW_H3.search(line):
                    hits.append(f"{path.relative_to(ROOT)}:{n}: {line.strip()}")
        self.assertEqual(hits, [], "build section headings with dom.js panelSection "
                         "(or sections.js betaSection), not by hand")

    def test_no_count_in_headings(self):
        src = (ROOT / "public" / "js" / "i18n" / "en.js").read_text()
        counted = sorted(set(COUNT.findall(src)) - COUNT_ALLOWED)
        self.assertEqual(counted, [], "panel section headings carry no (n) count")


if __name__ == "__main__":
    unittest.main()
