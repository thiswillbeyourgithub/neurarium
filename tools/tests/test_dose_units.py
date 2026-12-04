#!/usr/bin/env python
"""Unit tests for the dose-unit node kind (``drug_dose_units``, corpus #27 ``bdpm_compo``):
the pure parsers of ``tools/lib/corpora/bdpm_units.py`` and the generator's validation in
``tools/data_generators/dose_units.py``.

Stdlib ``unittest`` only, over hand-written RCP sentences and composition rows, so it runs on
a clone lacking the gitignored ``data_sources/bdpm/`` tree::

    python tools/tests/test_dose_units.py

Built with the help of Claude Code.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from lib.corpora import bdpm_units as U  # noqa: E402
from data_generators import dose_units as DU  # noqa: E402


def line(strength, reference, nature="FT", name="CYAMÉMAZINE", element="comprimé"):
    return {"name": name, "nature": nature, "link": "1", "element": element,
            "strength": strength, "reference": reference}


class AmountTest(unittest.TestCase):
    def test_units_and_decimal_comma(self):
        self.assertEqual(U.amount_mg("37,5 mg"), 37.5)
        self.assertEqual(U.amount_mg("4,0000 g"), 4000.0)
        self.assertEqual(U.amount_mg("500 microgrammes"), 0.5)
        self.assertIsNone(U.amount_mg("40 mg/ml"))

    def test_strength_line_prefers_the_active_moiety(self):
        sa = line("33,8 mg", "un comprimé", nature="SA", name="MALÉATE ACIDE DE LÉVOMÉPROMAZINE")
        ft = line("25 mg", "un comprimé", name="LÉVOMÉPROMAZINE")
        self.assertIs(U.strength_line([sa, ft]), ft)
        self.assertIs(U.strength_line([sa, line("", "un comprimé")]), sa)


class PerTest(unittest.TestCase):
    def test_countable_needs_the_same_noun(self):
        self.assertEqual(U.per_of("comprimé pelliculé sécable", "un comprimé"), "tablet")
        self.assertEqual(U.per_of("gélule à libération prolongée", "une gélule"), "capsule")
        self.assertIsNone(U.per_of("solution buvable en gouttes", "un comprimé"))

    def test_any_oral_solution_with_a_volume_is_a_drop_candidate(self):
        self.assertEqual(U.per_of("solution buvable en gouttes", "100 ml"), "drop")
        self.assertEqual(U.per_of("solution buvable", "100 ml"), "drop")  # Nozinan 4%
        self.assertIsNone(U.per_of("sirop", "100 ml"))


class DropTest(unittest.TestCase):
    NAMES = {"CYAMEMAZINE"}

    def test_drop_phrasings(self):
        cases = {
            "5 gouttes correspondent à 5 mg de cyamémazine.": 1.0,
            "1 goutte = 1 mg de cyamémazine": 1.0,
            "Chaque goutte contient 1 mg de cyamémazine.": 1.0,
            # Haldol: "de la solution buvable" sits between the drop and the verb.
            "chaque goutte de la solution buvable contient 1 mg de cyamémazine.": 1.0,
        }
        for sentence, mg in cases.items():
            self.assertEqual(U.drop_size([sentence], self.NAMES, 40.0)[0], mg, sentence)

    def test_another_substance_or_an_implausible_size_publishes_nothing(self):
        self.assertIsNone(U.drop_size(["Chaque goutte contient 4,8 mg d'éthanol."],
                                      self.NAMES, 40.0))
        # 40 mg/ml at 10 mg a drop would be 4 drops/ml: outside DROPS_PER_ML.
        self.assertIsNone(U.drop_size(["1 goutte = 10 mg de cyamémazine"], self.NAMES, 40.0))

    def test_drops_per_ml_sentence(self):
        found = U.drop_size(["1 ml contient 30 gouttes."], {"DIAZEPAM"}, 10.0)
        self.assertAlmostEqual(found[0], 0.3333, places=4)


class PartsTest(unittest.TestCase):
    def test_rcp_denial_overrides_a_scored_form(self):
        for s in ("La barre de cassure permet seulement de faciliter la prise du comprimé, "
                  "elle ne le divise pas en doses égales.",
                  "Les comprimés ne peuvent pas être divisés.",
                  "Ne pas tenter de diviser le comprimé.",
                  "Le comprimé doit être avalé entier, non mâché, divisé ni écrasé."):
            self.assertEqual(U.parts_of("comprimé sécable", [s]), (1, s))

    def test_rcp_split_sentence_sets_the_parts(self):
        two = "Le comprimé peut être divisé en deux demi-doses."
        four = "Le comprimé peut être divisé en quatre doses égales."
        self.assertEqual(U.parts_of("comprimé", [two]), (2, two))
        self.assertEqual(U.parts_of("comprimé sécable", [four]), (4, four))

    def test_form_decides_when_the_rcp_is_silent(self):
        unrelated = ["En cas d'hémodialyse, la dose quotidienne divisée en deux prises."]
        self.assertEqual(U.parts_of("comprimé pelliculé sécable", unrelated), (2, None))
        self.assertEqual(U.parts_of("comprimé quadrisécable", []), (4, None))
        self.assertEqual(U.parts_of("comprimé pelliculé", []), (1, None))


class ReleaseTest(unittest.TestCase):
    def test_bare_ansm_suffix_reads_as_extended(self):
        self.assertEqual(U.release_of({"denomination": "TERALITHE LI 400 mg",
                                       "form": "comprimé sécable"}), "xr")
        self.assertEqual(U.release_of({"denomination": "TERCIAN 25 mg",
                                       "form": "comprimé pelliculé sécable"}), "ir")


def node(**kw):
    base = {"per": "tablet", "release": "ir", "amount": 25, "unit": "mg", "parts": 2,
            "products": [{"cis": "1", "name": "TERCIAN 25 mg"}],
            "sources": [{"corpus": "bdpm_compo", "page": "1", "quote": "q"}]}
    return {**base, **kw}


def emit(*rows):
    return DU.drug_dose_units("cyamemazine", lambda s, _what: s, {"drugs": {"cyamemazine": list(rows)}})


class GeneratorTest(unittest.TestCase):
    def test_valid_rows_sorted_by_unit_order(self):
        out = emit(node(per="drop", amount=1, parts=1), node())["dose_units"]
        self.assertEqual([n["per"] for n in out], ["tablet", "drop"])

    def test_bad_rows_fail_the_build(self):
        bad = [node(per="ampoule"), node(release="weird"), node(amount=0), node(amount=True),
               node(unit="g"), node(parts=3), node(per="capsule", parts=2), node(products=[]),
               node(sources=[])]
        for row in bad:
            with self.assertRaises((KeyError, ValueError), msg=row):
                emit(row)
        with self.assertRaises(ValueError):
            emit(node(), node())

    def test_no_rows_emits_nothing(self):
        self.assertEqual(emit(), {})

    def test_key_and_claim(self):
        self.assertEqual(DU.node_key(node()), "tablet:ir:25mg/2")
        self.assertEqual(DU.node_key(node(per="capsule", release="xr", amount=37.5, parts=1)),
                         "capsule:xr:37.5mg")
        self.assertIn("scored to split into 2 equal doses", DU.claim_en(node(), "cyamemazine"))


if __name__ == "__main__":
    unittest.main()
