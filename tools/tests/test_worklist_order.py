"""A scoped (``--only``) worklist merge must place a new entry where a full run would.

The three ``worklist_io.merge_scoped*`` helpers once appended a newly scoped key at the
END of the committed worklist, so ``--only b`` over a committed ``[a, c]`` wrote
``[a, c, b]`` while the full run writes ``[a, b, c]``: the next full rebuild reordered the
file and ``test_cache_reproducible`` failed until the order was restored by hand (half-life
and Tmax, twice). Each helper now takes the full run's key ``order``; the class-wide guard
(every merge caller, run scoped against its committed cache) is
``test_cache_reproducible.CacheReproducibleTest.test_scoped_runs_reproduce_their_cache``.

Built with the help of Claude Code.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))

from lib import drugs_io, worklist_io  # noqa: E402

ORDER = ["a", "b", "c"]


class MergeOrderTest(unittest.TestCase):

    def test_merge_scoped_places_a_middle_key_in_order(self):
        out = worklist_io.merge_scoped({"v": 1, "d": {"a": 1, "c": 3}}, {"v": 2, "d": {"b": 2}},
                                       "d", order=ORDER)
        self.assertEqual(list(out["d"]), ORDER)

    def test_merge_scoped_list_places_a_middle_key_in_order(self):
        out = worklist_io.merge_scoped_list([{"k": "a"}, {"k": "c"}], [{"k": "b"}], "k",
                                            order=ORDER)
        self.assertEqual([e["k"] for e in out], ORDER)

    def test_merge_scoped_ids_places_a_middle_key_in_order(self):
        out = worklist_io.merge_scoped_ids({"a": 1, "c": 3}, {"b": 2}, {"b"}, order=ORDER)
        self.assertEqual(list(out), ORDER)

    def test_a_key_the_order_does_not_list_is_kept_last(self):
        out = worklist_io.merge_scoped_ids({"gone": 0, "c": 3}, {"a": 1}, {"a"}, order=ORDER)
        self.assertEqual(list(out), ["a", "c", "gone"])

    def test_tmax_family_scoped_write_lands_at_roster_position(self):
        """``fetch_tmax.write_worklist`` (Tmax, half-life, excretion, bioavailability,
        occupancy) orders a scoped drug by the drug roster, as its full build does."""
        import fetch_tmax
        a, b, c = [d["id"] for d in drugs_io.load_drugs()[:3]]
        entry = {"name": "n", "candidates": [{"corpus": "bdpm", "page": "1", "line": "x"}]}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "tmax_worklist.json"
            fetch_tmax.write_worklist({a: entry, c: entry}, out, "a time-to-peak")
            fetch_tmax.write_worklist({b: entry}, out, "a time-to-peak", only={b})
            self.assertEqual(list(json.loads(out.read_text("utf-8"))), [a, b, c])


if __name__ == "__main__":
    unittest.main()
