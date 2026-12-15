#!/usr/bin/env python
"""Unit tests for the diazepam-equivalence pass (kind ``drug_diazepam_equivalent``): the
figure gate, the generator's validation, and the table parsers of the code-read fetcher.

Stdlib ``unittest`` only, hand-built inputs (the two table rows copied verbatim from the
stored Europe PMC pages), so it runs on a clone lacking the gitignored ``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_diazepam_equivalents.py

Built with the help of Claude Code.
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
import fetch_diazepam_equivalents as F  # noqa: E402
from data_generators import diazepam_equivalents as D  # noqa: E402
from data_generators.provenance import _quote_sources  # noqa: E402

# Cloos 2021 (PMID 34331787, Table 5), against 10 mg of diazepam.
CLOOS_ROW = "Alprazolam | 0.5 | 1.00 | 0.25 | 4.00 | 10.00"
CLOOS_IV = "Midazolam (IV) | 5–7.5 | 20.00 | 2.00 | 20.00 | 0.35a"
CLOOS_SCALE = ("Notes: Abbreviations: DDD, defined daily dose; EDD10, approximative "
               "equivalent dose of 10 mg of diazepam (1 EDD10 = 10 mg of diazepam); "
               "UTDmax, usual maximum therapeutic dose.")
# Horowitz 2026 (PMID 42312333, Table 3), against 5 mg.
HOROWITZ_ROW = "Alprazolam | 0.25 mg | 6–12 | 0.25 mg, 0.5 mg | 1 mg/mL | 4.8b"
HOROWITZ_SCALE = ("Diazepam | 5 mg | 20–100 [36–200] | 2 mg, 5 mg, 10 mg | "
                  "2 mg/5 mL | 2.0 (Brouillet et al., 1991; Nair & Jacob, 2016)")


def src(page, quote):
    return [{"corpus": "europepmc", "page": page, "quote": quote,
             "extraction": "code", "provenance": "verified"}]


class FigureGateTest(unittest.TestCase):
    def err(self, quote=CLOOS_ROW, scale=(CLOOS_SCALE,), **node):
        return D.node_error({"route": "oral", "diazepam_mg": 10, **node}, quote, scale)

    def test_accepts_both_tables(self):
        self.assertIsNone(self.err(mg=0.5))
        self.assertIsNone(self.err(HOROWITZ_ROW, (HOROWITZ_SCALE,), mg=0.25,
                                   diazepam_mg=5))
        # A range, and the one route a row marks for itself.
        self.assertIsNone(D.node_error(
            {"route": "intravenous", "mg": 5.0, "mg_max": 7.5, "diazepam_mg": 10},
            CLOOS_IV, (CLOOS_SCALE,)))

    def test_figures_must_be_positive_numbers(self):
        self.assertIn("no mg", self.err())
        self.assertIn("positive numbers", self.err(mg=0))
        self.assertIn("positive numbers", self.err(mg="0.5"))
        self.assertIn("positive numbers", self.err(mg=True))
        self.assertIn("mg_max must exceed mg", D.node_error(
            {"route": "intravenous", "mg": 7.5, "mg_max": 5.0, "diazepam_mg": 10},
            CLOOS_IV, (CLOOS_SCALE,)))

    def test_figures_must_be_written_in_the_row(self):
        self.assertIn("mg not written in the row quote", self.err(mg=0.75))
        self.assertIn("mg_max not written", D.node_error(
            {"route": "intravenous", "mg": 5.0, "mg_max": 8.0, "diazepam_mg": 10},
            CLOOS_IV, (CLOOS_SCALE,)))
        # A decimal comma is read as a point (a French table would write "0,5").
        self.assertIsNone(self.err("Alprazolam | 0,5 | 1,00", mg=0.5))

    def test_reference_dose_must_be_written_beside_diazepam(self):
        self.assertIn("diazepam_mg must be a positive number",
                      self.err(mg=0.5, diazepam_mg=None))
        self.assertIn("diazepam_mg must be a positive number",
                      self.err(mg=0.5, diazepam_mg=0))
        # Written, but in no scale quote: Cloos's note says 10, not 5.
        self.assertIn("not written beside the word diazepam",
                      self.err(HOROWITZ_ROW, (CLOOS_SCALE,), mg=0.25, diazepam_mg=5))
        # The figure is there, the word diazepam is not.
        self.assertIn("not written beside the word diazepam",
                      self.err(mg=0.5, scale=("EDD10, dose of 10 mg of the reference",)))
        self.assertIn("not written beside the word diazepam", self.err(mg=0.5, scale=()))

    def test_route_must_be_known_and_named(self):
        self.assertIn("not in routes.ROUTES", self.err(mg=0.5, route="lungs"))
        self.assertIn("not in routes.ROUTES", self.err(mg=0.5, route=None))
        # An intravenous claim off a row that marks no route.
        self.assertIn("does not name the intravenous route",
                      self.err(mg=0.5, route="intravenous"))
        # The oral default never overrides a row that marks another route.
        self.assertIn("the row names another route than oral", D.node_error(
            {"route": "oral", "mg": 5.0, "mg_max": 7.5, "diazepam_mg": 10},
            CLOOS_IV, (CLOOS_SCALE,)))

    def test_figure_and_claim_wording(self):
        self.assertEqual(D.figure({"mg": 0.5}), "0.5 mg")
        self.assertEqual(D.figure({"mg": 5.0, "mg_max": 7.5}), "5-7.5 mg")
        self.assertEqual(D.claim_en({"mg": 0.5, "diazepam_mg": 10, "route": "oral"},
                                    "Alprazolam"),
                         "0.5 mg of drug Alprazolam is the oral dose equivalent to 10 mg "
                         "of diazepam.")
        self.assertIn("intravenous", D.claim_en(
            {"mg": 5.0, "mg_max": 7.5, "diazepam_mg": 10, "route": "intravenous"},
            "Midazolam"))

    def test_ratio_is_the_published_invariant(self):
        # The two tables disagree on the figure and agree on the strength: 10/0.5 == 5/0.25.
        self.assertEqual(D.ratio({"mg": 0.5, "diazepam_mg": 10}), 20.0)
        self.assertEqual(D.ratio({"mg": 0.25, "diazepam_mg": 5}), 20.0)
        # A range is read at its mid-point.
        self.assertAlmostEqual(D.ratio({"mg": 5.0, "mg_max": 7.5, "diazepam_mg": 10}), 1.6)


class GeneratorTest(unittest.TestCase):
    CLOOS = {"mg": 0.5, "diazepam_mg": 10, "route": "oral",
             "sources": src("34331787", CLOOS_ROW),
             "scale_sources": src("34331787", CLOOS_SCALE)}
    HOROWITZ = {"mg": 0.25, "diazepam_mg": 5, "route": "oral",
                "sources": src("42312333", HOROWITZ_ROW),
                "scale_sources": src("42312333", HOROWITZ_SCALE)}

    def run_rows(self, rows):
        return D.drug_diazepam_equivalents("x", _quote_sources, {"drugs": {"x": rows}})

    def test_emits_both_tables_strongest_reference_last(self):
        rows = self.run_rows([self.CLOOS, self.HOROWITZ])["diazepam_equivalent"]
        self.assertEqual([(r["diazepam_mg"], r["mg"]) for r in rows], [(5, 0.25), (10, 0.5)])
        self.assertEqual(list(rows[0]), ["mg", "diazepam_mg", "route", "sources",
                                         "scale_sources"])
        self.assertEqual(D.drug_diazepam_equivalents("y", _quote_sources, {"drugs": {}}), {})

    def test_route_orders_before_the_reference_dose(self):
        iv = {"mg": 5.0, "mg_max": 7.5, "diazepam_mg": 10, "route": "intravenous",
              "sources": src("34331787", CLOOS_IV),
              "scale_sources": src("34331787", CLOOS_SCALE)}
        rows = self.run_rows([iv, self.CLOOS])["diazepam_equivalent"]
        self.assertEqual([r["route"] for r in rows], ["oral", "intravenous"])
        self.assertEqual(rows[1]["mg_max"], 7.5)

    def test_validation(self):
        for bad, why in (
                ([self.CLOOS, dict(self.CLOOS)], "duplicate"),
                ([dict(self.CLOOS, sources=[])], "no source"),
                ([dict(self.CLOOS, scale_sources=[])], "no scale_sources"),
                ([dict(self.CLOOS, mg=0.75)], "not written"),
                ([dict(self.CLOOS, route="intravenous")], "intravenous route"),
                ([dict(self.CLOOS, diazepam_mg=5)], "beside the word diazepam")):
            with self.assertRaises(ValueError) as cm:
                self.run_rows(bad)
            self.assertIn(why, str(cm.exception))

    def test_cache_is_valid(self):
        if not D.CACHE.exists():
            self.skipTest("no diazepam_equivalents cache yet")
        data = json.loads(D.CACHE.read_text(encoding="utf-8"))
        for did in data["drugs"]:
            D.drug_diazepam_equivalents(did, _quote_sources, data)


PAGE = f"""# Cloos 2021
Some prose.

{F.TABLES[0]['header']} | UTDmax | TD
Group heading | | | | |
{CLOOS_ROW}
{CLOOS_IV}
Bromazepam | 6 | 10.00 | 3.00 | 12.00 | 1.60
Clobazam | Variable | 20.00 | 10.00 | 80.00 | 0.90
{CLOOS_SCALE}
Alprazolam | 99 | 1.00 | 0.25 | 4.00 | 10.00
"""


class FetcherParserTest(unittest.TestCase):
    def test_rows_stop_at_the_notes_line(self):
        rows = F.rows_of(PAGE, F.TABLES[0]["header"])
        self.assertEqual(rows, ["Group heading | | | | |", CLOOS_ROW, CLOOS_IV,
                                "Bromazepam | 6 | 10.00 | 3.00 | 12.00 | 1.60",
                                "Clobazam | Variable | 20.00 | 10.00 | 80.00 | 0.90"])
        self.assertEqual(F.rows_of(PAGE, "No such header"), [])

    def test_scale_line_is_read_whole(self):
        self.assertEqual(F.scale_line(PAGE, F.TABLES[0]["scale"]), CLOOS_SCALE)
        self.assertIsNone(F.scale_line(PAGE, F.TABLES[1]["scale"]))

    def test_cell_route(self):
        self.assertEqual(F.cell_route("Midazolam (IV)"), ("Midazolam", "intravenous"))
        self.assertEqual(F.cell_route("Alprazolam"), ("Alprazolam", "oral"))
        # A parenthesis naming no route is part of the name, not a route marker.
        self.assertEqual(F.cell_route("Alprazolam (XR)"), ("Alprazolam (XR)", "oral"))

    def test_dose_cell(self):
        self.assertEqual(F.dose("0.5"), (0.5, None))
        self.assertEqual(F.dose("5–7.5"), (5.0, 7.5))
        self.assertEqual(F.dose("0.5 mg -1 mg"), (0.5, 1.0))
        for bad in ("Variable", "", "EDD10", "7.5-5", "5-5"):
            self.assertIsNone(F.dose(bad), bad)

    def test_footnote_letter_stripped(self):
        self.assertEqual(F._FOOTNOTE.sub("", "0.35a"), "0.35")
        self.assertEqual(F.dose(F._FOOTNOTE.sub("", "0.35a")), (0.35, None))
        # A unit is not a footnote: "5 mg" keeps its unit, "Clobazam" its last letter.
        self.assertEqual(F._FOOTNOTE.sub("", "Clobazam"), "Clobazam")

HOROWITZ_PAGE = f"""# Horowitz 2026
{F.TABLES[1]['header']} | Equivalent dose | Half-life | Tablets | Liquid | Lipophilicity
{HOROWITZ_SCALE}
{HOROWITZ_ROW}
Cloxazolam | 1 mg | 6–12 | 1 mg | none | 3.0
Notes: Doses are approximate.
"""


class BuildTest(unittest.TestCase):
    """The whole offline read, over two hand-written pages in a temp tree."""

    def build(self, cloos=PAGE, horowitz=HOROWITZ_PAGE):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / f"{F.TABLES[0]['pmid']}.md").write_text(cloos, encoding="utf-8")
            (pages / f"{F.TABLES[1]['pmid']}.md").write_text(horowitz, encoding="utf-8")
            return F.build(pages)

    def test_reads_both_tables(self):
        out = self.build()
        self.assertEqual(out["drugs"]["alprazolam"], [
            {"mg": 0.25, "diazepam_mg": 5, "route": "oral",
             "sources": src("42312333", HOROWITZ_ROW),
             "scale_sources": src("42312333", HOROWITZ_SCALE)},
            {"mg": 0.5, "diazepam_mg": 10, "route": "oral",
             "sources": src("34331787", CLOOS_ROW),
             "scale_sources": src("34331787", CLOOS_SCALE)}])
        self.assertEqual(out["drugs"]["midazolam"][0]["route"], "intravenous")
        # "Clobazam | Variable" writes no dose, the group heading no cells.
        self.assertNotIn("clobazam", out["drugs"])
        # The diazepam row is the scale, never a claim about diazepam.
        self.assertNotIn("diazepam", out["drugs"])
        # A molecule the dataset does not model is reported, never guessed at.
        self.assertEqual(out["skipped"], {"42312333": ["Cloxazolam"]})

    def test_a_missing_page_or_table_stops_the_run(self):
        with self.assertRaises(SystemExit) as cm:
            self.build(cloos="nothing here")
        self.assertIn("no line holding the scale marker", str(cm.exception))
        with self.assertRaises(SystemExit) as cm:
            self.build(cloos=CLOOS_SCALE + "\n")
        self.assertIn("no rows under", str(cm.exception))

    def test_a_parser_slip_fails_here(self):
        # The row speaks of another route than the one the name cell marks: node_error
        # refuses it in the fetcher, so a mis-read table never reaches the cache.
        broken = PAGE.replace(CLOOS_ROW, "Alprazolam | 0.5 | given intravenously | 1.00")
        with self.assertRaises(SystemExit) as cm:
            self.build(cloos=broken)
        self.assertIn("intravenous", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
