#!/usr/bin/env python
"""Unit tests for tools/fetch/fetch_papers.py's transcribed-section preservation
(:data:`fetch_papers.TRANSCRIPTION_MARKER`): a table the PDF text layer does not
carry is transcribed from the rendered image by hand, and a re-run of the fetcher
must not drop it (every quote gated on it would fail check_data loudly, but the
transcription itself is author-side data no re-split can reproduce).

Stdlib ``unittest`` only::

    python -m unittest discover -t tools/tests -s tools/tests -p test_fetch_papers.py

Built with the help of Mistral Vibe.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
import fetch_papers as F  # noqa: E402

MARKER = F.TRANSCRIPTION_MARKER


class PreserveTranscriptionTest(unittest.TestCase):
    def test_no_old_file_keeps_fresh(self):
        self.assertEqual(F.preserve_transcription("fresh\n", None), "fresh\n")

    def test_old_without_marker_keeps_fresh(self):
        self.assertEqual(F.preserve_transcription("fresh\n", "old text\n"), "fresh\n")

    def test_marker_section_survives_and_fresh_wins_elsewhere(self):
        old = "old head\n\n" + MARKER + "\n\nCarpipramine D1: Ki = 24 nM (boldface)\n"
        out = F.preserve_transcription("fresh head\n", old)
        self.assertTrue(out.startswith("fresh head"))
        self.assertNotIn("old head", out)
        self.assertIn(MARKER, out)
        self.assertIn("Carpipramine D1: Ki = 24 nM (boldface)", out)

    def test_rerun_is_idempotent(self):
        old = "head\n\n" + MARKER + "\n\nline one\n"
        once = F.preserve_transcription("fresh\n", old)
        self.assertEqual(F.preserve_transcription("fresh\n", once), once)

    def test_marker_mid_file_keeps_only_the_tail(self):
        # The marker heads its own section: anything above it is PDF text and is
        # rebuilt fresh, anything from the marker on is the transcription.
        old = "stale pdf text\n\n" + MARKER + "\n\nline one\n\ntrailing note\n"
        out = F.preserve_transcription("rebuilt head\n", old)
        self.assertNotIn("stale pdf text", out)
        self.assertEqual(out.count(MARKER), 1)
        self.assertIn("line one", out)
        self.assertIn("trailing note", out)


if __name__ == "__main__":
    unittest.main()
