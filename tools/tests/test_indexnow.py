"""tools/indexnow.py: the key file contract and the one-host URL list (no network)."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import indexnow  # noqa: E402

SITE = "https://neurarium.olicorne.org"


class KeyTest(unittest.TestCase):
    def test_the_committed_key_file_is_valid(self):
        k = indexnow.key()
        self.assertRegex(k, r"^[0-9a-f]{32}$")

    def test_refuses_zero_or_two_key_files_and_a_mismatched_one(self):
        for names in ([], ["0" * 32 + ".txt", "1" * 32 + ".txt"]):
            with tempfile.TemporaryDirectory() as tmp:
                for n in names:
                    (Path(tmp) / n).write_text(n[:-4])
                with self.assertRaises(SystemExit):
                    indexnow.key(Path(tmp))
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ("a" * 32 + ".txt")).write_text("b" * 32)
            with self.assertRaises(SystemExit):
                indexnow.key(Path(tmp))


class SitemapUrlsTest(unittest.TestCase):
    def test_keeps_own_host_only_deduplicated_in_order(self):
        maps = {
            f"{SITE}/sitemap.xml": f"<urlset><url><loc>{SITE}/</loc></url>"
                                   "<url><loc>https://drugsmap.olicorne.org/</loc></url></urlset>",
            f"{SITE}/api/sitemap.xml": f"<urlset><url><loc>{SITE}/api/</loc></url>"
                                       f"<url><loc>{SITE}/</loc></url></urlset>",
        }
        with mock.patch.object(indexnow, "get", side_effect=maps.__getitem__):
            self.assertEqual(indexnow.sitemap_urls(SITE), [f"{SITE}/", f"{SITE}/api/"])


if __name__ == "__main__":
    unittest.main()
