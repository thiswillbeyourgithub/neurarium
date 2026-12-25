#!/usr/bin/env python
"""Unit tests for ``tools/sourcing/apply_metabolite_bindings.build_bindings``.

Offline; skipped when ``beautifulsoup4`` is absent (the applier reuses
``fetch_wikipedia_pharmacology``, which imports it at load time)::

    python -m unittest discover -t tools/tests -s tools/tests -p test_apply_metabolite_bindings.py

Built with the help of Claude Code.
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
HAS_BS4 = importlib.util.find_spec("bs4") is not None


def _load():
    spec = importlib.util.spec_from_file_location(
        "apply_metabolite_bindings", ROOT / "tools" / "sourcing" / "apply_metabolite_bindings.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@unittest.skipUnless(HAS_BS4, "beautifulsoup4 not installed")
class CitedCorpusGateTest(unittest.TestCase):
    """A judged pick citing another corpus (a Europe PMC abstract naming the
    transporters the parent's Wikipedia article only calls "monoamine") is gated on
    that page, so the binding keeps a source instead of shipping sourceless (3.114.0)."""

    QUOTE = ("inhibition by its potent metabolites mono-desmethylsibutramine (M1) "
             "and di-desmethylsibutramine (M2).")

    def setUp(self):
        self.m = _load()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pages = Path(tmp.name)
        self.page = pages / "19890256.md"
        self.page.write_text(f"# title\n\nIts effects are mostly attributable to SERT "
                             f"{self.QUOTE}\n", encoding="utf-8")
        # The parent's Wikipedia article never states it, so only the cited page can.
        (pages / "sibutramine.md").write_text("unrelated article text\n", encoding="utf-8")
        gate = self.m.PageGate({"europepmc": pages, "wikipedia_pharm": pages})
        for name, value in (("GATE", gate),
                            ("_pdsp_ki", lambda name, target, owner_id=None: None)):
            patcher = mock.patch.object(self.m, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def build(self, quote):
        warnings = []
        judged = {"bindings": [{"target": "sert", "action": "reuptake_inhibitor",
                                "corpus": "europepmc", "page": "19890256", "quote": quote}]}
        out = self.m.build_bindings("Desmethylsibutramine", {"slug": "sibutramine"},
                                    judged, {"sert"}, warnings.append)
        return out, warnings

    def test_cited_page_quote_is_kept_with_its_corpus(self):
        out, warnings = self.build(self.QUOTE)
        self.assertEqual(warnings, [])
        self.assertEqual(out[0]["sources"], [{"corpus": "europepmc", "page": "19890256",
                                              "quote": self.QUOTE, "provenance": "verified"}])

    def test_quote_absent_from_the_cited_page_is_dropped(self):
        out, warnings = self.build("much greater potency as monoamine reuptake inhibitors")
        self.assertEqual(out, [])
        self.assertIn("europepmc page 19890256", warnings[0])


@unittest.skipUnless(HAS_BS4, "beautifulsoup4 not installed")
class OwnArticleStoredTest(unittest.TestCase):
    """Every ``OWN_ARTICLE`` title must be the stored, post-redirect title. The store names
    a page after the resolved title, so a redirect title ("N-Desmethylclozapine" ->
    ``desmethylclozapine.html``) is found online but silently missed by ``--no-fetch``,
    which then falls back to the parent's article and rewrites the worklist entry."""

    def test_every_own_article_resolves_offline(self):
        import sys
        sys.path.insert(0, str(ROOT / "tools" / "fetch"))
        import fetch_metabolite_bindings as mb
        from lib.corpora import wikipedia as wikistore
        from lib.page_file import page_path
        if not Path(wikistore.RAW_DIR).is_dir():
            self.skipTest("author-side: data_sources/wikipedia/raw/ not on this clone")
        missing = {k: t for k, t in mb.OWN_ARTICLE.items()
                   if not Path(page_path(wikistore.RAW_DIR, wikistore.title_slug(t),
                                         ".html")).exists()}
        self.assertEqual(missing, {})


@unittest.skipUnless(HAS_BS4, "beautifulsoup4 not installed")
class KeepForeignTest(unittest.TestCase):
    """A full re-run keeps what later passes wrote onto this pass's rows.

    It once rebuilt every list from its own worklist + picks only, so re-running it
    dropped mCPP's 5-HT1A partial agonism (a binding-direction pass) and norquetiapine's
    GtoPdb NET Ki.
    """

    def setUp(self):
        self.m = _load()

    def test_a_later_direction_survives(self):
        old = [{"target": "5ht1a", "action": "partial_agonist", "sources": [{"q": 1}],
                "ki": {"median": 222.0, "source": {"corpus": "wikipedia_pharm"}}}]
        new = [{"target": "5ht1a", "affinity_only": True,
                "ki": {"median": 222.0, "source": {"corpus": "wikipedia_pharm"}}}]
        self.assertEqual(self.m.keep_foreign(old, new), old)

    def test_a_foreign_ki_survives_and_an_own_ki_refreshes(self):
        gtop = {"median": 12.0, "source": {"corpus": "gtopdb_ki"}}
        old = [{"target": "net", "action": "reuptake_inhibitor", "ki": gtop},
               {"target": "sert", "affinity_only": True,
                "ki": {"median": 1.0, "source": {"corpus": "pdsp_ki"}}}]
        fresh = {"median": 2.0, "source": {"corpus": "pdsp_ki"}}
        new = [{"target": "net", "action": "reuptake_inhibitor"},
               {"target": "sert", "affinity_only": True, "ki": fresh}]
        got = self.m.keep_foreign(old, new)
        self.assertEqual(got[0]["ki"], gtop)
        self.assertEqual(got[1]["ki"], fresh)

    def test_an_own_action_is_rebuilt(self):
        old = [{"target": "sert", "action": "agonist", "sources": [{"q": 1}]}]
        new = [{"target": "sert", "action": "reuptake_inhibitor", "sources": [{"q": 2}]}]
        self.assertEqual(self.m.keep_foreign(old, new), new)

    def test_an_underivable_target_is_kept_with_a_warning(self):
        """The 2-Oxoquazepam regression: a rebuild once DELETED a target the inputs no
        longer derived (a hand-authored claim, a later pass's row). It now keeps it and
        names it, so retiring a claim is a deliberate hand edit, never a silent wipe."""
        old = [{"target": "nav", "action": "blocker", "sources": [{"q": 1}]},
               {"target": "sert", "affinity_only": True,
                "ki": {"median": 1.0, "source": {"corpus": "pdsp_ki"}}}]
        new = [{"target": "sert", "affinity_only": True,
                "ki": {"median": 2.0, "source": {"corpus": "pdsp_ki"}}}]
        warnings = []
        got = self.m.keep_foreign(old, new, warn=warnings.append, metab_name="Eslicarbazepine")
        self.assertEqual(got[0]["ki"]["median"], 2.0)   # the own Ki refreshes
        self.assertEqual(got[1], old[0])          # the orphan, kept
        self.assertEqual(len(warnings), 1)
        self.assertIn("nav", warnings[0])
        self.assertIn("kept", warnings[0])

    def test_without_warn_an_underivable_target_is_still_dropped(self):
        """The warn parameter is optional: existing callers keep the old merge."""
        old = [{"target": "nav", "action": "blocker"}]
        self.assertEqual(self.m.keep_foreign(old, []), [])


@unittest.skipUnless(HAS_BS4, "beautifulsoup4 not installed")
class NotePickTest(unittest.TestCase):
    """A judged pick with no action but a note keeps a percent-inhibition table cell as
    an affinity claim: the figure rides as a note, the row as its quote source, and no
    fabricated Ki (dextrorphan's 5-HT1B / H1 rows, 3.208.13)."""

    QUOTE = "5-HT 1B / 1D | 54% at 1 μM | Rat"

    def setUp(self):
        self.m = _load()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        pages = Path(tmp.name)
        (pages / "dextrorphan.md").write_text(
            f"# title\n\nSite | Ki (nM) | Species\n{self.QUOTE}\n", encoding="utf-8")
        gate = self.m.PageGate({"wikipedia_pharm": pages})
        for name, value in (("GATE", gate),
                            ("_pdsp_ki", lambda name, target, owner_id=None: None)):
            patcher = mock.patch.object(self.m, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def build(self, pick):
        warnings = []
        out = self.m.build_bindings(
            "Dextrorphan", {"slug": "dextrorphan"},
            {"bindings": [pick]}, {"5ht1b", "h1"}, warnings.append)
        return out, warnings

    def test_a_note_pick_emits_affinity_note_and_gated_source(self):
        note = {"en": "54% inhibition at 1 μM (rat), no Ki stated",
                "fr": "inhibition de 54 % à 1 μM (rat), pas de Ki indiqué"}
        out, warnings = self.build({
            "target": "5ht1b", "note": note, "quote": self.QUOTE,
            "corpus": "wikipedia_pharm", "page": "dextrorphan", "extraction": "code"})
        self.assertEqual(warnings, [])
        self.assertEqual(len(out), 1)
        b = out[0]
        self.assertEqual(b["target"], "5ht1b")
        self.assertTrue(b["affinity_only"])
        self.assertNotIn("action", b)
        self.assertNotIn("ki", b)                 # no fabricated Ki
        self.assertEqual(b["note"], note)
        self.assertEqual(b["sources"], [{
            "corpus": "wikipedia_pharm", "page": "dextrorphan", "extraction": "code",
            "quote": self.QUOTE, "provenance": "verified"}])

    def test_a_pick_with_neither_action_nor_note_is_dropped(self):
        out, warnings = self.build({"target": "5ht1b", "quote": self.QUOTE,
                                    "corpus": "wikipedia_pharm", "page": "dextrorphan"})
        self.assertEqual(out, [])
        self.assertIn("neither an action nor a note", warnings[0])

    def test_a_note_pick_whose_quote_is_not_on_the_page_is_dropped(self):
        out, warnings = self.build({
            "target": "5ht1b", "note": {"en": "x"}, "quote": "not on the page",
            "corpus": "wikipedia_pharm", "page": "dextrorphan"})
        self.assertEqual(out, [])
        self.assertIn("not verbatim", warnings[0])

    def test_an_action_pick_may_carry_a_note(self):
        out, warnings = self.build({
            "target": "h1", "action": "antagonist", "note": {"en": "weak"},
            "quote": self.QUOTE, "corpus": "wikipedia_pharm", "page": "dextrorphan"})
        self.assertEqual(warnings, [])
        self.assertEqual(out[0]["action"], "antagonist")
        self.assertEqual(out[0]["note"], {"en": "weak"})
        self.assertNotIn("affinity_only", out[0])


if __name__ == "__main__":
    unittest.main()
