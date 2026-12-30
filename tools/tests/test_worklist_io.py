#!/usr/bin/env python
"""Unit tests for ``tools/worklist_io.read``, the appliers' one judged / worklist reader.

Stdlib ``unittest`` only, over files in a temp dir::

    python tools/tests/test_worklist_io.py

(The scoped-merge helpers of the same module are tested in ``test_category_sources.py``.)

Built with the help of Claude Code.
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib import worklist_io  # noqa: E402


class ReadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_parses_a_present_file_from_str_or_path(self):
        path = self.dir / "judged.json"
        path.write_text(json.dumps({"drugs": {"x": [0]}, "name": "é"}), encoding="utf-8")
        want = {"drugs": {"x": [0]}, "name": "é"}
        self.assertEqual(worklist_io.read(path), want)
        self.assertEqual(worklist_io.read(str(path)), want)
        # A present file ignores the default even when not required.
        self.assertEqual(worklist_io.read(path, required=False, default={}), want)

    def test_missing_required_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            worklist_io.read(self.dir / "absent.json")

    def test_missing_optional_file_returns_the_default(self):
        absent = self.dir / "absent.json"
        self.assertIsNone(worklist_io.read(absent, required=False))
        self.assertEqual(worklist_io.read(absent, required=False, default={}), {})

    def test_corrupt_file_always_raises(self):
        # A truncated judged file must never read as "no picks".
        path = self.dir / "judged.json"
        path.write_text('{"drugs": {"x": [0', encoding="utf-8")
        for required in (True, False):
            with self.assertRaises(json.JSONDecodeError):
                worklist_io.read(path, required=required, default={})


class ShownTest(unittest.TestCase):
    """A fetcher's log line must not crash on an ``--out`` outside the repo."""

    def test_inside_root_is_relative_outside_is_unchanged(self):
        root = Path("/r")
        self.assertEqual(worklist_io.shown(Path("/r/tools/x.json"), root), Path("tools/x.json"))
        self.assertEqual(worklist_io.shown(Path("/tmp/x.json"), root), Path("/tmp/x.json"))

    def test_no_fetcher_relativizes_its_out_path_directly(self):
        # The class-wide guard: ``args.out.relative_to(ROOT)`` raised ValueError after the
        # write whenever ``--out`` pointed at a scratch dir outside the repo.
        fetch = Path(__file__).resolve().parent.parent / "fetch"
        offenders = [p.name for p in sorted(fetch.glob("*.py"))
                     if re.search(r"\bout\.(resolve\(\)\.)?relative_to\(", p.read_text("utf-8"))]
        self.assertEqual(offenders, [], "use worklist_io.shown(path, ROOT)")


class ReanchorTest(unittest.TestCase):
    """``reanchor`` re-maps judged picks onto a rebuilt worklist by qid."""

    def test_doctests(self):
        import doctest
        self.assertEqual(doctest.testmod(worklist_io).failed, 0)

    def test_shifted_index_is_remapped_and_metadata_passes_through(self):
        from pipeline.judged import qid
        judged = {"x": [{"index": 0, "qid": qid("Alpha."), "effect": "e"}], "_v": 1}
        offered = {"x": {"candidates": [{"line": "Other."}, {"line": "Alpha."}]}}
        moved, problems = worklist_io.reanchor(judged, offered)
        self.assertEqual(problems, [])
        self.assertEqual(moved["x"], [{"index": 1, "qid": qid("Alpha."), "effect": "e"}])
        self.assertEqual(moved["_v"], 1)
        # The input is not mutated.
        self.assertEqual(judged["x"][0]["index"], 0)

    def test_a_repeated_qid_keeps_the_old_index_when_it_still_matches(self):
        from pipeline.judged import qid
        judged = {"x": [{"index": 1, "qid": qid("Same.")}]}
        offered = {"x": {"candidates": [{"line": "Same."}, {"line": "Same."}]}}
        moved, problems = worklist_io.reanchor(judged, offered)
        self.assertEqual(problems, [])
        self.assertEqual(moved["x"][0]["index"], 1)

    def test_vanished_qid_and_dropped_drug_are_reported_not_dropped(self):
        judged = {"x": [{"index": 0, "qid": "deadbeef"}], "y": [{"index": 0, "qid": "deadbeef"}],
                  "z": []}
        moved, problems = worklist_io.reanchor(judged, {"x": {"candidates": [{"line": "A."}]}})
        self.assertEqual(len(problems), 2)
        self.assertIn("vanished", problems[0])
        self.assertIn("no longer offers", problems[1])
        # The unmappable picks stay in place for the caller to review.
        self.assertEqual(moved["x"], judged["x"])
        self.assertEqual(moved["y"], judged["y"])
        self.assertEqual(moved["z"], [])

    def test_unmappable_pick_is_reported(self):
        moved, problems = worklist_io.reanchor({"x": ["not-a-dict"]},
                                               {"x": {"candidates": []}})
        self.assertEqual(len(problems), 1)
        self.assertIn("unmappable", problems[0])


if __name__ == "__main__":
    unittest.main()
