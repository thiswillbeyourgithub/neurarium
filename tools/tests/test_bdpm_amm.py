#!/usr/bin/env python
"""Unit tests for the BDPM AMM pass (corpus #28: fetcher selection + applier gates).

Stdlib ``unittest`` only; hand-built product records and a fake page store in a
temp dir, so it runs on a clone lacking the gitignored tables::

    python -m unittest discover -t tools/tests -s tools/tests -p test_bdpm_amm.py

Built with the help of Mistral Vibe.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
import apply_bdpm_amm as A  # noqa: E402
import apply_drug_history as H  # noqa: E402
import fetch_bdpm_amm as F  # noqa: E402
from data_generators import history  # noqa: E402
from pipeline.gate import PageGate  # noqa: E402 (the applier's page gate)
from judged_fixture import refs  # noqa: E402


def product(cis, denomination, amm, marketed=True):
    return {"cis": cis, "denomination": denomination, "form": "comprimé",
            "route": "orale", "status": "Autorisation active", "marketed": marketed,
            "holder": "LAB", "amm": amm}


SERTRALINE = {"id": "sertraline", "name": "Sertraline"}


class SelectTest(unittest.TestCase):
    def test_earliest_amm_wins(self):
        rec = F.first_approval(SERTRALINE, [
            product("62000002", "ZOLOFT 50 mg, comprimé", "15/03/1996"),
            product("62000001", "SERTRALINE TEVA 50 mg, comprimé", "03/07/1998"),
            product("62000003", "ZOLOFT 25 mg, comprimé", ""),
        ])
        self.assertEqual((rec["status"], rec["cis"], rec["year"]),
                         ("found", "62000002", 1996))
        self.assertEqual(rec["quote"], "ZOLOFT 50 mg, comprimé | AMM 15/03/1996")

    def test_tie_breaks_on_the_lower_cis(self):
        rec = F.first_approval(SERTRALINE, [
            product("62000002", "B, comprimé", "15/03/1996"),
            product("62000001", "A, comprimé", "15/03/1996"),
        ])
        self.assertEqual(rec["cis"], "62000001")

    def test_undated_products_give_nothing(self):
        rec = F.first_approval(SERTRALINE, [product("62000001", "A, comprimé", "")])
        self.assertEqual(rec["status"], "none")

    def test_unreadable_date_gives_nothing(self):
        rec = F.first_approval(SERTRALINE, [product("62000001", "A, comprimé", "1996")])
        self.assertEqual(rec["status"], "none")

    def test_roster_combination_is_skipped(self):
        rec = F.first_approval({"id": "x", "name": "Naltrexone + Bupropion"},
                               [product("62000001", "A, comprimé", "15/03/1996")])
        self.assertEqual(rec["status"], "combo")

    def test_withdrawn_product_still_dated(self):
        """An abrogated authorisation still had its AMM: the date counts."""
        p = product("62000001", "A, comprimé", "15/03/1996", marketed=False)
        p["status"] = "Autorisation abrogée"
        self.assertEqual(F.first_approval(SERTRALINE, [p])["year"], 1996)


class ApplyTest(unittest.TestCase):
    QUOTE = "ZOLOFT 50 mg, comprimé | AMM 15/03/1996"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        (Path(self.tmp.name) / "62000002.md").write_text(f"# h\n\n{self.QUOTE}\n", "utf-8")
        self.pages = PageGate({"bdpm_amm": Path(self.tmp.name)})
        self.cache = {"sertraline": {"status": "found", "cis": "62000002",
                                     "date": "15/03/1996", "year": 1996,
                                     "quote": self.QUOTE}}

    def tearDown(self):
        self.tmp.cleanup()

    def test_fills_an_empty_approval_as_a_national_bound(self):
        drugs = [{"id": "sertraline"}]
        filled, _, _ = A.apply(self.cache, drugs, self.pages)
        self.assertEqual(filled, ["sertraline"])
        self.assertEqual(drugs[0]["first_approval"],
                         {"year": 1996, "country": "fr", "agency": "ansm", "national": True,
                          "or_earlier": True})
        self.assertEqual(drugs[0]["first_approval_sources"][0]["extraction"], "code")

    def test_a_bound_never_displaces_another_sources_approval(self):
        """Fill-only: even an earlier French date leaves a foreign claim untouched."""
        for year in (1999, 1996, 1991):
            wiki = {"year": year, "country": "us"}
            drugs = [{"id": "sertraline", "first_approval": dict(wiki),
                      "first_approval_sources": [{"corpus": "wikipedia_pharm"}]}]
            filled, _, skipped = A.apply(self.cache, drugs, self.pages)
            self.assertEqual((filled, drugs[0]["first_approval"]), ([], wiki))
            self.assertEqual(len(skipped), 1)

    def test_quote_must_be_on_page(self):
        self.cache["sertraline"]["quote"] = self.QUOTE.replace("15/03/1996", "15/03/1997")
        drugs = [{"id": "sertraline"}]
        self.assertEqual(A.apply(self.cache, drugs, self.pages)[0], [])

    def test_own_stale_approval_is_cleared(self):
        drugs = [{"id": "sertraline", "first_approval": {"year": 1996},
                  "first_approval_sources": [{"corpus": "bdpm_amm"}]}]
        self.cache["sertraline"] = {"status": "none"}
        self.assertEqual(A.apply(self.cache, drugs, self.pages)[1], ["sertraline"])
        self.assertNotIn("first_approval", drugs[0])


class CoexistTest(unittest.TestCase):
    BOUND = {"year": 1996, "country": "fr", "agency": "ansm", "national": True,
             "or_earlier": True}

    def test_history_applier_keeps_a_bdpm_bound(self):
        """A judged drug with no approval of its own keeps the BDPM bound."""
        drugs = [{"id": "x", "first_approval": dict(self.BOUND),
                  "first_approval_sources": [{"corpus": "bdpm_amm"}]}]
        offered = {"x": {"candidates": [{"corpus": "wikipedia_pharm", "page": "x",
                                         "line": "X was approved in 1990."}]}}
        H.apply({"x": {"approval": None, "withdrawals": []}}, offered, drugs, PageGate({}))
        self.assertEqual(drugs[0]["first_approval"], self.BOUND)

    def test_history_applier_earliest_approval_wins(self):
        """A later Wikipedia year never displaces an earlier BDPM bound; an earlier one does."""
        def run(wiki_year):
            drugs = [{"id": "x", "first_approval": dict(self.BOUND),
                      "first_approval_sources": [{"corpus": "bdpm_amm"}]}]
            line = f"X was approved in {wiki_year}."
            gate = PageGate({})
            gate.on_page = lambda corpus, page, quote: True
            offered = {"x": {"candidates": [{"corpus": "wikipedia_pharm", "page": "x",
                                             "line": line}]}}
            H.apply({"x": {"approval": refs(offered["x"]["candidates"], 0)[0] | {"year": wiki_year},
                           "withdrawals": []}},
                    offered, drugs, gate)
            return drugs[0]["first_approval"]

        self.assertEqual(run(1999), self.BOUND)
        self.assertEqual(run(1991), {"year": 1991})

    def test_or_earlier_needs_a_country(self):
        with self.assertRaises(ValueError):
            history.drug_history({"id": "x", "first_approval": {"year": 1996,
                                                                "or_earlier": True}})
        out = history.drug_history({"id": "x", "first_approval": {
            "year": 1996, "country": "fr", "or_earlier": True}})
        self.assertTrue(out["first_approval"]["or_earlier"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
