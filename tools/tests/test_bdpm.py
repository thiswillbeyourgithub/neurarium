#!/usr/bin/env python
"""Unit tests for the BDPM corpus #16 fetcher join (``tools/lib/corpora/bdpm.py``) and the
French duration parsing it feeds into ``fetch_tmax``.

Stdlib ``unittest`` only, over hand-built table rows, so it runs on a clone that lacks the
gitignored ``data_sources/bdpm/`` tree::

    python tools/tests/test_bdpm.py

Built with the help of Claude Code.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
from lib.corpora import bdpm as B  # noqa: E402
from lib.parse import durations  # noqa: E402


def product(cis, denomination, form="comprimé", route="orale", marketed=True):
    return {"cis": cis, "denomination": denomination, "form": form, "route": route,
            "status": "Autorisation active", "marketed": marketed, "holder": "LAB"}


def sa(name, link="1"):
    return {"name": name, "nature": "SA", "link": link}


class JoinTest(unittest.TestCase):
    def setUp(self):
        self.products = {
            "1": product("1", "SEROPRAM 20 mg, comprimé pelliculé sécable"),
            "2": product("2", "SEROPLEX 10 mg, comprimé pelliculé sécable"),
            "3": product("3", "COMBO 5 mg, comprimé"),
            "4": product("4", "LYSERGIC, granules", form="granules"),
        }
        self.compo = {
            "1": [sa("BROMHYDRATE DE CITALOPRAM"),
                  {"name": "CITALOPRAM BASE", "nature": "FT", "link": "1"}],
            "2": [sa("OXALATE D'ESCITALOPRAM")],
            "3": [sa("CHLORHYDRATE DE CITALOPRAM", "1"), sa("SOMETHING ELSE", "2")],
            "4": [sa("CITALOPRAM POUR PRÉPARATIONS HOMÉOPATHIQUES")],
        }

    def join(self, drug):
        keys = B.drug_keys(drug, {})
        return sorted(p["cis"] for p in B.products_for(drug, keys, self.products, self.compo))

    def test_enantiomer_never_matches_racemate(self):
        """escitalopram's products never join citalopram and vice versa (exact match)."""
        self.assertEqual(self.join({"id": "citalopram", "name": "Citalopram"}), ["1"])
        self.assertEqual(self.join({"id": "escitalopram", "name": "Escitalopram"}), ["2"])

    def test_combination_and_homeopathy_skipped(self):
        """A two-active product (3) and a homeopathic dilution (4) are not the drug."""
        self.assertNotIn("3", self.join({"id": "citalopram", "name": "Citalopram"}))
        self.assertNotIn("4", self.join({"id": "citalopram", "name": "Citalopram"}))

    def test_combination_with_listed_partner_only(self):
        """levodopa + carbidopa joins when the partner is allowed; a third active does not."""
        self.products.update({"5": product("5", "SINEMET 250 mg/25 mg, comprimé"),
                              "6": product("6", "STALEVO, comprimé")})
        self.compo.update({"5": [sa("LÉVODOPA", "1"), sa("CARBIDOPA MONOHYDRATÉE", "2")],
                           "6": [sa("LÉVODOPA", "1"), sa("CARBIDOPA", "2"),
                                 sa("ENTACAPONE", "3")]})
        drug = {"id": "levodopa", "name": "Levodopa"}
        keys = B.drug_keys(drug, {})
        join = lambda partners: sorted(p["cis"] for p in B.products_for(
            drug, keys, self.products, self.compo, partners))
        self.assertEqual(join(()), [])
        self.assertEqual(join(("CARBIDOPA", "BENSERAZIDE")), ["5"])

    def test_benzoate_and_palmitate_are_salts(self):
        """The salt words rizatriptan and paliperidone missed the join on."""
        self.assertEqual(B.molecule_key("BENZOATE DE RIZATRIPTAN")[0], "RIZATRIPTAN")
        self.assertEqual(B.molecule_key("PALMITATE DE PALIPÉRIDONE")[0], "PALIPERIDONE")

    def test_heptahydrate_is_a_salt_word(self):
        """Fosphenytoin's BDPM line missed the join on its hydrate word."""
        self.assertEqual(B.molecule_key("FOSPHÉNYTOÏNE SODIQUE HEPTAHYDRATÉ")[0],
                         "FOSPHENYTOINE")

    def test_stereo_qualified_name_joins_only_by_alias(self):
        """"Methylphenidate (D)" must not reduce to METHYLPHENIDATE (the racemate)."""
        keys = B.drug_keys({"id": "methylphenidate_d", "name": "Methylphenidate (D)"}, {})
        self.assertNotIn("METHYLPHENIDATE", keys)
        self.assertIn("DEXMETHYLPHENIDATE", keys)

    def test_prodrug_ft_line_ignored(self):
        """lisdexamfetamine's FT line (DEXAMFETAMINE) does not make it dexamfetamine."""
        lines = [sa("DIMÉSILATE DE LISDEXAMFÉTAMINE"),
                 {"name": "DEXAMFÉTAMINE", "nature": "FT", "link": "1"}]
        self.assertFalse(B.matches("amphetamine_d", {"DEXAMFETAMINE"}, lines))

    def test_french_suffix_and_inverted_salt(self):
        keys = B.drug_keys({"id": "vigabatrin", "name": "Vigabatrin"}, {})
        self.assertIn("VIGABATRINE", keys)
        self.assertEqual(B.molecule_key("SODIUM (VALPROATE DE)")[0], "VALPROATE")

    def test_acid_salt_word_is_stripped_but_a_named_acid_is_kept(self):
        # Nozinan's tablets were unmatched: "ACIDE" after a counter-ion is part of the salt.
        self.assertEqual(B.molecule_key("MALÉATE ACIDE DE LÉVOMÉPROMAZINE")[0], "LEVOMEPROMAZINE")
        self.assertEqual(B.molecule_key("TRIMIPRAMINE (MALÉATE ACIDE DE)")[0], "TRIMIPRAMINE")
        self.assertEqual(B.molecule_key("ACIDE VALPROÏQUE")[0], "ACIDE VALPROIQUE")


class RankTest(unittest.TestCase):
    def test_prolonged_release_never_supplies_the_ir_rcp(self):
        """An LP product (the Seroquel XR gotcha) is never the representative RCP."""
        keys = {"QUETIAPINE"}
        ps = [product("10", "XEROQUEL LP 50 mg, comprimé à libération prolongée",
                      form="comprimé à libération prolongée"),
              product("11", "QUETIAPINE TEVA 25 mg, comprimé pelliculé"),
              product("12", "XEROQUEL 25 mg, comprimé pelliculé")]
        for p in ps:
            p["substances"] = ["FUMARATE DE QUÉTIAPINE"]
        ranked = [p["cis"] for p, _ in B.rank(ps, keys)]
        self.assertEqual(ranked, ["12", "11"])          # brand first, LP absent

    def test_only_lp_marketed_gives_nothing(self):
        p = product("20", "ZYBAN L.P. 150 mg, comprimé à libération prolongée",
                    form="comprimé à libération prolongée")
        self.assertEqual(B.rank([p], {"BUPROPION"}), [])

    def test_local_route_never_a_fallback(self):
        p = product("30", "ATROPINE ALCON 0,5 POUR CENT, collyre", form="collyre",
                    route="ophtalmique")
        self.assertEqual(B.rank([p], {"ATROPINE"}), [])


class BrandTest(unittest.TestCase):
    """The generic-exclusion rule of ``brand_of``."""

    def brand(self, denomination, subs=("LOPRAZOLAM",), keys=("LOPRAZOLAM",), route="orale"):
        p = product("1", denomination, route=route)
        p["substances"] = list(subs)
        return B.brand_of(p, set(keys))

    def test_brand(self):
        self.assertEqual(self.brand("HAVLANE, comprimé sécable"), "HAVLANE")
        self.assertEqual(self.brand("DEPAKINE CHRONO 500 mg, comprimé",
                                    ("VALPROATE DE SODIUM",), ("VALPROATE",)), "DEPAKINE")

    def test_inn_named_generic(self):
        self.assertIsNone(self.brand("LOPRAZOLAM TEVA 1 mg, comprimé"))
        self.assertIsNone(self.brand("ACIDE VALPROIQUE ARROW 200 mg, comprimé",
                                     ("ACIDE VALPROÏQUE",), ("ACIDE VALPROIQUE",)))
        self.assertIsNone(self.brand("VALPROATE DE SODIUM MYLAN 500 mg",
                                     ("VALPROATE DE SODIUM",), ("VALPROATE",)))

    def test_range_name_and_lab_and_local_route(self):
        self.assertIsNone(self.brand("GRANIONS DE LITHIUM, solution buvable",
                                     ("GLUCONATE DE LITHIUM",), ("LITHIUM",)))
        self.assertIsNone(self.brand("ZOLPI BIOGARAN 10 mg", ("ZOLPIDEM",), ("ZOLPIDEM",)))
        self.assertIsNone(self.brand("LITHIODERM, gel", ("GLUCONATE DE LITHIUM",),
                                     ("LITHIUM",), route="cutanée"))

    def test_display_casing(self):
        self.assertEqual(B.display_brand("DI-HYDAN"), "Di-Hydan")


class FrenchDurationTest(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(durations.durations_in_fr("un Tmax atteint en 1 heure environ"),
                         [{"hours": 1.0}])
        self.assertEqual(durations.durations_in_fr("entre 1,5 et 3 heures"),
                         [{"hours": 1.5, "hours_max": 3.0}])
        self.assertEqual(durations.durations_in_fr("de 15 à 17 heures"),
                         [{"hours": 15.0, "hours_max": 17.0}])

    def test_hours_and_minutes_and_mixed_units(self):
        self.assertEqual(durations.durations_in_fr("environ 1h30 après la prise"),
                         [{"hours": 1.5}])
        self.assertEqual(durations.durations_in_fr("30 min à 1 heure 30 plus tard"),
                         [{"hours": 0.5, "hours_max": 1.5}])

    def test_et_is_a_range_only_after_entre(self):
        """"en 2 et 3 heures respectivement" is venlafaxine's 2 h and ODV's 3 h."""
        self.assertEqual(durations.durations_in_fr("respectivement en 2 et 3 heures"),
                         [{"hours": 2.0}, {"hours": 3.0}])
        self.assertEqual(durations.durations_in_fr("entre 2 et 4 heures"),
                         [{"hours": 2.0, "hours_max": 4.0}])

    def test_bdpm_page_resolves_through_the_registry(self):
        from pipeline.gate import registry_pages
        pages = registry_pages()
        self.assertEqual(pages["bdpm"], ROOT / "data_sources" / "bdpm" / "pages")
        self.assertNotIn("nope", pages)


class BrandApplyTest(unittest.TestCase):
    """``apply_brand_names.apply_bdpm``: code-read brands, gated on the product page."""

    def test_add_skip_and_gate(self):
        import tempfile
        import apply_brand_names as A
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / "1.md").write_text("# HAVLANE, comprimé sécable\ncis: 1\n", "utf-8")
            (pages / "2.md").write_text("# THERALENE 5 mg, comprimé\ncis: 2\n", "utf-8")
            (pages / "3.md").write_text("# OTHER, comprimé\ncis: 3\n", "utf-8")
            drugs = [{"id": "loprazolam", "brands": []},
                     {"id": "alimemazine", "brands": [{"name": "Théralène", "region": "fr",
                                                       "sources": []}]}]
            labels = {"loprazolam": {"brands": [
                          {"name": "Havlane", "quote": "HAVLANE", "cis": "1"},
                          {"name": "Ghost", "quote": "GHOST", "cis": "3"}]},
                      "alimemazine": {"brands": [
                          {"name": "Theralene", "quote": "THERALENE", "cis": "2"}]}}
            touched, added, present, enriched, misses = A.apply_bdpm(drugs, labels, pages)
        self.assertEqual((touched, added, present, enriched, len(misses)), (2, 1, 0, 1, 1))
        self.assertEqual(drugs[0]["brands"], [{
            "name": "Havlane", "region": "fr",
            "sources": [{"corpus": "bdpm", "page": "1", "quote": "HAVLANE",
                         "provenance": "verified", "extraction": "code"}]}])
        # the accent-folded duplicate is not skipped anymore: it gains the product source
        self.assertEqual(drugs[1]["brands"], [{
            "name": "Théralène", "region": "fr",
            "sources": [{"corpus": "bdpm", "page": "2", "quote": "THERALENE",
                         "provenance": "verified", "extraction": "code"}]}])

    def test_bdpm_enrichment_is_idempotent_and_spares_formulations(self):
        import tempfile
        import apply_brand_names as A
        wiki = {"corpus": "wikipedia_fr", "page": "pramipexole", "quote": "Sifrol"}
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / "1.md").write_text("# SIFROL 0,18 mg, comprimé\ncis: 1\n", "utf-8")
            (pages / "2.md").write_text("# SIFROL LP 0,26 mg, comprimé à libération prolongée\ncis: 2\n", "utf-8")
            drugs = [{"id": "pramipexole", "brands": [
                          {"name": "Sifrol", "region": "eu", "sources": [wiki]}]},
                     {"id": "ropinirole", "formulations": [
                          {"release": "ir", "brands": [{"name": "Requip", "sources": []}]}]}]
            labels = {"pramipexole": {"brands": [
                          {"name": "Sifrol", "quote": "SIFROL", "cis": "1"},
                          {"name": "Sifrol", "quote": "SIFROL LP", "cis": "2"}]},
                      "ropinirole": {"brands": [
                          {"name": "Requip", "quote": "REQUIP", "cis": "1"}]}}
            # ropinirole's Requip sits on a formulation, so it is skipped as present
            # before any gate runs; its page is never read
            got = A.apply_bdpm(drugs, labels, pages)
            self.assertEqual(got[:4], (1, 0, 1, 2))
            brand = drugs[0]["brands"][0]
            self.assertEqual(brand["region"], ["eu", "fr"])
            self.assertEqual([s["page"] for s in brand["sources"]], ["pramipexole", "1", "2"])
            self.assertEqual(drugs[1].get("brands"), None)      # nothing added at molecule level
            self.assertEqual(drugs[1]["formulations"][0]["brands"][0]["sources"], [])
            again = A.apply_bdpm(drugs, labels, pages)
            self.assertEqual(again[:4], (0, 0, 3, 0))           # idempotent: all present
            self.assertEqual(len(drugs[0]["brands"][0]["sources"]), 3)

    def test_a_brand_another_drug_holds_is_refused(self):
        # BDPM lists a ketamine product named after esketamine's Spravato: refused, as
        # the French ketamine article's mention of it once leaked onto ketamine.
        import tempfile
        import apply_brand_names as A
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp)
            (pages / "1.md").write_text("# SPRAVATO 28 mg\ncis: 1\n", "utf-8")
            drugs = [{"id": "ketamine", "brands": []},
                     {"id": "esketamine", "formulations": [
                         {"release": "nasal", "brands": [{"name": "Spravato"}]}]}]
            labels = {"ketamine": {"brands": [{"name": "Spravato", "quote": "SPRAVATO",
                                               "cis": "1"}]}}
            touched, added, present, enriched, misses = A.apply_bdpm(drugs, labels, pages)
        self.assertEqual((touched, added, present, enriched), (0, 0, 0, 0))
        self.assertEqual(misses, ["ketamine: 'Spravato' is esketamine's brand"])
        self.assertEqual(A.holders(drugs), {A.brand_key("Spravato"): "esketamine"})

    def test_no_brand_sits_on_two_drugs(self):
        import apply_brand_names as A
        from lib import drugs_io
        seen, clash = {}, []
        for d in drugs_io.load_drugs():
            names = {A.brand_key(b["name"]) for b in [*(d.get("brands") or []),
                     *(b for f in d.get("formulations") or [] for b in f.get("brands") or [])]}
            for k in names:
                if k in seen:
                    clash.append(f"{k}: {seen[k]} and {d['id']}")
                seen.setdefault(k, d["id"])
        self.assertEqual(clash, [])

    def test_brand_key_folds_accents_case_and_spaces(self):
        # French Wikipedia writes Stahl's "Risperdal Consta" as "Risperdalconsta" and
        # "Tranxene" as "Tranxène": both once shipped as a second brand node.
        import apply_brand_names as A
        self.assertEqual(A.brand_key("Risperdal Consta"), A.brand_key("Risperdalconsta"))
        self.assertEqual(A.brand_key("Tranxene"), A.brand_key("Tranxène"))
        self.assertNotEqual(A.brand_key("Risperdal"), A.brand_key("Risperdal Consta"))
        seen = {A.brand_key("Risperdal Consta")}
        self.assertFalse(A.add_brand([], seen, "Risperdalconsta", "fr", {}))

    def test_merge_duplicate_brands_keeps_first_and_unions(self):
        import apply_brand_names as A
        stahl = {"corpus": "stahl", "page": 199, "quote": "Tranxene"}
        wiki = {"corpus": "wikipedia_fr", "page": "cloraz_pate", "quote": "Tranxène"}
        other = {"name": "Tranxilium", "region": "eu", "sources": [wiki]}
        drugs = [{"id": "clorazepate", "brands": [
            {"name": "Tranxene", "region": "na", "sources": [stahl]},
            {"name": "Tranxène", "region": "fr", "sources": [wiki]}, other]}]
        self.assertEqual(A.merge_duplicate_brands(drugs),
                         ["clorazepate: 'Tranxene' <- 'Tranxène'"])
        self.assertEqual(drugs[0]["brands"], [
            {"name": "Tranxene", "region": ["na", "fr"], "sources": [stahl, wiki]}, other])
        self.assertEqual(A.merge_duplicate_brands(drugs), [])   # idempotent

    def test_a_brand_region_may_be_a_list(self):
        from data_generators.provenance import _drug_brands
        got = _drug_brands("x", [{"name": "Tranxene", "region": ["na", "fr"]}])
        self.assertEqual(got[0]["region"], ["na", "fr"])
        for bad in (["na", "xx"], [], ["na", "na"], "xx"):
            with self.assertRaises(ValueError):
                _drug_brands("x", [{"name": "Tranxene", "region": bad}])


class FetchSelectionTest(unittest.TestCase):
    """``fetch_bdpm``: which 5.2 is worth a page, and a local copy standing in for an
    ANSM page that holds no 5.2 (tianeptine, etifoxine, stiripentol, pitolisant were
    skipped before)."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "tools" / "fetch"))
        import fetch_bdpm
        cls.F = fetch_bdpm

    def test_non_breaking_hyphen_half_life_states_pk(self):
        # Stablon's 5.2 writes "demi\u2011vie" (U+2011), which a plain "-" missed.
        self.assertTrue(self.F.states_pk(["une demi\u2011vie terminale courte de 3 h"]))

    def test_bioavailability_or_excretion_line_states_pk(self):
        self.assertTrue(self.F.states_pk(["La biodisponibilité est de 50 %."]))
        self.assertTrue(self.F.states_pk(["il s'élimine principalement par voie urinaire"]))
        # No figure, no route: nothing a pass could read.
        self.assertFalse(self.F.states_pk(["Sans objet.", "La biodisponibilité est bonne."]))
        self.assertFalse(self.F.states_pk(
            ["Les données de pharmacocinétique avec l'alimémazine font défaut."]))

    def test_pk_copy_takes_the_freshest_copy_stating_pk(self):
        html = ('<p class="AmmAnnexeTitre2"><a name="RcpPropPharmacocinetiques"></a>'
                '5.2. Propriétés pharmacocinétiques</p><p>{}</p>'
                '<p class="AmmAnnexeTitre2">5.3. Données de sécurité</p>')
        old = {"html": html.format("La demi-vie est de 3 heures."), "fetched": "2026-01-01"}
        new = {"html": html.format("La demi-vie est de 4 heures."), "fetched": "2026-06-01"}
        empty = {"html": html.format("Sans objet."), "fetched": "2026-12-01"}
        copy, lines = self.F.pk_copy([old, new, empty])
        self.assertIs(copy, new)
        self.assertEqual(lines, ["La demi-vie est de 4 heures."])
        self.assertIsNone(self.F.pk_copy([empty]))

    def test_page_header_names_the_copy(self):
        prod = product("61501691", "DIACOMIT 250 mg, gélule", form="gélule")
        copy = {"fetched": "2026-11-02", "date_source": "data-ema-fetched",
                "copied_from": "justelesRCP data/eu/61501691.html.gz",
                "source": "https://www.ema.europa.eu/x.pdf", "licence": "EMA"}
        text = self.F.page_text(prod, ["Tmax 1,5 heure."], copy)
        self.assertIn("route: orale\n", text)
        self.assertIn("source: https://www.ema.europa.eu/x.pdf\n", text)
        self.assertIn("fetched: 2026-11-02\ndate_source: data-ema-fetched\n", text)
        self.assertTrue(text.endswith("\n\nTmax 1,5 heure.\n"))
        plain = self.F.page_text(prod, ["x"])
        self.assertIn("source: " + B.RCP_URL.format(cis="61501691"), plain)
        self.assertNotIn("copied_from", plain)


class PageHeaderTest(unittest.TestCase):
    """``bdpm.page_header``, shared by the #16 / #24 / #27 page writers: each caller's
    header pinned byte for byte to what its own former copy wrote (the quote gate reads
    these pages, so a drifted header line is a drifted corpus)."""
    URL = "source: https://base-donnees-publique.medicaments.gouv.fr/medicament/61501691/extrait"

    def test_bdpm_52_page(self):
        head = B.page_header("DIACOMIT 250 mg, gélule", "61501691", fetched="2026-11-02",
                             ids=["cis: 61501691", "form: gélule", "route: orale", "holder: LAB"],
                             date_source="file mtime", copied_from="raw/x.html")
        self.assertEqual("\n".join(head), "# DIACOMIT 250 mg, gélule\ncis: 61501691\nform: gélule\n"
                         "route: orale\nholder: LAB\n" + self.URL + "\nfetched: 2026-11-02\n"
                         "date_source: file mtime\ncopied_from: raw/x.html")

    def test_rcp4_page(self):
        sys.path.insert(0, str(ROOT / "tools" / "fetch"))
        import fetch_bdpm_rcp as R
        text = R.page_text({"denomination": "DIACOMIT 250 mg, gélule"}, "61501691", {
            "fetched": "2026-11-02", "date_source": "file mtime", "sections": {"4.2": ["Une gélule."]},
            "copied_from": "neurarium data_sources/bdpm/raw/61501691.html"})
        self.assertEqual(text, "# DIACOMIT 250 mg, gélule\ncis: 61501691\n" + self.URL +
                         "\nfetched: 2026-11-02\ndate_source: file mtime\n"
                         "copied_from: neurarium data_sources/bdpm/raw/61501691.html\n"
                         "licence: Licence Ouverte / Open Licence (Etalab)\n\n"
                         "## 4.2. Posologie et mode d'administration\nUne gélule.\n")
        epar = R.page_text({}, "EMEA-H-C-1", {
            "fetched": "2026-11-02", "date_source": "download date", "licence": "EMA", "sections": {},
            "copied_from": "neurarium data_sources/ema/raw/EMEA-H-C-1.html",
            "ids": ["product: EMEA/H/C/1"], "source": "https://www.ema.europa.eu/y.pdf"})
        self.assertEqual(epar, "# EMEA-H-C-1\nproduct: EMEA/H/C/1\nsource: https://www.ema.europa.eu/y.pdf"
                         "\nfetched: 2026-11-02\ndate_source: download date\n"
                         "copied_from: neurarium data_sources/ema/raw/EMEA-H-C-1.html\nlicence: EMA\n")

    def test_dose_units_page(self):
        # fetch_dose_units stats the composition table at import, so its header is pinned here
        head = B.page_header("DIACOMIT 250 mg, gélule", "61501691", fetched="2026-10-10",
                             copied_from="BDPM tables only", licence=B.LICENCE)
        self.assertEqual("\n".join(head), "# DIACOMIT 250 mg, gélule\ncis: 61501691\n" + self.URL +
                         "\nfetched: 2026-10-10\ncopied_from: BDPM tables only\n"
                         "licence: Licence Ouverte / Open Licence (Etalab)")


if __name__ == "__main__":
    unittest.main()
