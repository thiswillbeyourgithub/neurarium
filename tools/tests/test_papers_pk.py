#!/usr/bin/env python
"""Unit tests for the held-paper (corpus #25) input of the shared duration scan
(``fetch_tmax.papers_candidates``): name-filtered papers vs papers routed to a drug by
their ``drugs`` key in ``fetch_papers.PAPERS``.

Stdlib ``unittest`` only, sentences mocked, so it runs on a clone lacking the gitignored
``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_papers_pk.py

Built with the help of Claude Code.
"""

import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
import fetch_papers  # noqa: E402
import fetch_tmax  # noqa: E402
from fetch_half_life import HALF_LIFE_RE  # noqa: E402
from lib import drugs_io  # noqa: E402

PAPERS = {
    # A study OF alimemazine that only ever says "trimeprazine" or nothing at all.
    "study": {"title": "Plasma concentrations of trimeprazine", "drugs": ("alimemazine",)},
    # A review naming several drugs: offered line by line, by name.
    "review": {"title": "A review"},
}
SENTENCES = {
    "study": [(2, "The elimination half-life was 4.78 h in both volunteers."),
              (3, "Peak plasma levels were attained within 3.5 h.")],
    "review": [(1, "Alimemazine has a half-life of 5 hours."),
               (1, "Prazepam has a half-life of 1.3 h."),
               (2, "Its half-life was 6 hours in the elderly.")],
}
NAME = re.compile(r"\balimemazine\b", re.IGNORECASE)


class PapersCandidatesTest(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(fetch_papers.PAPERS, PAPERS, clear=True),
                  mock.patch.object(fetch_tmax, "_paper_sentences",
                                    lambda key: SENTENCES[key])):
            p.start()
            self.addCleanup(p.stop)

    def cands(self, routed, drug="alimemazine", name=NAME, pattern=HALF_LIFE_RE):
        return fetch_tmax.papers_candidates({"id": drug}, name, pattern, routed=routed)

    def test_routed_paper_offers_lines_not_naming_the_drug(self):
        got = self.cands(routed=True)
        self.assertEqual([(c["page"], c["line"]) for c in got],
                         [("study", "The elimination half-life was 4.78 h in both volunteers.")])
        # Parsed like an abstract: the bare "h" unit counts.
        self.assertEqual(got[0]["durations"], [{"hours": 4.78}])
        self.assertEqual(got[0]["pdf_page"], 2)
        # No name pattern is needed for a routed paper.
        self.assertEqual(len(self.cands(routed=True, name=None)), 1)

    def test_name_filtered_pass_skips_routed_papers(self):
        got = self.cands(routed=False)
        # Only the review's naming line; the study is left to the routed pass, so no
        # sentence is offered twice.
        self.assertEqual([(c["page"], c["line"]) for c in got],
                         [("review", "Alimemazine has a half-life of 5 hours.")])

    def test_name_filtered_pass_keeps_the_book_parser(self):
        # "1.3 h" is not a duration for ``durations_in``, so an already-held paper's
        # candidates (and the judged indices into them) never shift.
        name = re.compile(r"\bprazepam\b", re.IGNORECASE)
        self.assertEqual(self.cands(routed=False, drug="prazepam", name=name), [])

    def test_unrouted_drug_gets_nothing_from_the_routed_pass(self):
        self.assertEqual(self.cands(routed=True, drug="prazepam"), [])


class RegistryTest(unittest.TestCase):
    def test_every_routed_drug_is_on_the_roster(self):
        roster = set(drugs_io.roster_ids())
        routed = {d for p in fetch_papers.PAPERS.values() for d in p.get("drugs", ())}
        self.assertTrue(routed, "no paper is routed to a drug")
        self.assertEqual(routed - roster, set())


if __name__ == "__main__":
    unittest.main()
