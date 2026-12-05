#!/usr/bin/env python
"""Unit tests for the bioavailability pass (kind ``drug_bioavailability``): the route
vocabulary, the figure gate, the applier's gates and the generator's validation.

Stdlib ``unittest`` only, hand-built inputs, so it runs on a clone lacking the
gitignored ``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_bioavailability.py

Built with the help of Claude Code.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
import apply_bioavailability as A  # noqa: E402
import fetch_bioavailability as F  # noqa: E402
from judged_fixture import fill  # noqa: E402
from data_generators import bioavailability as B  # noqa: E402
from data_generators.provenance import _quote_sources  # noqa: E402

LINE0 = "A bioavailability of approximately 76.1 ± 24% is good for oral administration."
LINE1 = "The oral bioavailability ranges from 60 to 80%."
LINE2 = "La biodisponibilité absolue par voie orale est de 76,1 %."


class FigureGateTest(unittest.TestCase):
    def err(self, quote, **node):
        return B.node_error({"route": "oral", **node}, quote)

    def test_accepts_written_figures(self):
        self.assertIsNone(self.err(LINE0, percent=76.1))
        self.assertIsNone(self.err(LINE1, percent=60, percent_max=80))
        # A decimal comma is read as a point.
        self.assertIsNone(self.err(LINE2, percent=76.1))

    def test_refuses_a_number_not_in_the_quote(self):
        self.assertIn("not written", self.err(LINE0, percent=80))
        self.assertIn("percent_max not written", self.err(LINE1, percent=60, percent_max=90))

    def test_plus_minus_is_not_a_range(self):
        # "76.1 ± 24%": 24 is a spread, so neither a range end nor a figure of its own.
        self.assertIsNotNone(self.err(LINE0, percent=76.1, percent_max=100.1))
        self.assertIn("not written", self.err(LINE0, percent=24))
        self.assertEqual(B.figures_in(LINE0), {76.1})

    def test_range_and_bounds(self):
        self.assertIn("exceed", self.err(LINE1, percent=80, percent_max=60))
        self.assertIn("exceed", self.err(LINE1, percent=60, percent_max=60))
        self.assertIn("(0, 100]", self.err("oral bioavailability 120%", percent=120))
        self.assertIn("no percent", self.err(LINE0))
        self.assertIn("(0, 100]", self.err(LINE0, percent="76.1"))

    def test_fraction_counts_as_its_percent(self):
        self.assertIsNone(self.err("The oral bioavailability (F) was 0.76.", percent=76))
        self.assertIn("not written", self.err("The oral bioavailability (F) was 0.76.",
                                              percent=7.6))

    def test_quote_must_name_bioavailability_and_route(self):
        self.assertIn("bioavailability", self.err("About 76.1% is absorbed orally.",
                                                  percent=76.1))
        self.assertIn("intramuscular", B.node_error(
            {"route": "intramuscular", "percent": 76.1}, LINE0))

    def test_unknown_route_refused(self):
        self.assertIn("not in bioavailability.ROUTES",
                      B.node_error({"route": "intravenous", "percent": 76.1}, LINE0))

    def test_named_and_routes(self):
        self.assertEqual(B.named(LINE0), ["oral"])
        self.assertEqual(B.named("Bioavailability | 76%"), [])          # no route
        self.assertEqual(B.named("the oral bioavailability was studied"), [])  # no figure
        self.assertTrue(B.says("intramuscular", "after i.m. injection"))
        self.assertFalse(B.says("intramuscular", "the image"))
        self.assertTrue(B.says("subcutaneous", "voie sous-cutanée"))
        self.assertIn("intravenous", B.__doc__)

    def test_meta_labels_drop_patterns(self):
        meta = B.meta_labels()
        self.assertEqual(list(meta), list(B.ROUTES))
        self.assertEqual(meta["oral"], {"en": "oral", "fr": "orale"})


class DrugboxRowTest(unittest.TestCase):
    """A drugbox row naming its route is offered whole, a route-less one never."""

    ARTICLE = ("Codeine\nBioavailability | c. 60% (by mouth)\n"
               "Bioavailability | 76%\nProtein binding | 7-25%\n")

    def test_route_naming_row_offered_whole(self):
        rows = F.drugbox_rows(self.ARTICLE, "codeine")
        self.assertEqual([r["line"] for r in rows], ["Bioavailability | c. 60% (by mouth)"])
        self.assertEqual(rows[0]["named"], ["oral"])
        # The shared sentence split would have cut it at "c.", losing "Bioavailability".
        self.assertEqual(B.named("60% (by mouth)"), [])

    def test_route_less_row_refused(self):
        self.assertEqual(F.drugbox_rows("Bioavailability | 76%\n", "x"), [])
        self.assertEqual(F.drugbox_rows("Bioavailability | IV/IM\n", "x"), [])  # no figure

    def test_row_replaces_its_fragments_in_place(self):
        row = {"corpus": "wikipedia_pharm", "page": "clobazam",
               "line": "Bioavailability | Rapidly absorbed; 87%–95% (oral)", "named": ["oral"]}
        cands = [{"corpus": "wikipedia_pharm", "page": "clobazam", "line": "other 90% oral"},
                 {"corpus": "wikipedia_pharm", "page": "clobazam", "line": "87%–95% (oral)"},
                 {"corpus": "dailymed", "page": "x", "line": "87%–95% (oral)"}]
        out = F.with_rows(cands, [row])
        self.assertEqual([c["line"] for c in out],
                         ["other 90% oral", row["line"], "87%–95% (oral)"])
        # No fragment offered: the row goes first (the article first).
        self.assertEqual(F.with_rows(cands[2:], [row])[0], row)


class FakePages:
    def __init__(self, text):
        self.text = text

    def on_page(self, corpus, page, line):
        return line in self.text


class ApplierGateTest(unittest.TestCase):
    OFFERED = {"tropatepine": {"name": "Tropatepine", "candidates": [
        {"index": 0, "corpus": "papers", "page": "bun1997", "line": LINE0},
        {"index": 1, "corpus": "dailymed", "page": "abc", "line": LINE1}]}}

    def gate(self, judged, page=LINE0 + "\n" + LINE1):
        judged = {d: [fill(dict(p), self.OFFERED.get(d, {}).get("candidates", []))
                      for p in ps] for d, ps in judged.items()}
        return A.gate(judged, self.OFFERED, {"tropatepine", "clozapine"}, FakePages(page))

    def test_accepts(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "route": "oral", "percent": 76.1}]})
        self.assertEqual(rej, [])
        self.assertEqual(out["tropatepine"], [
            {"route": "oral", "percent": 76.1,
             "sources": [{"corpus": "papers", "page": "bun1997", "quote": LINE0,
                          "provenance": "verified"}]}])

    def test_rejections(self):
        out, rej = self.gate({
            "ghost": [{"index": 0, "route": "oral", "percent": 76.1}],
            "clozapine": [{"index": 0, "route": "oral", "percent": 76.1}],
            "tropatepine": [
                {"index": 9, "route": "oral", "percent": 76.1},
                {"index": 0, "qid": "deadbeef", "route": "oral", "percent": 76.1},
                {"index": 0, "route": "lungs", "percent": 76.1},
                {"index": 0, "route": "oral", "percent": 80},
                {"index": 0, "route": "oral", "percent": 76.1, "percent_max": 24}]})
        self.assertEqual(out, {})
        joined = "\n".join(rej)
        self.assertEqual(len(rej), 7, joined)
        for why in ("not a dataset drug", "offers no candidate", "not in bioavailability.ROUTES",
                    "not written", "exceed"):
            self.assertIn(why, joined)

    def test_qid_mismatch_refused(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "qid": "deadbeef", "route": "oral", "percent": 76.1}]})
        self.assertEqual(out, {})
        self.assertEqual(len(rej), 1)

    def test_one_route_two_figures_refused(self):
        out, rej = self.gate({"tropatepine": [
            {"index": 0, "route": "oral", "percent": 76.1},
            {"index": 1, "route": "oral", "percent": 60, "percent_max": 80}]})
        self.assertEqual(out, {})
        self.assertIn("different figures", rej[0])

    def test_quote_must_be_on_the_page(self):
        out, rej = self.gate({"tropatepine": [{"index": 0, "route": "oral", "percent": 76.1}]},
                             page="other text")
        self.assertEqual(out, {})
        self.assertIn("quote not found", rej[0])


class GeneratorTest(unittest.TestCase):
    SRC = [{"corpus": "papers", "page": "x", "quote": LINE0, "provenance": "verified"}]
    SRC_IM = [{"corpus": "papers", "page": "x", "provenance": "verified",
               "quote": "Intramuscular bioavailability is 90%."}]

    def run_rows(self, rows):
        return B.drug_bioavailability("x", _quote_sources, {"drugs": {"x": rows}})

    def test_sorted_in_route_order(self):
        rows = self.run_rows([
            {"route": "intramuscular", "percent": 90, "sources": self.SRC_IM},
            {"route": "oral", "percent": 76.1, "sources": self.SRC}])["bioavailability"]
        self.assertEqual([r["route"] for r in rows], ["oral", "intramuscular"])
        self.assertEqual(B.drug_bioavailability("y", _quote_sources, {"drugs": {}}), {})

    def test_validation(self):
        for bad in ([{"route": "oral", "percent": 76.1, "sources": []}],
                    [{"route": "oral", "percent": 76.1, "sources": self.SRC}] * 2,
                    [{"route": "oral", "percent": 80, "sources": self.SRC}],
                    [{"route": "nasal", "percent": 76.1, "sources": self.SRC}]):
            with self.assertRaises(ValueError):
                self.run_rows(bad)

    def test_cache_is_valid(self):
        if not B.CACHE.exists():
            self.skipTest("no bioavailability cache yet")
        data = json.loads(B.CACHE.read_text(encoding="utf-8"))
        for did in data["drugs"]:
            B.drug_bioavailability(did, _quote_sources, data)


if __name__ == "__main__":
    unittest.main()
