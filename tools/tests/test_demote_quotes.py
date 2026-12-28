#!/usr/bin/env python
"""Unit tests for tools/sourcing/demote_quotes.py.

A flag is not an outcome: while a source a judge rejected is still stored, the node
keeps its green pill and tells the reader a sentence backs a claim it does not. These
cover the three ways that gets resolved (remove, replace, reject a bad replacement) and
the two invariants that make the tool safe to run: it never touches the claim, and it
never silently skips an id it could not reach. The projection caches carry one extra
half (``ProjectionTest``): their sources are additive, so a demoted quote must also
lose the judged pick that would re-apply it.

Built with the help of Claude Code.
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sourcing"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import demote_quotes as D  # noqa: E402
import citation_site as CS  # noqa: E402
import apply_projection_sources as APS  # noqa: E402
from data_generators.quote_table import quote_id  # noqa: E402
from pipeline.judged import qid as text_fingerprint  # noqa: E402
from lib import cache_io  # noqa: E402

STAHL = {"corpus": "stahl", "page": 42, "quote": "A wrong sentence.",
         "provenance": "verified"}


def _run_main(tmp, cache_files, quotes_rows, argv, emitted=None, drugs_rows=None):
    """Run ``demote_quotes.main()`` against a fake cache + data dir; ``(stdout, cache)``.

    ``emitted`` mocks the emitted citation sites (``qid -> {site}``) the hand-edit
    report reads, so a test names the very sites a judge would have been shown.
    ``drugs_rows`` writes a ``drugs_data.jsonl`` the walk reads (and rewrites).
    """
    cache = Path(tmp) / "cache"
    cache.mkdir(exist_ok=True)
    for name, obj in cache_files.items():
        cache_io.write(cache / name, obj)
    data = Path(tmp) / "data"
    data.mkdir(exist_ok=True)
    (data / "quotes.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in quotes_rows), encoding="utf-8")
    drugs = Path(tmp) / "drugs_data.jsonl"
    if drugs_rows is not None:
        drugs.write_text(
            "".join(json.dumps(r) + "\n" for r in drugs_rows), encoding="utf-8")
    out = io.StringIO()
    with mock.patch.object(D, "CACHE", str(cache)), \
            mock.patch.object(D, "DATA", str(data)), \
            mock.patch.object(D, "DRUGS", str(drugs)), \
            mock.patch.object(D, "METABOLITES", str(Path(tmp) / "no.jsonl")), \
            mock.patch.object(D, "emitted_page_dirs", lambda: {}), \
            mock.patch.object(D, "_emitted_citation_sites", lambda qids: emitted or {}), \
            mock.patch.object(sys, "argv", argv), \
            contextlib.redirect_stdout(out):
        D.main()
    return out.getvalue(), cache


def _drug(sources):
    return {"id": "testolol", "categories": ["ssri"], "category_sources": sources}


class DemoteTest(unittest.TestCase):

    def _run(self, tmp, drug, targets, page_text=None):
        """Run the editor over one drug record, returning ``(record, editor)``."""
        pages = {}
        if page_text is not None:
            d = Path(tmp) / "pages"
            d.mkdir(exist_ok=True)
            (d / "42.md").write_text(page_text, encoding="utf-8")
            pages = {"stahl": os.path.relpath(d, D.ROOT)}
        ed = D.Editor(targets, pages)
        row = json.loads(json.dumps(drug))
        return ed.walk(row, "drugs_data.jsonl", (row.get("id"),)), ed

    def test_a_rejected_source_is_removed_and_its_key_with_it(self):
        qid = quote_id(STAHL)
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, _drug([dict(STAHL)]), {qid: {}})
        self.assertEqual(ed.removed, [qid])
        # The key goes, not just its contents: an empty `sources` list would read as
        # "sourced by nothing" rather than as unsourced.
        self.assertNotIn("category_sources", rec)
        # The claim itself is untouched. Demoting a source is not retracting a fact.
        self.assertEqual(rec["categories"], ["ssri"])

    def test_a_sibling_source_survives_the_removal(self):
        qid = quote_id(STAHL)
        other = dict(STAHL, quote="A sentence nobody doubted.")
        with tempfile.TemporaryDirectory() as tmp:
            rec, _ = self._run(tmp, _drug([dict(STAHL), other]), {qid: {}})
        self.assertEqual([s["quote"] for s in rec["category_sources"]], [other["quote"]])

    def test_a_verbatim_replacement_is_written_in_place(self):
        qid = quote_id(STAHL)
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, _drug([dict(STAHL)]),
                                {qid: {"quote": "The better sentence."}},
                                page_text="Preamble. The better sentence. More text.")
        self.assertEqual(ed.replaced, [qid])
        self.assertEqual(rec["category_sources"][0]["quote"], "The better sentence.")

    def test_a_replacement_identical_to_the_rejected_quote_is_a_miss(self):
        # It happens: asked for a better sentence, a model answers with the same one and
        # a note saying the page has nothing else. Writing it back would report a repair
        # while leaving the rejected quote exactly where it was.
        qid = quote_id(STAHL)
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, _drug([dict(STAHL)]),
                                {qid: {"quote": STAHL["quote"]}},
                                page_text="Preamble. A wrong sentence. More text.")
        self.assertEqual(ed.replaced, [])
        self.assertEqual(ed.removed, [qid])
        self.assertNotIn("category_sources", rec)

    def test_a_replacement_that_duplicates_a_sibling_citation_collapses(self):
        # Two quotes cited from one node often failed for the same reason and get
        # repaired with the same sentence. The node then holds one citation twice, which
        # would draw the same pill twice and count a source that is not there.
        qid = quote_id(STAHL)
        other = dict(STAHL, quote="Another wrong sentence.")
        better = "The better sentence."
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(
                tmp, _drug([dict(STAHL), other]),
                {qid: {"quote": better}, quote_id(other): {"quote": better}},
                page_text=f"Preamble. {better} More text.")
            self.assertEqual(sorted(ed.replaced), sorted([qid, quote_id(other)]))
            self.assertEqual([s["quote"] for s in rec["category_sources"]], [better])

    def test_a_replacement_not_on_the_page_is_rejected_not_written(self):
        qid = quote_id(STAHL)
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, _drug([dict(STAHL)]),
                                {qid: {"quote": "A sentence the book never prints."}},
                                page_text="Preamble. The better sentence. More text.")
        self.assertEqual(ed.rejected, [qid], "a paraphrase was written as a real quote")
        # Rejected means removed, not kept: the honest fallback is no source at all.
        self.assertNotIn("category_sources", rec)

    def test_a_site_filter_demotes_one_claim_and_spares_the_others(self):
        # The whole point of the citation site: one sentence can back the binding and
        # not the class, and judged by quote alone it is either kept on a claim it does
        # not support or stripped off one it does.
        qid = quote_id(STAHL)
        drug = {"id": "testolol", "categories": ["ssri"],
                "category_sources": [dict(STAHL)],
                "bindings": [{"target": "sert", "action": "antagonist",
                              "sources": [dict(STAHL)]}]}
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, drug,
                                {qid: {"sites": ["drug:testolol/categories"]}})
        self.assertNotIn("category_sources", rec)
        self.assertEqual(len(rec["bindings"][0]["sources"]), 1,
                         "a citation the verdict did not name lost its source")
        self.assertIn(qid, ed.partial, "a partly demoted quote must keep its stamp")

    def test_a_site_that_matches_nothing_leaves_the_data_alone(self):
        # And it is reported by main(); silently succeeding while changing nothing is
        # the failure mode this whole grammar has to avoid.
        qid = quote_id(STAHL)
        with tempfile.TemporaryDirectory() as tmp:
            rec, ed = self._run(tmp, _drug([dict(STAHL)]),
                                {qid: {"sites": ["drug:testolol/nbn"]}})
        self.assertEqual(ed.removed, [])
        self.assertEqual(len(rec["category_sources"]), 1)
        self.assertEqual(ed.hit_sites, set())

    def test_an_id_that_reaches_nothing_is_reported_not_swallowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, ed = self._run(tmp, _drug([dict(STAHL)]), {"q_notreal": {}})
        self.assertEqual(ed.removed, [])
        self.assertNotIn("q_notreal", ed.seen,
                         "an unreachable id must fall through to the hand-edit report")


class ProjectionTest(unittest.TestCase):
    """The projection caches: sources walked at the node site, picks pruned by
    fingerprint, and the two inexpressible asks (a facet site, a pick rewrite)
    refused loudly rather than silently over-removed."""

    LINE = "This pathway is glutamatergic."
    SRC = {"corpus": "kandel", "page": 1, "quote": LINE, "provenance": "verified"}
    KEPT = {"corpus": "kandel", "page": 2, "quote": "A sentence nobody doubted.",
            "provenance": "verified"}

    def _sources(self):
        return {"projections": {"a_R->b_R": [dict(self.SRC), dict(self.KEPT)],
                                "c_R->d_R": [dict(self.SRC)]}}

    def _judged(self, *keys, fp=None):
        fp = fp or text_fingerprint(self.LINE)
        return {k: {"transmitter": [{"index": 0, "qid": fp}]} for k in keys}

    def _prune(self, tmp, judged, targets, texts):
        path = os.path.join(tmp, "projection_judged.json")
        cache_io.write(path, judged)
        ed = D.Editor(targets, {})
        pruned = D.prune_projection_picks(path, targets, texts, ed)
        with open(path, encoding="utf-8") as fh:
            return pruned, json.load(fh), ed

    def test_the_resolver_addresses_a_source_at_its_pathway(self):
        self.assertEqual(CS.resolve("projection_sources.json", ["projections", "a_R->b_R"]),
                         "projection:a_R->b_R")
        self.assertIsNone(CS.resolve("projection_sources.json", ["projections"]))
        self.assertIsNone(CS.resolve("projection_sources.json", ["other", "a_R->b_R"]))

    def test_a_projection_source_is_removed_and_its_sibling_survives(self):
        qid = quote_id(self.SRC)
        ed = D.Editor({qid: {}}, {})
        data = ed.walk(self._sources(), "projection_sources.json", ())
        self.assertEqual(ed.removed, [qid, qid])
        self.assertEqual([s["quote"] for s in data["projections"]["a_R->b_R"]],
                         [self.KEPT["quote"]])
        # The walk leaves the emptied key (it does not end in `sources`); main() drops
        # the husk, see the integration test below.
        self.assertEqual(data["projections"]["c_R->d_R"], [])

    def test_a_site_filter_demotes_one_pathway_and_spares_the_other(self):
        qid = quote_id(self.SRC)
        ed = D.Editor({qid: {"sites": ["projection:a_R->b_R"]}}, {})
        data = ed.walk(self._sources(), "projection_sources.json", ())
        self.assertEqual([s["quote"] for s in data["projections"]["a_R->b_R"]],
                         [self.KEPT["quote"]])
        self.assertEqual([s["quote"] for s in data["projections"]["c_R->d_R"]],
                         [self.LINE])
        self.assertEqual(ed.hit_sites, {"projection:a_R->b_R"})
        self.assertIn(qid, ed.partial, "a partly demoted quote must keep its stamp")

    def test_a_demoted_quote_prunes_its_pick_on_every_pathway(self):
        qid = quote_id(self.SRC)
        judged = self._judged("a_R->b_R", "c_R->d_R")
        judged["e_R->f_R"] = {"transmitter": [{"index": 0, "qid": "deadbeef"}]}
        with tempfile.TemporaryDirectory() as tmp:
            pruned, after, ed = self._prune(tmp, judged, {qid: {}}, {qid: self.LINE})
        self.assertEqual(pruned, 2)
        self.assertEqual(after, {"e_R->f_R": judged["e_R->f_R"]},
                         "a pick whose fingerprint matches nothing is kept, and the "
                         "keys the prune emptied go with it")
        self.assertIn(qid, ed.seen)

    def test_a_site_narrowed_target_prunes_only_the_named_pathway(self):
        qid = quote_id(self.SRC)
        targets = {qid: {"sites": ["projection:a_R->b_R"]}}
        with tempfile.TemporaryDirectory() as tmp:
            pruned, after, _ = self._prune(tmp, self._judged("a_R->b_R", "c_R->d_R"),
                                           targets, {qid: self.LINE})
        self.assertEqual(pruned, 1)
        self.assertNotIn("a_R->b_R", after)
        self.assertIn("c_R->d_R", after,
                      "the verdict named one pathway; the other keeps its pick")

    def test_a_dry_run_prunes_nothing_on_disk(self):
        qid = quote_id(self.SRC)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "projection_judged.json")
            cache_io.write(path, self._judged("a_R->b_R"))
            before = Path(path).read_text("utf-8")
            pruned = D.prune_projection_picks(path, {qid: {}}, {qid: self.LINE},
                                             D.Editor({qid: {}}, {}), dry_run=True)
            self.assertEqual(pruned, 1)
            self.assertEqual(Path(path).read_text("utf-8"), before)

    def test_a_facet_site_is_refused_and_never_widened(self):
        # A pathway's transmitter / sign citations are derived by word test from its
        # flat source list, so no authoring file addresses the facet: the site is
        # dropped, and the target with it when nothing expressible remains.
        self.assertTrue(CS.is_projection_facet("projection:a_R->b_R/transmitter"))
        self.assertFalse(CS.is_projection_facet("projection:a_R->b_R"))
        self.assertFalse(CS.is_projection_facet("drug:clozapine/categories"))
        qid = quote_id(self.SRC)
        targets = {qid: {"sites": ["projection:a_R->b_R/transmitter"]}}
        refused = D._strip_inexpressible_sites(targets)
        self.assertEqual(refused, [(qid, "projection:a_R->b_R/transmitter")])
        self.assertEqual(targets, {}, "nothing expressible left: the target is dropped")
        targets = {qid: {"sites": ["projection:a_R->b_R/transmitter",
                                   "projection:a_R->b_R"]}}
        D._strip_inexpressible_sites(targets)
        self.assertEqual(targets[qid]["sites"], ["projection:a_R->b_R"])

    def test_a_facet_only_verdict_exits_loudly_through_main(self):
        qid = quote_id(self.SRC)
        argv = ["demote_quotes.py", "--ids", qid,
                "--sites", "projection:a_R->b_R/transmitter"]
        out = io.StringIO()
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit) as cm:
                D.main()
        self.assertIn("[refused]", out.getvalue())
        self.assertIn("nothing expressible left", str(cm.exception.code))

    def test_a_replacement_on_a_projection_source_demotes_instead(self):
        # A pick names its candidate by index into the worklist, so there is no way to
        # rewrite the quote it re-applies: refuse, demote, and let the pick prune (which
        # main() runs for a replacement target too) keep the old text from returning.
        qid = quote_id(self.SRC)
        ed = D.Editor({qid: {"quote": "A better sentence."}}, {})
        data = ed.walk(self._sources(), "projection_sources.json", ())
        self.assertEqual(ed.replaced, [])
        self.assertEqual(ed.removed, [qid, qid])
        self.assertEqual(len(ed.refused), 2)
        self.assertIn("cannot rewrite a projection pick", ed.refused[0])
        self.assertEqual([s["quote"] for s in data["projections"]["a_R->b_R"]],
                         [self.KEPT["quote"]])

    def test_a_demoted_pick_cannot_resurrect_on_the_next_apply(self):
        # The money test: projection_sources.json is additive, so without the prune a
        # rebuilt worklist would re-apply the demoted source and the fixpoint would go
        # red. Apply once (the resurrection path is real), demote through main(), then
        # apply again: nothing may come back.
        fp = text_fingerprint(self.LINE)
        cand = {"corpus": "kandel", "page": 1, "line": self.LINE,
                "attrs": ["transmitter"], "qid": fp}
        worklist = {"projections": {"a_R->b_R": {
            "transmitter": "Glutamate", "sign": None,
            "need": ["transmitter"], "candidates": [cand]}}}
        judged = self._judged("a_R->b_R")
        current = {"a_R->b_R": {"transmitter": "Glutamate", "sign": None}}
        with tempfile.TemporaryDirectory() as tmp:
            pages = Path(tmp) / "pages"
            pages.mkdir()
            (pages / "1.md").write_text(f"Preamble. {self.LINE} More text.",
                                        encoding="utf-8")
            out = {}
            applied, misses = APS.apply(worklist, judged, current, out,
                                        pages={"kandel": pages})
            self.assertEqual((applied, misses), (1, []),
                             "the setup must actually exercise the resurrection path")
            qid = quote_id(out["a_R->b_R"][0])

            stdout, cache = _run_main(
                tmp,
                {"projection_sources.json": {"projections": out},
                 "projection_judged.json": judged},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid])

            after_sources = json.loads((cache / "projection_sources.json")
                                       .read_text("utf-8"))
            self.assertEqual(after_sources["projections"], {},
                             "the emptied pathway key goes with its last source")
            after_judged = json.loads((cache / "projection_judged.json")
                                      .read_text("utf-8"))
            self.assertEqual(after_judged, {}, "the pick is pruned with the source")

            out2 = {}
            applied2, _ = APS.apply(worklist, after_judged, current, out2,
                                    pages={"kandel": pages})
            self.assertEqual(applied2, 0)
            self.assertEqual(out2, {}, "a rebuilt worklist cannot bring it back")


class HandEditReportTest(unittest.TestCase):
    """A demoted quote must not keep a green pill on a citation no machine-writable
    file addresses: the run lists those emitted sites for a hand edit, and says why
    a named site matched nothing (hand-authored vs misspelled)."""

    # The projection fixtures are ProjectionTest's; shared, not copied.
    LINE = ProjectionTest.LINE
    SRC = ProjectionTest.SRC
    KEPT = ProjectionTest.KEPT
    _sources = ProjectionTest._sources

    def test_the_editor_records_every_site_it_reaches(self):
        qid = quote_id(self.SRC)
        ed = D.Editor({qid: {}}, {})
        ed.walk(self._sources(), "projection_sources.json", ())
        self.assertEqual(ed.reached[qid],
                         {"projection:a_R->b_R", "projection:c_R->d_R"})

    def test_a_whole_quote_demotion_reports_its_hand_authored_citations(self):
        # The Kandel p982 case: the quote sits in the cache at one pathway and in
        # hand-authored registries at two others. Demoting it removes the cache
        # citation and must name the two that survive.
        qid = quote_id(self.SRC)
        hand_sites = {"projection:substantia_nigra_R->putamen_R",
                      "projection:substantia_nigra_R->caudate_R"}
        emitted = {qid: {"projection:a_R->b_R"} | hand_sites}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, cache = _run_main(
                tmp,
                {"projection_sources.json": self._sources()},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid],
                emitted=emitted)
            after = json.loads((cache / "projection_sources.json").read_text("utf-8"))
        self.assertIn("[hand-edit]", stdout)
        for site in hand_sites:
            self.assertIn(site, stdout)
        self.assertNotIn("projection:a_R->b_R", stdout,
                         "the reached site was demoted, not left standing")
        self.assertNotIn("live in hand-authored Python", stdout,
                         "a qid the walk reached is not unreachable")
        self.assertEqual([s["quote"] for s in after["projections"]["a_R->b_R"]],
                         [self.KEPT["quote"]])
        self.assertNotIn("c_R->d_R", after["projections"],
                         "the emptied pathway key goes with its last source")

    def test_a_narrowed_verdict_reports_nothing_beyond_its_sites(self):
        # The verdict named one pathway; the quote's other citations (machine or
        # hand-authored) were not rejected and are correctly left alone, unreported.
        qid = quote_id(self.SRC)
        emitted = {qid: {"projection:a_R->b_R", "projection:c_R->d_R",
                         "projection:e_R->f_R"}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, cache = _run_main(
                tmp,
                {"projection_sources.json": self._sources()},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid,
                 "--sites", "projection:a_R->b_R"],
                emitted=emitted)
            after = json.loads((cache / "projection_sources.json").read_text("utf-8"))
        self.assertNotIn("[hand-edit]", stdout)
        self.assertEqual([s["quote"] for s in after["projections"]["c_R->d_R"]],
                         [self.LINE])

    def test_a_missed_site_the_emitted_data_knows_is_hand_authored(self):
        qid = quote_id(self.SRC)
        sources = {"projections": {"a_R->b_R": [dict(self.SRC)]}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(
                tmp, {"projection_sources.json": sources},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid,
                 "--sites", "projection:c_R->d_R"],
                emitted={qid: {"projection:c_R->d_R"}})
        self.assertIn("no machine-writable file addresses them; edit by hand", stdout)
        self.assertNotIn("check the spelling", stdout)

    def test_a_missed_site_the_emitted_data_does_not_know_is_a_spelling(self):
        qid = quote_id(self.SRC)
        sources = {"projections": {"a_R->b_R": [dict(self.SRC)]}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(
                tmp, {"projection_sources.json": sources},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid,
                 "--sites", "projection:c_R->d_R"],
                emitted={})
        self.assertIn("check the spelling", stdout)
        self.assertNotIn("edit by hand", stdout)

    def test_a_quote_nowhere_left_reports_nothing_to_edit(self):
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(tmp, {}, [], ["demote_quotes.py", "--ids", "q-gone"])
        self.assertIn("no longer emitted and in no machine-writable file", stdout)

    @staticmethod
    def _listed(stdout):
        """The site lines of the hand-edit report (4-space indented)."""
        return [l.strip() for l in stdout.splitlines() if l.startswith("    ")]

    def test_a_derived_facet_of_a_reached_pathway_is_not_a_hand_edit(self):
        # A projection facet reads the pathway's flat source list by word test, so
        # demoting the pathway's quote removes the facet on regeneration. Only the
        # citations whose parent the walk could not reach (a hand-authored registry
        # entry, facet included) are listed.
        qid = quote_id(self.SRC)
        emitted = {qid: {"projection:a_R->b_R", "projection:a_R->b_R/transmitter",
                         "projection:c_R->d_R/sign",
                         "projection:substantia_nigra_R->putamen_R",
                         "projection:substantia_nigra_R->putamen_R/transmitter"}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(
                tmp, {"projection_sources.json": self._sources()},
                [{"id": qid, "corpus": "kandel", "page": 1, "quote": self.LINE}],
                ["demote_quotes.py", "--ids", qid], emitted=emitted)
        listed = self._listed(stdout)
        self.assertIn("projection:substantia_nigra_R->putamen_R", listed)
        self.assertIn("projection:substantia_nigra_R->putamen_R/transmitter", listed)
        self.assertNotIn("projection:a_R->b_R", listed)
        self.assertNotIn("projection:a_R->b_R/transmitter", listed)
        self.assertNotIn("projection:c_R->d_R/sign", listed)

    def test_an_enzyme_strength_of_a_reached_row_is_not_a_hand_edit(self):
        # The /strength sub-claim reads the row's own sources, so demoting the row's
        # quote removes it on regeneration. The /uncertainty[] bullet is hand-curated
        # in the CONTRADICTIONS table, not derived, and must still be listed.
        qid = quote_id(STAHL)
        row = {"enzyme": "cyp1a2", "role": "substrate", "sources": [dict(STAHL)]}
        emitted = {qid: {"drug:testolol/enzymes[cyp1a2:substrate]",
                         "drug:testolol/enzymes[cyp1a2:substrate]/strength",
                         "drug:testolol/enzymes[cyp1a2:substrate]/strength"
                         "/uncertainty[contradicted]"}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(
                tmp, {}, [{"id": qid, "corpus": "stahl", "page": 42,
                           "quote": STAHL["quote"]}],
                ["demote_quotes.py", "--ids", qid], emitted=emitted,
                drugs_rows=[{"id": "testolol", "enzymes": [row]}])
        self.assertEqual(self._listed(stdout),
                         ["drug:testolol/enzymes[cyp1a2:substrate]/strength"
                          "/uncertainty[contradicted]"])

    def test_a_formed_by_row_is_hand_authored_not_derived(self):
        # formed_by sources live in METABOLITE_ENZYME_QUOTES, a Python table no walk
        # reaches: even when the metabolite ref's own node site was demoted, the
        # formed_by citation is a separate hand edit and must be listed.
        qid = quote_id(STAHL)
        emitted = {qid: {"drug:testolol/metabolites[nortestolol]",
                         "drug:testolol/metabolites[nortestolol]/formed_by[cyp1a2]"}}
        with tempfile.TemporaryDirectory() as tmp:
            stdout, _ = _run_main(
                tmp, {}, [{"id": qid, "corpus": "stahl", "page": 42,
                           "quote": STAHL["quote"]}],
                ["demote_quotes.py", "--ids", qid], emitted=emitted,
                drugs_rows=[{"id": "testolol", "metabolites": [
                    {"id": "nortestolol", "sources": [dict(STAHL)]}]}])
        self.assertEqual(self._listed(stdout),
                         ["drug:testolol/metabolites[nortestolol]/formed_by[cyp1a2]"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
