#!/usr/bin/env python
"""Unit tests for the PET / SPECT occupancy pass (kind ``drug_occupancy``): the figure
and unit checks, the fetcher's species filter, the applier's gates and the generator's
validation.

Stdlib ``unittest`` only, hand-built inputs, so it runs on a clone lacking the
gitignored ``data_sources/``::

    python -m unittest discover -t tools/tests -s tools/tests -p test_occupancy.py

Built with the help of Claude Code.
"""
import json
import sys
import unittest
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))

import apply_occupancy as A  # noqa: E402
import fetch_occupancy as F  # noqa: E402
from lib import drugs_io  # noqa: E402
from pipeline.judged import qid, text_of  # noqa: E402
from judged_fixture import fill  # noqa: E402
from data_generators import occupancy as O  # noqa: E402
from data_generators.provenance import _quote_sources  # noqa: E402

ED50 = ("The total daily dose required to provide 50% SERT occupancy was 24.8 mg "
        "SEP-227162 and 14.4 mg ODV.")
AT_DOSE = "At 75 mg/day, venlafaxine occupied 76%-85% of the serotonin transporter."
TARGETS = {"sert", "net", "d2"}
# A modelled figure line and the species attestation line of the same page (the
# diazepam 42312333 shape: the figures name no species, the caveat does).
DIAZ = ("A regimen that reduces GABA-A occupancy linearly would entail 50 mg "
        "(66.9% occupancy) and 24.9 mg (50.2%).")
MONKEY = "The PET imaging data used to model the curve come from non-human primates rather than humans."
DIAZ_NODE = {"target": "gaba_a", "measure": "at_dose", "value": 66.9, "unit": "%",
             "dose": 50, "dose_unit": "mg", "species": "monkey"}


class FigureTest(unittest.TestCase):
    def test_numbers_in_reads_decimal_commas(self):
        self.assertEqual(sorted(O.numbers_in("ED50 of 5,8 mg (range 76-85%)")),
                         [5.8, 76.0, 85.0])
        self.assertEqual(O.numbers_in(None), set())

    def test_units_are_case_sensitive(self):
        self.assertTrue(O.says_unit("nM", "an EC50 of 3 nM"))
        self.assertFalse(O.says_unit("nM", "at 3 nm resolution"))
        self.assertTrue(O.says_unit("mg", AT_DOSE))          # "mg/day" is a dose in mg
        self.assertFalse(O.says_unit("mg", "0.5 mg/kg"))
        self.assertTrue(O.says_unit("mg/kg", "0.5 mg/kg"))
        self.assertFalse(O.says_unit("furlong", AT_DOSE))

    def test_node_error_accepts(self):
        self.assertIsNone(O.node_error({"target": "sert", "measure": "ed50", "value": 14.4,
                                        "unit": "mg"}, ED50, TARGETS))
        self.assertIsNone(O.node_error({"target": "sert", "measure": "at_dose", "value": 76,
                                        "value_max": 85, "unit": "%", "dose": 75,
                                        "dose_unit": "mg", "regimen": "repeated"},
                                       AT_DOSE, TARGETS))

    def test_node_error_rejects(self):
        base = {"target": "sert", "measure": "at_dose", "value": 76, "value_max": 85,
                "unit": "%", "dose": 75, "dose_unit": "mg"}
        cases = {
            "measure 'ki' not in": {"measure": "ki"},
            "unit 'mg' not allowed": {"unit": "mg"},
            "not a modeled": {"target": "sert2"},
            "regimen 'daily'": {"regimen": "daily"},
            "required for at_dose": {"dose": None},
            "dose_unit 'g'": {"dose_unit": "g"},
            "positive numbers": {"value": "76"},
            "value_max must exceed": {"value_max": 70},
            "above 100%": {"value_max": 120},
            "value not written": {"value": 77},
            "dose not written": {"dose": 150},
        }
        for why, patch in cases.items():
            with self.subTest(why=why):
                err = O.node_error({**base, **patch}, AT_DOSE, TARGETS)
                self.assertIsNotNone(err)
                self.assertIn(why, err)
        # The line must state the measure: an at_dose figure is no ED50.
        err = O.node_error({"target": "sert", "measure": "ed50", "value": 75, "unit": "mg"},
                           AT_DOSE, TARGETS)
        self.assertIn("does not state a ed50", err)
        # ...and write the unit: a "50% occupancy" sentence in mg is no ng/mL EC50.
        err = O.node_error({"target": "sert", "measure": "ec50", "value": 14.4,
                            "unit": "ng/mL"}, ED50, TARGETS)
        self.assertIn("does not write the unit 'ng/mL'", err)

    def test_ed50_spelled_concentration_is_an_ec50(self):
        # A paper may call the half-occupancy plasma level an "ED50": still an EC50, since
        # the concentration unit is written in the line.
        line = ("The ED50 value of 5-HTT occupancy was 7.9 mg for dose and 3.7 ng/ml "
                "for plasma concentration.")
        self.assertIsNone(O.node_error({"target": "sert", "measure": "ec50", "value": 3.7,
                                        "unit": "ng/mL"}, line, TARGETS))
        self.assertIsNone(O.node_error({"target": "sert", "measure": "ed50", "value": 7.9,
                                        "unit": "mg"}, line, TARGETS))

    def test_unit_glued_to_number(self):
        self.assertTrue(O.says_unit("mg", "doses of 80 and 160mg achieved"))
        self.assertTrue(O.says_unit("ng/mL", "approximately 10ng/mL"))
        self.assertFalse(O.says_unit("mg", "160 kmg"))

    def test_half_occupancy_wordings(self):
        for line in ("50% SERT occupancy", "50% of maximal D2 occupancy",
                     "to reach 50 % occupancy", "an occupancy of 50%", "the ED50 was",
                     "achieved 50% and 90% occupancy",
                     "associated with 50 % D2/3 receptors occupancy"):
            with self.subTest(line=line):
                self.assertTrue(O.says_measure("ed50", line))
        for line in ("150% occupancy", "50% of patients had high occupancy in striatum"):
            with self.subTest(line=line):
                self.assertFalse(O.says_measure("ed50", line))

    def test_node_key(self):
        self.assertEqual(O.node_key({"target": "sert", "measure": "ed50", "value": 14.4,
                                     "unit": "mg"}), "sert:ed50:14.4mg")
        self.assertEqual(O.node_key({"target": "sert", "measure": "at_dose", "value": 76,
                                     "value_max": 85, "unit": "%", "dose": 75,
                                     "dose_unit": "mg", "regimen": "repeated"}),
                         "sert:at_dose:76-85%@75mg:repeated")
        # A species marker is part of the node's identity: the same figures measured
        # in another species are another claim.
        self.assertEqual(O.node_key(DIAZ_NODE), "gaba_a:at_dose:66.9%@50mg:monkey")

    def test_node_error_species(self):
        # The figures line names no species: the marker needs its own attesting quote.
        err = O.node_error(DIAZ_NODE, DIAZ, None)
        self.assertIn("species", err)
        self.assertIsNone(O.node_error(DIAZ_NODE, DIAZ, None, species_quotes=(MONKEY,)))
        # A closed vocabulary, and an attestation that actually names the species.
        err = O.node_error({**DIAZ_NODE, "species": "dragon"}, DIAZ, None,
                           species_quotes=(MONKEY,))
        self.assertIn("not in", err)
        err = O.node_error(DIAZ_NODE, DIAZ, None,
                           species_quotes=("PET scanning in healthy humans.",))
        self.assertIn("not named", err)

    def test_claim_en_nonhuman_species(self):
        claim = O.claim_en(DIAZ_NODE, "diazepam", "GABA-A")
        self.assertNotIn("human", claim)
        self.assertIn("is estimated to occupy 66.9%", claim)
        # A human marker, or none, keeps the living-human-brain wording.
        self.assertIn("living human brain",
                      O.claim_en({**DIAZ_NODE, "species": "human"}, "diazepam", "GABA-A"))
        bare = {k: v for k, v in DIAZ_NODE.items() if k != "species"}
        self.assertIn("living human brain", O.claim_en(bare, "diazepam", "GABA-A"))


class FetcherSpeciesTest(unittest.TestCase):
    def test_mesh_decides_when_it_names_a_species(self):
        self.assertTrue(F.is_human("1", {"1": ["human", "rat"]}, []))
        self.assertFalse(F.is_human("1", {"1": ["monkey"]}, ["in healthy volunteers"]))

    def test_unindexed_paper_needs_a_human_word(self):
        self.assertTrue(F.is_human("1", {}, ["Twelve healthy volunteers were scanned."]))
        self.assertFalse(F.is_human("1", {}, ["Baboons were scanned twice."]))


class FetcherMetaboliteTest(unittest.TestCase):
    """A roster drug that is also a parent's metabolite borrows the parent's papers
    naming it: the ODV ED50 read by venlafaxine's search belongs to desvenlafaxine."""

    DRUGS = [{"id": "venlafaxine", "name": "Venlafaxine",
              "metabolites": [{"id": "o_desmethylvenlafaxine"}]},
             {"id": "desvenlafaxine", "name": "Desvenlafaxine"}]
    METS = [{"id": "o_desmethylvenlafaxine", "name": "O-desmethylvenlafaxine",
             "drug_id": "desvenlafaxine"}]

    def test_modeled_metabolites(self):
        self.assertEqual(drugs_io.modeled_metabolites(self.DRUGS, self.METS),
                         {"desvenlafaxine": [{"parent": "venlafaxine",
                                              "name": "O-desmethylvenlafaxine"}]})
        self.assertEqual(drugs_io.non_modeled_metabolites(self.DRUGS, self.METS), [])

    def test_borrows_only_papers_naming_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / "1.md").write_text(
                "# SERT occupancy of (R)-(-)-O-desmethylvenlafaxine\npmid: 1\n\n"
                "The dose for 50% SERT occupancy was 14.4 mg for ODV.\n", "utf-8")
            (pages / "2.md").write_text("# Venlafaxine occupancy\npmid: 2\n\n"
                                        "Venlafaxine 75 mg occupied 84% of SERT.\n", "utf-8")
            metas = drugs_io.modeled_metabolites(self.DRUGS, self.METS)
            read = {"venlafaxine": ["1", "2"], "desvenlafaxine": []}
            self.assertEqual(F.borrowed_papers("desvenlafaxine", read, metas, pages), ["1"])
            self.assertEqual(F.borrowed_papers("venlafaxine", read, metas, pages), [])

    def test_name_pattern_is_whole_word(self):
        pat = F.name_pattern("Desmethyldiazepam (nordazepam)")
        self.assertTrue(pat.search("plasma Nordazepam levels"))
        self.assertFalse(pat.search("N-nordazepamine"))


class FetcherFullTextTest(unittest.TestCase):
    """The stored page's open-access full text is offered too, appended after every
    abstract candidate so a judged index into the abstract list never shifts."""

    ABSTRACT = "Venlafaxine 75 mg occupied 84% of SERT."
    FULL = "The occupancy was 66.9% at a dose of 50 mg."
    HEADER = ("# Venlafaxine SERT occupancy\npmid: 1\nsource: europepmc\n\n")

    def page(self, pages, full_text):
        text = self.HEADER + self.ABSTRACT + "\n"
        if full_text is not None:
            text += "\n## Full text (open access, CC BY, PMC1)\n\n" + full_text
        (pages / "1.md").write_text(text, "utf-8")

    def test_fulltext_lines_skips_headings_rows_and_marker_suffix(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            self.page(pages, "### Methods\n" + self.FULL
                      + "\ncell | cell row\nA line without any number.\n\n### Results\nLast line.\n")
            self.assertEqual(F.fulltext_lines("1", pages),
                             [self.FULL, "A line without any number.", "Last line."])
            self.page(pages, None)
            self.assertEqual(F.fulltext_lines("1", pages), [])

    def test_fulltext_candidates_offer_and_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            self.page(pages, self.ABSTRACT + "\n" + self.FULL + "\nNo figure here.\n")
            species = {"1": ["human"]}
            got = F.fulltext_candidates(["1"], species, pages, {("1", self.ABSTRACT)})
            self.assertEqual([c["line"] for c in got], [self.FULL])
            self.assertEqual(got[0]["page"], "1")
            self.assertEqual(got[0]["title"], "Venlafaxine SERT occupancy")
            # A non-human paper offers no full-text line either.
            self.assertEqual(F.fulltext_candidates(["1"], {"1": ["rat"]}, pages), [])

    def test_full_text_append_never_shifts_abstract_indices(self):
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            species = {"1": ["human"]}
            self.page(pages, None)
            before = F.candidates(["1"], species, pages)
            self.page(pages, self.FULL + "\n" + self.ABSTRACT + "\n")
            after = F.candidates(["1"], species, pages)
            after += F.fulltext_candidates(
                ["1"], species, pages, exclude={(c["page"], c["line"]) for c in after})
            self.assertEqual(after[:len(before)], before)
            self.assertEqual([c["line"] for c in after[len(before):]], [self.FULL])


class FakePages:
    def __init__(self, text):
        self.text = text

    def on_page(self, corpus, page, line):
        return line in self.text


class ApplierGateTest(unittest.TestCase):
    OFFERED = {"venlafaxine": {"name": "Venlafaxine", "candidates": [
        {"corpus": "europepmc", "page": "1", "title": "t", "line": AT_DOSE},
        {"corpus": "europepmc", "page": "2", "title": "t", "line": ED50}]}}

    def gate(self, judged, page=AT_DOSE + "\n" + ED50):
        judged = {d: [fill(dict(p), self.OFFERED.get(d, {}).get("candidates", []))
                      for p in ps] for d, ps in judged.items()}
        return A.gate(judged, self.OFFERED, {"venlafaxine", "clozapine"}, FakePages(page),
                      targets=TARGETS)

    PICK = {"index": 0, "target": "sert", "measure": "at_dose", "value": 76,
            "value_max": 85, "unit": "%", "dose": 75, "dose_unit": "mg",
            "regimen": "repeated"}

    def test_accepts_one_node_with_fields_in_order(self):
        out, rej = self.gate({"venlafaxine": [self.PICK, dict(self.PICK)]})
        self.assertEqual(rej, [])
        [node] = out["venlafaxine"]
        self.assertEqual(list(node), ["target", "measure", "value", "value_max", "unit",
                                      "dose", "dose_unit", "regimen", "sources"])
        self.assertEqual(node["sources"], [{"corpus": "europepmc", "page": "1",
                                            "quote": AT_DOSE, "provenance": "verified"}])

    def test_absent_optional_fields_are_dropped(self):
        out, rej = self.gate({"venlafaxine": [{"index": 1, "target": "sert",
                                               "measure": "ed50", "value": 14.4,
                                               "unit": "mg"}]})
        self.assertEqual(rej, [])
        self.assertEqual(list(out["venlafaxine"][0]),
                         ["target", "measure", "value", "unit", "sources"])

    def test_rejections(self):
        out, rej = self.gate({
            "ghost": [self.PICK],
            "clozapine": [self.PICK],
            "venlafaxine": [
                {**self.PICK, "index": 9},
                {**self.PICK, "qid": "deadbeef"},
                {**self.PICK, "value": 77},
                {**self.PICK, "target": "sert2"},
                {"index": 1, "target": "sert", "measure": "ed50", "value": 24.8},
            ]})
        self.assertEqual(out, {})
        joined = "\n".join(rej)
        self.assertEqual(len(rej), 7, joined)
        for why in ("not a dataset drug", "offers no candidate", "not written in the quote",
                    "not a modeled", "unit None"):
            self.assertIn(why, joined)

    def test_quote_must_be_on_the_page(self):
        out, rej = self.gate({"venlafaxine": [self.PICK]}, page="other text")
        self.assertEqual(out, {})
        self.assertIn("quote not found", rej[0])


class ApplierSpeciesTest(unittest.TestCase):
    """A pick carrying a ``species`` marker needs its attestation: ``species_index`` +
    ``species_qid`` resolve to an offered candidate whose line names the species and is
    verbatim on its page; that line becomes the node's ``species_sources``."""

    OFFERED = {"diazepam": {"name": "Diazepam", "candidates": [
        {"corpus": "europepmc", "page": "1", "title": "t", "line": DIAZ},
        {"corpus": "europepmc", "page": "1", "title": "t", "line": MONKEY}]}}
    PICK = {"index": 0, "target": "gaba_a", "measure": "at_dose", "value": 66.9,
            "unit": "%", "dose": 50, "dose_unit": "mg", "species": "monkey",
            "species_index": 1}

    def gate(self, picks, page=DIAZ + "\n" + MONKEY):
        cands = self.OFFERED["diazepam"]["candidates"]
        judged = []
        for p in picks:
            p = fill(dict(p), cands)
            i = p.get("species_index")
            if isinstance(i, int) and 0 <= i < len(cands):
                p.setdefault("species_qid", qid(text_of(cands[i])))
            judged.append(p)
        return A.gate({"diazepam": judged}, self.OFFERED, {"diazepam"},
                      FakePages(page), targets={"gaba_a"})

    def test_accepts_and_attaches_the_attestation(self):
        out, rej = self.gate([self.PICK])
        self.assertEqual(rej, [])
        [node] = out["diazepam"]
        self.assertEqual(node["species"], "monkey")
        self.assertEqual(node["species_sources"],
                         [{"corpus": "europepmc", "page": "1", "quote": MONKEY,
                           "provenance": "verified"}])
        self.assertEqual(node["sources"],
                         [{"corpus": "europepmc", "page": "1", "quote": DIAZ,
                           "provenance": "verified"}])

    def test_rejections(self):
        cases = [
            ({**self.PICK, "species": "rat"}, "not named"),          # line names primates
            ({**self.PICK, "species_qid": "deadbeef"}, "qid mismatch"),
            ({k: v for k, v in self.PICK.items() if k != "species_index"}, "species_index"),
            ({**self.PICK, "species_index": 9, "species_qid": "deadbeef"}, "out of range"),
        ]
        for pick, why in cases:
            with self.subTest(why=why):
                out, rej = self.gate([pick])
                self.assertEqual(out, {})
                self.assertIn(why, "\n".join(rej))
        # The attestation line must be verbatim on its page too.
        out, rej = self.gate([self.PICK], page=DIAZ)
        self.assertEqual(out, {})
        self.assertIn("not found", rej[0])


class GeneratorTest(unittest.TestCase):
    SRC = [{"corpus": "europepmc", "page": "1", "quote": AT_DOSE, "provenance": "verified"}]
    ROW = {"target": "sert", "measure": "at_dose", "value": 76, "value_max": 85,
           "unit": "%", "dose": 75, "dose_unit": "mg"}

    def run_rows(self, rows, targets=TARGETS):
        return O.drug_occupancy("x", _quote_sources, {"drugs": {"x": rows}}, targets)

    def test_emits_sorted(self):
        ed50 = {"target": "net", "measure": "ed50", "value": 14.4, "unit": "mg",
                "sources": [{**self.SRC[0], "quote": ED50}]}
        rows = self.run_rows([{**self.ROW, "sources": self.SRC}, ed50])["occupancy"]
        self.assertEqual([r["target"] for r in rows], ["net", "sert"])
        self.assertEqual(O.drug_occupancy("y", _quote_sources, {"drugs": {}}), {})

    def test_validation(self):
        bad = [
            [{**self.ROW}],                                          # no source
            [{**self.ROW, "value": 77, "sources": self.SRC}],        # drifted hand edit
            [{**self.ROW, "sources": self.SRC}] * 2,                 # duplicate node
            [{**self.ROW, "target": "nope", "sources": self.SRC}],   # unmodeled target
        ]
        for rows in bad:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                self.run_rows(rows)

    def test_species_rows(self):
        src = [{"corpus": "europepmc", "page": "1", "quote": DIAZ, "provenance": "verified"}]
        att = [{"corpus": "europepmc", "page": "1", "quote": MONKEY,
                "provenance": "verified"}]
        row = {**DIAZ_NODE, "sources": src, "species_sources": att}
        [emitted] = self.run_rows([row], targets={"gaba_a"})["occupancy"]
        self.assertEqual(emitted["species"], "monkey")
        self.assertEqual(emitted["species_sources"][0]["quote"], MONKEY)
        # A species marker with no attestation, or an attestation that does not name
        # it, fails the build like a drifted figure does.
        for bad in ([{**DIAZ_NODE, "sources": src}],
                    [{**row, "species_sources": [{**att[0], "quote": "PET in humans."}]}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.run_rows(bad, targets={"gaba_a"})

    def test_committed_cache_validates(self):
        if not O.CACHE.exists():
            self.skipTest("no drug_occupancy.json yet")
        data = json.loads(O.CACHE.read_text(encoding="utf-8"))
        for did in data.get("drugs") or {}:
            O.drug_occupancy(did, _quote_sources, data)


class JudgedCoverageTest(unittest.TestCase):
    """Every drug the committed worklist offers has an explicit decision."""

    def test_every_offered_drug_is_judged(self):
        cache = ROOT / "tools" / "generated_cache"
        wl, judged = cache / "drug_occupancy_worklist.json", cache / "drug_occupancy_judged.json"
        if not judged.exists():
            self.skipTest("no drug_occupancy_judged.json yet")
        worklist = json.loads(wl.read_text(encoding="utf-8"))
        self.assertEqual(A.G.undecided(json.loads(judged.read_text(encoding="utf-8")),
                                       worklist), [])


if __name__ == "__main__":
    unittest.main()
