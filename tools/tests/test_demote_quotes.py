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

            cache = Path(tmp) / "cache"
            cache.mkdir()
            cache_io.write(cache / "projection_sources.json", {"projections": out})
            cache_io.write(cache / "projection_judged.json", judged)
            data = Path(tmp) / "data"
            data.mkdir()
            (data / "quotes.jsonl").write_text(
                json.dumps({"id": qid, "corpus": "kandel", "page": 1,
                            "quote": self.LINE}) + "\n", encoding="utf-8")
            argv = ["demote_quotes.py", "--ids", qid]
            with mock.patch.object(D, "CACHE", str(cache)), \
                    mock.patch.object(D, "DATA", str(data)), \
                    mock.patch.object(D, "DRUGS", str(Path(tmp) / "none.jsonl")), \
                    mock.patch.object(D, "METABOLITES", str(Path(tmp) / "no.jsonl")), \
                    mock.patch.object(D, "emitted_page_dirs", lambda: {}), \
                    mock.patch.object(sys, "argv", argv), \
                    contextlib.redirect_stdout(io.StringIO()):
                D.main()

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


if __name__ == "__main__":
    unittest.main(verbosity=2)
