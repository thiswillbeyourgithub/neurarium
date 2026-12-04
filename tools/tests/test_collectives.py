#!/usr/bin/env python
"""Structure collectives (``collectives.jsonl``): the authored table stays honest and
``checks/collectives.py`` catches a broken one.

Stdlib ``unittest`` only. Built with the help of Claude Code.
"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checks.collectives import check_collectives  # noqa: E402
from checks.common import Report  # noqa: E402
from data_generators.collectives import COLLECTIVES  # noqa: E402

DATA = Path(__file__).resolve().parents[2] / "public" / "data"
STRUCTS = [{"id": i} for i in ("caudate_R", "caudate_L", "putamen_R", "putamen_L",
                               "accumbens_R", "accumbens_L")]


def _run(collectives):
    report = Report()
    with redirect_stdout(io.StringIO()) as buf:
        check_collectives(report, STRUCTS, collectives)
    return report.errors, buf.getvalue()


def _good(**over):
    rec = {"id": "striatum", "structures": ["caudate_R", "caudate_L", "putamen_R"],
           "sources": [{"corpus": "kandel", "page": 1, "quote": "q"}],
           "wikipedia": "https://en.wikipedia.org/wiki/Striatum",
           "wikipedia_provenance": "sourced"}
    rec.update(over)
    return rec


class AuthoredTableTest(unittest.TestCase):
    def test_every_collective_is_sourced_from_a_book(self):
        for c in COLLECTIVES:
            self.assertTrue(c["sources"], c["id"])
            for s in c["sources"]:
                self.assertIn(s["corpus"], {"kandel", "nieuwenhuys", "nolte"}, c["id"])

    def test_emitted_members_are_modeled_structures(self):
        sids = {json.loads(ln)["id"] for ln in (DATA / "structures.jsonl").open()}
        sids |= {i.replace("_R", "_L") for i in sids if i.endswith("_R")}
        emitted = [json.loads(ln) for ln in (DATA / "collectives.jsonl").open()]
        self.assertEqual({c["id"] for c in emitted}, {c["id"] for c in COLLECTIVES})
        for c in emitted:
            self.assertFalse(set(c["structures"]) - sids, c["id"])


class CheckTest(unittest.TestCase):
    def test_good_passes(self):
        self.assertEqual(_run([_good()])[0], 0)

    def test_unknown_member_fails(self):
        errors, out = _run([_good(structures=["caudate_R", "olfactory_tubercle"])])
        self.assertEqual(errors, 1)
        self.assertIn("olfactory_tubercle", out)

    def test_unsourced_fails(self):
        self.assertEqual(_run([_good(sources=[])])[0], 1)

    def test_single_member_needs_unmodeled_parts(self):
        lone = _good(structures=["accumbens_R", "accumbens_L"])
        self.assertEqual(_run([lone])[0], 1)
        self.assertEqual(_run([dict(lone, unmodeled=["olfactory tubercle"])])[0], 0)

    def test_duplicate_id_fails(self):
        self.assertEqual(_run([_good(), _good()])[0], 1)

    def test_ungraded_wikipedia_fails(self):
        self.assertEqual(_run([_good(wikipedia_provenance=None)])[0], 1)


if __name__ == "__main__":
    unittest.main()
