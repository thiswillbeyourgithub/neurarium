#!/usr/bin/env python
"""A failing ``generate_data.py`` run must never leave the committed data half deleted.

It once raised on a bad changelog category after it had already wiped every
``public/data/shapes/*.json``. Now each input that can raise is built before the first
write, and stale shapes are pruned only after the new set is written. Built with the
help of Claude Code.
"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent

# One subprocess per run: the generator keeps module-level accumulators, so it is not
# re-entrant within one interpreter.
_RUN = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import generate_data
if sys.argv[3] == "bad_changelog":
    def boom(_docs):
        raise ValueError("unknown category")
    generate_data.load_changelog = boom
generate_data.write_artifacts(Path(sys.argv[2]))
"""


def _write_artifacts(root, mode="ok"):
    return subprocess.run([sys.executable, "-c", _RUN, str(TOOLS), str(root), mode],
                          capture_output=True, text=True)


class WriteArtifactsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.shapes = self.root / "data" / "shapes"
        self.shapes.mkdir(parents=True)
        self.stale = self.shapes / "removed_structure.json"
        self.stale.write_text("{}", encoding="utf-8")

    def test_bad_changelog_writes_nothing(self):
        meta = self.root / "data" / "meta.json"
        meta.write_text("committed", encoding="utf-8")
        proc = _write_artifacts(self.root, "bad_changelog")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("unknown category", proc.stderr)
        self.assertTrue(self.stale.exists(), "shapes were wiped before the run failed")
        self.assertEqual(meta.read_text(encoding="utf-8"), "committed")

    def test_success_prunes_only_stale_shapes(self):
        proc = _write_artifacts(self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
        self.assertFalse(self.stale.exists())
        self.assertTrue((self.shapes / "thalamus.json").exists())


if __name__ == "__main__":
    unittest.main()
