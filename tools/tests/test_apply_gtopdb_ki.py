#!/usr/bin/env python
"""Unit tests for tools/sourcing/apply_gtopdb_ki.py's idempotency rollback.

Stdlib ``unittest`` only (no deps), matching the other tests here. Runnable
directly::

    python tools/tests/test_apply_gtopdb_ki.py

pytest-discoverable. ``strip_previous`` is the applier's "undo my own prior
write" step, run over every binding before the merge so a re-run rebuilds rather
than stacks. It has to undo exactly what the script wrote and nothing else: a
hand-authored ``gtopdb_ki`` source cites the same corpus, so telling them apart
by corpus alone quietly deleted furosemide's GABA-A alpha6 citation on every run.

Built with the help of Claude Code.
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "sourcing"))
import apply_gtopdb_ki  # noqa: E402

CORPUS = apply_gtopdb_ki.CORPUS


def _source(quote="a verbatim interaction row"):
    return {"corpus": CORPUS, "page": "furosemide", "quote": quote,
            "provenance": "verified"}


class StripPreviousTest(unittest.TestCase):
    def test_our_direction_write_is_rolled_back(self):
        """The write we DO make: an affinity-only binding given a provisional action
        plus the source that justified it. Both go, so the merge can redo them."""
        binding = {"target": "d2", "action": "agonist", "provisional_action": True,
                   "sources": [_source()]}
        apply_gtopdb_ki.strip_previous(binding)
        self.assertEqual(binding, {"target": "d2", "affinity_only": True})

    def test_hand_authored_source_survives(self):
        """The write we never make: a binding whose direction was authored by hand,
        citing GtoPdb by hand too (no ``provisional_action``). Stripping it would
        drop a real, quote-gated citation and silently downgrade the node."""
        binding = {"target": "gaba_a", "action": "nam", "sources": [_source()]}
        before = {"target": "gaba_a", "action": "nam", "sources": [_source()]}
        apply_gtopdb_ki.strip_previous(binding)
        self.assertEqual(binding, before)

    def test_our_ki_write_is_rolled_back_but_other_sources_stay(self):
        """A Ki we wrote lives under ``ki.source``; it is independent of the
        direction, so rolling it back must not touch a hand-authored ``sources``."""
        binding = {"target": "d3", "action": "agonist", "sources": [_source()],
                   "ki": {"median": 1.0, "source": {"corpus": CORPUS}}}
        apply_gtopdb_ki.strip_previous(binding)
        self.assertNotIn("ki", binding)
        self.assertEqual(binding["sources"], [_source()])
        self.assertEqual(binding["action"], "agonist")

    def test_measured_ki_from_another_corpus_is_kept(self):
        binding = {"target": "sert", "action": "reuptake_inhibitor",
                   "ki": {"median": 1.0, "source": {"corpus": "pdsp_ki"}}}
        apply_gtopdb_ki.strip_previous(binding)
        self.assertIn("ki", binding)

    def test_rollback_removes_only_one_of_two_gtopdb_sources(self):
        """A binding can carry both: one hand-authored citation and the one we
        appended with the direction. Exactly the appended (last) one goes."""
        hand = _source("the hand-picked row")
        ours = _source("the row the applier appended")
        binding = {"target": "d2", "action": "agonist", "provisional_action": True,
                   "sources": [hand, ours]}
        apply_gtopdb_ki.strip_previous(binding)
        self.assertEqual(binding["sources"], [hand])
        self.assertTrue(binding["affinity_only"])


class MetaboliteTest(unittest.TestCase):
    """A non-modeled active metabolite's bindings get the same confirm-only pass."""

    QUOTE = "norfluoxetine at 5-HT2B receptor (HTR2B, Human): Antagonist / Antagonist, pKi 5.3"

    def _run(self, metab_bindings, proposals):
        drugs = [{"id": "fluoxetine", "bindings": [],
                  "metabolites": [{"id": "norfluoxetine"}]}]
        metabs = [{"id": "norfluoxetine", "name": "Norfluoxetine",
                   "bindings": metab_bindings}]
        # A fake page store: the one GtoPdb ligand page, already normalized.
        from lib.quote_match import normalize_for_match
        page = normalize_for_match(self.QUOTE)
        gate = apply_gtopdb_ki.PageGate(
            read=lambda corpus, slug: page if slug == "norfluoxetine" else None)
        tally, _, _ = apply_gtopdb_ki.apply_all(drugs, {}, proposals, gate, metabs)
        return metabs[0]["bindings"], tally

    def _entry(self):
        return {"Norfluoxetine": {"5ht2b": {
            "action": "antagonist",
            "ki": {"median": 5011.87, "min": 5011.87, "max": 5011.87, "param": "pKi"},
            "source": {"corpus": CORPUS, "page": "norfluoxetine", "quote": self.QUOTE,
                       "provenance": "verified"}}}}

    def test_affinity_only_metabolite_binding_gains_direction(self):
        out, tally = self._run([{"target": "5ht2b", "affinity_only": True}], self._entry())
        self.assertEqual(out[0]["action"], "antagonist")
        self.assertNotIn("affinity_only", out[0])
        self.assertEqual(out[0]["ki"]["source"]["corpus"], CORPUS)
        self.assertEqual(tally["metabolite"], 2)

    def test_confirm_only_never_adds_a_metabolite_target(self):
        out, tally = self._run([], self._entry())
        self.assertEqual(out, [])
        self.assertEqual(tally["metabolite"], 0)

    def test_rerun_is_idempotent(self):
        b = [{"target": "5ht2b", "affinity_only": True}]
        out1, _ = self._run(b, self._entry())
        once = copy.deepcopy(out1)
        out2, _ = self._run(out1, self._entry())
        self.assertEqual(out2, once)


class KeyOrderTest(unittest.TestCase):
    """A re-run that changes nothing must not reorder a binding's keys: the strip
    pops and the merge re-adds them, which would move each to the end and rewrite
    the line (drugs_io._in_prior_order fixes the same bug at the record level)."""

    QUOTE = "agomelatine at 5-HT2B receptor (HTR2B, Human): Antagonist / Antagonist, pKi 7.1"

    def _run(self, binding, with_ki=False):
        from lib.quote_match import normalize_for_match
        page = normalize_for_match(self.QUOTE)
        gate = apply_gtopdb_ki.PageGate(
            read=lambda corpus, slug: page if slug == "agomelatine" else None)
        drugs = [{"id": "agomelatine", "bindings": [binding]}]
        entry = {"action": "antagonist",
                 "source": {"corpus": CORPUS, "page": "agomelatine", "quote": self.QUOTE,
                            "provenance": "verified"}}
        if with_ki:
            entry["ki"] = {"median": 79.43, "min": 79.43, "max": 79.43, "param": "pKi"}
        proposals = {"agomelatine": {"5ht2b": entry}}
        apply_gtopdb_ki.apply_all(drugs, proposals, {}, gate)
        return drugs[0]["bindings"][0]

    def test_a_round_tripped_binding_keeps_its_key_order(self):
        # The shape a previous run left: our provisional direction and its citation
        # before a Ki another corpus measured (ki last, as fetch_ki appended it).
        binding = {"target": "5ht2b", "action": "antagonist", "provisional_action": True,
                   "sources": [_source(self.QUOTE)],
                   "ki": {"median": 100.0, "min": 100.0, "max": 100.0,
                          "source": {"corpus": "pdsp_ki", "page": "1"}}}
        before = list(binding.keys())
        out = self._run(binding)
        self.assertEqual(list(out.keys()), before)
        self.assertEqual(out["action"], "antagonist")
        self.assertEqual(out["ki"]["source"]["corpus"], "pdsp_ki")

    def test_a_new_key_lands_last(self):
        # A binding with no Ki gains one: the new key goes last, the existing
        # order is kept.
        binding = {"target": "5ht2b", "action": "antagonist",
                   "sources": [_source(self.QUOTE)]}
        out = self._run(binding, with_ki=True)
        self.assertEqual(list(out.keys()), ["target", "action", "sources", "ki"])
        self.assertEqual(out["ki"]["source"]["corpus"], CORPUS)


if __name__ == "__main__":
    unittest.main()
