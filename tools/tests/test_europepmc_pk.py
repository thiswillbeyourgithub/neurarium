#!/usr/bin/env python
"""Unit tests for the Europe PMC (corpus #17) input of the shared duration scan
(``fetch_tmax.europepmc_candidates`` over ``fetch_europepmc.PK_PAPERS``).

Stdlib ``unittest`` only, hand-built pages in a temp dir, so it runs on a clone lacking
the gitignored ``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_europepmc_pk.py

Built with the help of Claude Code.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
import fetch_europepmc as epmc  # noqa: E402
import fetch_tmax  # noqa: E402
from data_generators import excretion as X  # noqa: E402
from fetch_excretion import EXCRETION_RE  # noqa: E402
from fetch_half_life import HALF_LIFE_RE  # noqa: E402
from lib.parse.durations import durations_in, durations_in_abstract  # noqa: E402

PAGE = """# Pharmacokinetics of tianeptine: peak time 3 h in the title

authors: A. Author
pmid: 111
fetched: 2026-12-05

When given orally, tianeptine was absorbed rapidly (tmax = 0.94 +/- 0.47 h).
Tianeptine was eliminated from plasma with a half-life of 2.5 +/- 1.1 h.
About 3 per cent of the dose was excreted unchanged in the urine.

## Full text (open access, CC BY, PMC1)
### Results
The time to peak concentration was 1 h in the fasted arm.
"""


class EuropePmcCandidatesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pages = Path(self.tmp.name)
        (self.pages / "111.md").write_text(PAGE, encoding="utf-8")
        routing = mock.patch.dict(epmc.PK_PAPERS, {"tianeptine": ("111", "222")}, clear=True)
        routing.start()
        self.addCleanup(routing.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def cands(self, drug="tianeptine", **kw):
        return fetch_tmax.europepmc_candidates({"id": drug}, pages=self.pages, **kw)

    def test_routed_lines_offered_without_the_name(self):
        lines = [c["line"] for c in self.cands()]
        self.assertIn("When given orally, tianeptine was absorbed rapidly "
                      "(tmax = 0.94 +/- 0.47 h).", lines)
        # The full-text body counts too, and names no drug.
        self.assertIn("The time to peak concentration was 1 h in the fasted arm.", lines)
        self.assertTrue(all(c["corpus"] == "europepmc" and c["page"] == "111"
                            for c in self.cands()))

    def test_header_block_never_offered(self):
        self.assertFalse(any(c["line"].startswith("# ") for c in self.cands()))

    def test_unrouted_drug_and_absent_page(self):
        self.assertEqual(self.cands("fluoxetine"), [])   # no routing: nothing
        # "222" is routed but not stored: skipped, the stored one still read.
        self.assertTrue(self.cands())

    def test_pattern_and_values_passed_through(self):
        hl = self.cands(pattern=HALF_LIFE_RE)
        self.assertEqual([c["line"] for c in hl],
                         ["Tianeptine was eliminated from plasma with a half-life of "
                          "2.5 +/- 1.1 h."])
        ex = self.cands(pattern=EXCRETION_RE, values=X.named)
        self.assertTrue(ex and all("named" in c for c in ex))


class AbstractDurationTest(unittest.TestCase):
    def test_spread_is_stripped_not_read(self):
        self.assertEqual(durations_in_abstract("(tmax = 0.94 +/- 0.47 h)"), [{"hours": 0.94}])
        self.assertEqual(durations_in_abstract("1.63 ± 0.13 h and 1.83 ± 0.07 h"),
                         [{"hours": 1.63}, {"hours": 1.83}])

    def test_bare_h_unit_and_range(self):
        self.assertEqual(durations_in_abstract("within 1 h in most subjects"), [{"hours": 1.0}])
        self.assertEqual(durations_in_abstract("1-2 hr after oral ingestion"),
                         [{"hours": 1.0, "hours_max": 2.0}])

    def test_list_sharing_one_unit_is_several_figures(self):
        self.assertEqual(durations_in_abstract("an average time of 2.1 and 2.6 h (tmax)"),
                         [{"hours": 2.1}, {"hours": 2.6}])

    def test_unit_inside_a_compound_is_not_a_duration(self):
        self.assertEqual(durations_in_abstract("AUC 3107 ng.h/ml"), [])

    def test_label_parser_unchanged(self):
        # The other corpora keep ``durations_in``, so their worklists never shift.
        self.assertEqual(durations_in("(tmax = 0.94 +/- 0.47 h)"), [])


class RegistryTest(unittest.TestCase):
    def test_every_routed_pmid_is_registered(self):
        self.assertTrue({p for ps in epmc.PK_PAPERS.values() for p in ps} <= set(epmc.PAPERS))


if __name__ == "__main__":
    unittest.main()
