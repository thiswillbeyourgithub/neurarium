#!/usr/bin/env python
"""Unit tests for the shared administration-route vocabulary
(``tools/data_generators/routes.py``), read by every kind that names a route
(bioavailability, diazepam equivalence).

Stdlib ``unittest`` only::

    python -m unittest discover -t tools/tests -s tools/tests -p test_routes.py

Built with the help of Claude Code.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from data_generators import bioavailability as B  # noqa: E402
from data_generators import diazepam_equivalents as D  # noqa: E402
from data_generators import routes as R  # noqa: E402


class VocabularyTest(unittest.TestCase):
    def test_every_route_has_both_labels_and_a_pattern(self):
        for route, spec in R.ROUTES.items():
            self.assertEqual(set(spec), {"en", "fr", "attests"}, route)
            for key in ("en", "fr", "attests"):
                self.assertTrue(spec[key], f"{route}.{key}")

    def test_without_keeps_order_and_refuses_a_typo(self):
        self.assertEqual(list(R.without("intravenous"))[:2], ["oral", "intramuscular"])
        with self.assertRaises(ValueError) as caught:
            R.without("intravenus")
        self.assertIn("not routes: intravenus", str(caught.exception))

    def test_meta_labels_drop_the_patterns(self):
        meta = R.meta_labels()
        self.assertEqual(list(meta), list(R.ROUTES))
        self.assertEqual(meta["oral"], {"en": "oral", "fr": "orale"})
        # A kind's own slice narrows the map it is given, never the shared vocabulary.
        self.assertEqual(list(R.meta_labels(B.ROUTES)), list(B.ROUTES))

    def test_named_reads_both_languages(self):
        self.assertEqual(R.named("5 mg IV, or one 10 mg tablet"), ["oral", "intravenous"])
        self.assertEqual(R.named("par voie orale"), ["oral"])
        self.assertEqual(R.named(None), [])
        self.assertEqual(R.named("no route at all"), [])


class SlicesTest(unittest.TestCase):
    """Each consumer takes the slice its claims can have, from the one vocabulary."""

    def test_bioavailability_drops_intravenous(self):
        self.assertNotIn("intravenous", B.ROUTES)
        self.assertEqual(B.ROUTES, R.without("intravenous"))

    def test_diazepam_equivalence_keeps_every_route(self):
        self.assertIs(D.ROUTES, R.ROUTES)
        self.assertIn("intravenous", D.ROUTES)  # Cloos tabulates midazolam intravenously


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
