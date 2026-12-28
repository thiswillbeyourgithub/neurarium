#!/usr/bin/env python
"""Unit tests for tools/sourcing/claim_walk.py's drug-binding claims.

Stdlib ``unittest`` only::

    python -m unittest discover -t tools/tests -s tools/tests -p test_claim_walk.py

The regression guarded here: the drug-binding loop named ``b['action']`` for every
binding with quote sources, so the first affinity-only row carrying sources but no
action (a ceiling or percent-inhibition cell kept as a note, which
``tools/checks/reachability.py`` explicitly allows) crashed the whole generator with
a ``KeyError`` instead of reaching the judge as a claim.

Built with the help of Mistral Vibe.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
import claim_walk as CW  # noqa: E402

QID = "q_test_affinity_only_ceiling"


class AffinityOnlyBindingClaimTest(unittest.TestCase):
    """A ki-less affinity_only binding with sources must walk, not crash."""

    def _walk_with_injected_bindings(self, bindings):
        data = CW.load_emitted()
        quotes = {q["id"]: q for q in CW._jsonl("quotes.jsonl")}
        quotes[QID] = {"id": QID, "corpus": "papers", "page": "yonemura1998",
                       "quote": "Carpipramine Ach: Ki > 1300 nM (boldface)"}
        drug = data["drugs"][0]
        drug["bindings"] = list(drug.get("bindings") or []) + bindings
        return CW.reconstruct_claims(quotes, data)

    def test_ki_less_affinity_only_binding_reaches_the_judge_as_a_claim(self):
        binding = {
            "target": "muscarinic", "affinity_only": True, "tentative": True,
            "note": "Ki > 1300 nM (no displacement at the highest tested concentration)",
            "sources": [{"quote_id": QID}],
        }
        claims, kinds = self._walk_with_injected_bindings([binding])
        mine = claims.get(QID) or []
        self.assertTrue(mine, "the quote produced no claim (KeyError on 'action'?)")
        text = " ".join(mine)
        self.assertIn("affinity-only", text)
        self.assertIn("Ki > 1300 nM", text, "the judge must see what was measured")
        self.assertIn("Muscarinic", text)
        self.assertEqual(kinds.get(QID), "drug_bindings")

    def test_directed_binding_claim_wording_is_unchanged(self):
        # A directed binding next to an affinity-only sibling (the carpipramine
        # shape): the walk must produce BOTH claims and the directed one keeps
        # its wording. Pre-fix the loop read b['action'] on every sourced
        # binding, so the affinity-only sibling crashed the walk with a
        # KeyError; the old single-binding version of this test injected no
        # such sibling and passed pre-fix without pinning anything.
        directed = {"target": "d2", "action": "antagonist",
                    "sources": [{"quote_id": QID}]}
        affinity_only = {
            "target": "muscarinic", "affinity_only": True, "tentative": True,
            "note": "Ki > 1300 nM (no displacement at the highest tested concentration)",
            "sources": [{"quote_id": QID}],
        }
        claims, _ = self._walk_with_injected_bindings([directed, affinity_only])
        text = " ".join(claims.get(QID) or [])
        self.assertIn(" acts on target '", text)
        self.assertIn(" as antagonist", text)
        self.assertIn("affinity-only record on target '", text,
                      "the affinity-only sibling must walk beside the directed one")
        self.assertIn("Muscarinic", text)

    def test_ki_only_binding_places_its_uncertainty_bullets(self):
        # An animal-evidence flag resting on the measured Ki cites the Ki's own
        # quote. A ki-only binding never reaches add(node=b), so without an
        # explicit placement the bullet's citation stays unplaced (site "*") and
        # no judge ever sees it -- check_data then fails it as unjudged.
        binding = {
            "target": "d1", "affinity_only": True,
            "ki": {"median": 24.0, "min": 24.0, "max": 24.0,
                   "n_human": 0, "n_nonhuman": 1,
                   "source": {"quote_id": QID, "pipeline": "page_llm",
                              "provenance": "verified", "value_nm": 24.0, "param": "Ki"}},
            "uncertainty": [{"kind": "animal_evidence", "args": {"species": ["rat"]},
                             "sources": [{"quote_id": QID, "pipeline": "page_llm"}]}],
        }
        claims, _ = self._walk_with_injected_bindings([binding])
        text = " ".join(claims.get(QID) or [])
        self.assertIn("/ki |", text, "the Ki claim itself")
        self.assertIn("/uncertainty[animal_evidence] |", text,
                      "the doubt must reach the judge as its own claim")


class OccupancySpeciesClaimTest(unittest.TestCase):
    """A species-marked occupancy node walks its attestation quote at its own
    ``/species`` site, with the species claim, not the figures claim."""

    QFIG = "q_test_occupancy_figures"
    QSP = "q_test_occupancy_species"

    def _walk(self):
        data = CW.load_emitted()
        quotes = {q["id"]: q for q in CW._jsonl("quotes.jsonl")}
        quotes[self.QFIG] = {"id": self.QFIG, "corpus": "europepmc", "page": "42312333",
                             "quote": "would entail 50 mg (66.9% occupancy)"}
        quotes[self.QSP] = {"id": self.QSP, "corpus": "europepmc", "page": "42312333",
                            "quote": "come from non-human primates rather than humans"}
        drug = data["drugs"][0]
        drug["occupancy"] = [{
            "target": "gaba_a", "measure": "at_dose", "value": 66.9, "unit": "%",
            "dose": 50, "dose_unit": "mg", "species": "monkey",
            "sources": [{"quote_id": self.QFIG}],
            "species_sources": [{"quote_id": self.QSP}],
        }]
        return CW.reconstruct_claims(quotes, data)

    def test_figures_quote_gets_the_main_claim(self):
        claims, kinds = self._walk()
        text = " ".join(claims.get(self.QFIG) or [])
        self.assertIn("occupancy[gaba_a:at_dose:66.9%@50mg:monkey]", text)
        self.assertIn("is estimated to occupy 66.9%", text)
        self.assertNotIn("living human brain", text)
        self.assertEqual(kinds.get(self.QFIG), "drug_occupancy")

    def test_attestation_quote_gets_its_own_species_site(self):
        claims, kinds = self._walk()
        mine = claims.get(self.QSP) or []
        self.assertTrue(mine, "the species attestation produced no claim")
        text = " ".join(mine)
        self.assertIn("/species |", text)
        self.assertIn("marked monkey", text)
        self.assertIn("rather than from humans", text)
        claim = text.split(" | ", 1)[1]
        self.assertNotIn("66.9", claim, "the figures claim does not ride the attestation")
        self.assertNotIn("estimated to occupy", claim)
        self.assertNotIn("PET", claim, "the claim asserts only what an attestation quote can state")
        self.assertEqual(kinds.get(self.QSP), "drug_occupancy")


if __name__ == "__main__":
    unittest.main()
