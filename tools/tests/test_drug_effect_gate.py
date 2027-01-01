"""``drug_effect_gate.run``: the shared applier loop's write refusal.

Run: ``python -m unittest discover -s tools/tests -t tools/tests -p test_drug_effect_gate.py``
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "sourcing"))
from sourcing import drug_effect_gate as G  # noqa: E402


class VanishedFiledTest(unittest.TestCase):
    def test_no_cache_means_no_drops(self):
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "x.json"
            self.assertEqual(G.vanished_filed(cache, {}), {})

    def test_a_drug_kept_in_the_output_is_not_dropped(self):
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "x.json"
            cache.write_text(json.dumps({"drugs": {"a": [{"k": 1}]}}), encoding="utf-8")
            self.assertEqual(G.vanished_filed(cache, {"a": [{}]}), {})

    def test_a_vanished_drug_is_counted_with_its_row_count(self):
        with tempfile.TemporaryDirectory() as td:
            cache = Path(td) / "x.json"
            cache.write_text(json.dumps({"drugs": {"a": [{"k": 1}, {"k": 2}],
                                                   "b": []}}), encoding="utf-8")
            self.assertEqual(G.vanished_filed(cache, {}), {"a": 2})


class RunRefusalTest(unittest.TestCase):
    """run() rewrites the cache from the judged file alone, so the write is refused
    while a filed drug is absent from the new output (--force overrides)."""

    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)
        root = Path(self.td.name)
        self.judged = root / "judged.json"
        self.judged.write_text("{}", encoding="utf-8")
        # Named after a real run()-written cache: cache_io.write looks the format up
        # by file name, and a temp name is registered nowhere.
        self.cache = root / "excretion.json"

    def invoke(self, out, argv=()):
        """Run run() with a fake gate returning ``out``; returns (code, stdout)."""
        old_argv = sys.argv
        sys.argv = ["prog", *argv]
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                code = G.run("doc", self.judged, lambda: {}, 
                             lambda j, o, d, p: (out, []), self.cache, "x")
        finally:
            sys.argv = old_argv
        return code, buf.getvalue()

    def file_rows(self, drug, n=1):
        self.cache.write_text(json.dumps(
            {"drugs": {drug: [{"effect": "e", "sources": []}] * n}}), encoding="utf-8")

    def test_refuses_when_a_filed_drug_vanishes(self):
        self.file_rows("a", n=2)
        before = self.cache.read_bytes()
        code, out = self.invoke({"b": [{"effect": "e"}]})
        self.assertEqual(code, 1)
        self.assertIn("[drop] a: 2 filed row(s)", out)
        self.assertIn("write refused", out)
        self.assertEqual(self.cache.read_bytes(), before, "the cache must be untouched")

    def test_force_writes_and_says_so(self):
        self.file_rows("a")
        code, out = self.invoke({"b": [{"effect": "e"}]}, argv=("--force",))
        self.assertEqual(code, 0)
        self.assertIn("[drop] a: 1 filed row(s)", out)
        self.assertNotIn("write refused", out)
        self.assertEqual(json.loads(self.cache.read_text(encoding="utf-8")),
                         {"drugs": {"b": [{"effect": "e"}]}})

    def test_writes_when_nothing_vanishes(self):
        self.file_rows("a")
        code, out = self.invoke({"a": [{"effect": "e"}]})
        self.assertEqual(code, 0)
        self.assertNotIn("[drop]", out)

    def test_first_run_without_a_cache_writes(self):
        code, out = self.invoke({"a": [{"effect": "e"}]})
        self.assertEqual(code, 0)
        self.assertTrue(self.cache.exists())

    def test_dry_run_still_refuses(self):
        self.file_rows("a")
        before = self.cache.read_bytes()
        code, out = self.invoke({}, argv=("--dry-run",))
        self.assertEqual(code, 1)
        self.assertIn("write refused", out)
        self.assertEqual(self.cache.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
