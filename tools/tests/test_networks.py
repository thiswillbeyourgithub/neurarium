#!/usr/bin/env python
"""Large-scale networks (``networks.jsonl``, BETA): the authored table stays honest, the
emitted records light the union of their areas' structures, and ``checks/networks.py``
catches a broken one.

Stdlib ``unittest`` only. Built with the help of Claude Code.
"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks.common import Report  # noqa: E402
from checks.networks import check_networks  # noqa: E402
from data_generators.functional_areas import AREAS  # noqa: E402
from data_generators.networks import NETWORKS  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "public" / "data"
STRUCTS = [{"id": i} for i in ("frontal_R", "frontal_L", "parietal_R", "parietal_L",
                               "insula_R", "insula_L")]
AREAS_FIXTURE = [{"id": "ba9", "structures": ["frontal_R", "frontal_L"]},
                 {"id": "ba40", "structures": ["parietal_R", "parietal_L"]}]


def _jsonl(name):
    return [json.loads(ln) for ln in (DATA / name).read_text(encoding="utf-8").splitlines()]


def _run(networks):
    report = Report()
    with redirect_stdout(io.StringIO()) as buf:
        check_networks(report, STRUCTS, AREAS_FIXTURE, networks)
    return report.errors, buf.getvalue()


def _good(**over):
    rec = {"id": "central_executive", "areas": ["ba9", "ba40"],
           "structures": ["frontal_R", "frontal_L", "parietal_R", "parietal_L"],
           "wikipedia": "https://en.wikipedia.org/wiki/Central_executive_network",
           "wikipedia_provenance": "sourced"}
    rec.update(over)
    return rec


class AuthoredTableTest(unittest.TestCase):
    def test_every_network_names_known_areas_and_is_sourced(self):
        area_ids = {a["id"] for a in AREAS}
        for n in NETWORKS:
            self.assertTrue(n["areas"], n["id"])
            self.assertFalse(set(n["areas"]) - area_ids, n["id"])
            self.assertTrue(n["sources"], n["id"])

    def test_ids_unique(self):
        ids = [n["id"] for n in NETWORKS]
        self.assertEqual(len(ids), len(set(ids)))


class EmittedTest(unittest.TestCase):
    def test_structures_are_the_union_of_their_areas(self):
        """e.g. central_executive = ba9 + ba46 + ba40 lights frontal_R/L + parietal_R/L."""
        area_by_id = {a["id"]: a for a in _jsonl("functional_areas.jsonl")}
        emitted = _jsonl("networks.jsonl")
        self.assertEqual({n["id"] for n in emitted}, {n["id"] for n in NETWORKS})
        for n in emitted:
            union = {s for a in n["areas"] for s in area_by_id[a]["structures"]}
            self.assertLessEqual(union, set(n["structures"]), n["id"])
            self.assertEqual(len(n["structures"]), len(set(n["structures"])), n["id"])

    def test_names_bilingual_in_translations(self):
        tr = json.loads((DATA / "translations.fr.json").read_text(encoding="utf-8"))
        for n in _jsonl("networks.jsonl"):
            self.assertIn(n["name"], tr, n["id"])


class CheckTest(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(_run([_good()])[0], 0)

    def test_unknown_area_fails(self):
        errors, out = _run([_good(areas=["ba9", "ba99"])])
        self.assertEqual(errors, 1)
        self.assertIn("ba99", out)

    def test_missing_area_structures_fails(self):
        self.assertEqual(_run([_good(structures=["frontal_R", "frontal_L"])])[0], 1)

    def test_unknown_structure_fails(self):
        errors, out = _run([_good(structures=_good()["structures"] + ["claustrum_R"])])
        self.assertEqual(errors, 1)
        self.assertIn("claustrum_R", out)

    def test_no_area_fails(self):
        self.assertGreaterEqual(_run([_good(areas=[])])[0], 1)

    def test_duplicate_id_fails(self):
        self.assertEqual(_run([_good(), _good()])[0], 1)

    def test_ungraded_wikipedia_fails(self):
        self.assertEqual(_run([_good(wikipedia_provenance=None)])[0], 1)


if __name__ == "__main__":
    unittest.main()
