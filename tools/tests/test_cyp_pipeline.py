#!/usr/bin/env python
"""Unit tests for the ``drug_enzymes`` pipeline's gates and for the data they let through.

Stdlib ``unittest`` only (no deps), matching the other tests here. Runnable directly::

    python tools/tests/test_cyp_pipeline.py

pytest-discoverable.

Two halves, because the pipeline has two kinds of failure. ``GateTest`` drives
``apply_cyp_sources.apply`` over a hand-built worklist with a fake page store, so it runs
on a clone that lacks the gitignored corpora. ``ShippedRowsTest`` reads the committed
caches instead: the rows the old regex passes got wrong are judgements, not code paths,
so the only place to pin them is the data itself.

Built with the help of Claude Code.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))
import apply_cyp_sources as A  # noqa: E402
from judged_fixture import fill  # noqa: E402
import fetch_cyp_worklist as F  # noqa: E402  (tools/fetch joins sys.path via A)

CACHE = ROOT / "tools" / "generated_cache"

# One page per corpus, holding every quote the fixtures cite. `StubGate` below serves it
# for any (corpus, page), normalized, exactly as the real `PageGate.text` does.
PAGE = ("Fluoxetine and paroxetine are both potent inhibitors of CYP2D6 and CYP2C19. "
        "Diazepam undergoes oxidative metabolism by demethylation ( CYP2C9 , 2C19 ). "
        "Inhibits CYP2C9/2C19 . Metabolism | Mainly CYP3A4 / 5 . "
        "It is metabolized by CYP2D6 . It is mainly metabolized by CYP2D6 . "
        "It is metabolized by CYP3A4 and to a lesser extent by CYP2C9 .")


def worklist(*quotes):
    """A one-drug worklist whose candidates are `quotes`, in the given order."""
    return {
        "vocabulary": {
            "enzymes": ["cyp2c9", "cyp2c19", "cyp2d6", "cyp3a4", "cyp3a5"],
            "roles": ["substrate", "inhibitor", "inducer"],
            "strengths": {"substrate": ["major", "minor"],
                          "inhibitor": ["strong", "moderate", "weak"],
                          "inducer": ["strong", "moderate", "weak"]},
        },
        "drugs": {"testdrug": {"name": "Testdrug", "candidates": [
            {"n": i, "corpus": "stahl", "page": 1, "quote": q, "heading": None}
            for i, q in enumerate(quotes)]}},
    }


class StubGate(A.PageGate):
    def __init__(self):
        super().__init__({})

    def text(self, corpus, page):
        return A.normalize_for_match(PAGE)


def judge(work, judged):
    """``judged`` with each row echoing its candidate's qid (rows name it by ``n``)."""
    for drug, rows in judged.items():
        fill(rows, (work["drugs"].get(drug) or {}).get("candidates", []), key="n")
    return judged


def run(work, judged):
    """The gates' verdict: the emitted rows for the one drug, plus the rejection reasons."""
    out, _stats, rejected = A.apply(work, judge(work, judged), StubGate())
    rows = out["stahl"].get("testdrug", [])
    return rows, [line.split("]")[0][1:] for line in rejected]


class GateTest(unittest.TestCase):
    """The five gates between a model's answer and the cache."""

    def test_a_drug_the_worklist_never_offered_is_rejected(self):
        _rows, why = run(worklist("Inhibits CYP2C9/2C19 ."),
                         {"nosuchdrug": [{"n": 0, "enzyme": "cyp2c9", "role": "inhibitor"}]})
        self.assertEqual(why, ["drug not in the worklist"])

    def test_an_index_past_the_end_is_rejected_not_silently_dropped(self):
        _rows, why = run(worklist("Inhibits CYP2C9/2C19 ."),
                         {"testdrug": [{"n": 7, "enzyme": "cyp2c9", "role": "inhibitor"}]})
        self.assertEqual(why, ["candidate index out of range"])

    def test_a_strength_the_role_cannot_take_is_rejected(self):
        # "major"/"minor" rank a substrate; an inhibitor is strong/moderate/weak.
        _rows, why = run(worklist("Inhibits CYP2C9/2C19 ."),
                         {"testdrug": [{"n": 0, "enzyme": "cyp2c9", "role": "inhibitor",
                                        "strength": "major"}]})
        self.assertEqual(why, ["strength not available to this role"])

    def test_the_quote_must_name_the_isoform_the_row_claims(self):
        # The judge answers with an index and an enzyme separately, so this is the only
        # check that stops the two being paired wrongly. Here the sentence writes the
        # second isoform as a bare continuation ("2C19"), which names no enzyme.
        quote = "Diazepam undergoes oxidative metabolism by demethylation ( CYP2C9 , 2C19 ) ."
        rows, why = run(worklist(quote),
                        {"testdrug": [{"n": 0, "enzyme": "cyp2c9", "role": "substrate"},
                                      {"n": 0, "enzyme": "cyp2c19", "role": "substrate"}]})
        self.assertEqual([r["enzyme"] for r in rows], ["cyp2c9"])
        self.assertEqual(why, ["quote does not name the claimed isoform"])

    def test_the_two_shorthands_for_a_pair_do_name_both_isoforms(self):
        # "CYP2C9/2C19" spells the second out and "CYP3A4 / 5" gives only its digit;
        # both are the source naming two enzymes, so neither may be gated away.
        rows, why = run(worklist("Inhibits CYP2C9/2C19 .", "Metabolism | Mainly CYP3A4 / 5 ."),
                        {"testdrug": [{"n": 0, "enzyme": "cyp2c9", "role": "inhibitor"},
                                      {"n": 0, "enzyme": "cyp2c19", "role": "inhibitor"},
                                      {"n": 1, "enzyme": "cyp3a4", "role": "substrate"},
                                      {"n": 1, "enzyme": "cyp3a5", "role": "substrate"}]})
        self.assertEqual(why, [])
        self.assertEqual(len(rows), 4)

    def test_a_quote_the_judge_edited_fails_the_verbatim_gate(self):
        work = worklist("Fluoxetine and paroxetine are potent inhibitors of CYP2D6 .")
        _rows, why = run(work, {"testdrug": [{"n": 0, "enzyme": "cyp2d6",
                                              "role": "inhibitor"}]})
        self.assertEqual(why, ["quote not verbatim on the cited page"])

    def test_the_more_specific_of_two_readings_of_one_pair_wins(self):
        # An article often states a pair twice, plainly and then with a tier. That is one
        # fact at two resolutions, so reading order is no reason to keep the weaker one.
        work = worklist("It is metabolized by CYP2D6 .", "It is mainly metabolized by CYP2D6 .")
        rows, why = run(work, {"testdrug": [
            {"n": 0, "enzyme": "cyp2d6", "role": "substrate"},
            {"n": 1, "enzyme": "cyp2d6", "role": "substrate", "strength": "major"}]})
        self.assertEqual(why, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["strength"], "major")
        self.assertIn("mainly", rows[0]["sources"][0]["quote"])


class KeptStampsTest(unittest.TestCase):
    """A re-run keeps a cited quote's inline ``llm`` stamp: the stamp records the model
    that judged the pick, so re-running under another ``--llm`` must not re-attribute it."""

    WORK = worklist("It is metabolized by CYP2D6 .")
    JUDGED = {"testdrug": [{"n": 0, "enzyme": "cyp2d6", "role": "substrate"}]}
    QUOTE = "It is metabolized by CYP2D6 ."

    def stamp_of(self, kept):
        out, _stats, _rejected = A.apply(self.WORK, judge(self.WORK, dict(self.JUDGED)),
                                         StubGate(), llm="opus", kept_stamps=kept)
        return out["stahl"]["testdrug"][0]["sources"][0]["llm"]

    def test_a_cited_quote_keeps_its_stamp_under_another_llm(self):
        kept = {("stahl", "1", self.QUOTE): "mistral-5-flash"}
        self.assertEqual(self.stamp_of(kept), "mistral-5-flash")

    def test_a_quote_the_caches_do_not_cite_gets_the_run_llm(self):
        self.assertEqual(self.stamp_of({}), "opus")
        kept = {("stahl", "1", "another sentence entirely"): "sonnet"}
        self.assertEqual(self.stamp_of(kept), "opus")


class StrengthPassTest(unittest.TestCase):
    """The tier pass: a second sentence may back a kept row's strength, never change it."""

    WORK = ("It is metabolized by CYP2D6 .", "It is mainly metabolized by CYP2D6 .",
            "It is metabolized by CYP3A4 and to a lesser extent by CYP2C9 .")
    ROLE = {"testdrug": [{"n": 0, "enzyme": "cyp2d6", "role": "substrate",
                          "strength": "major"}]}

    def tier(self, picks):
        work = worklist(*self.WORK)
        out, _stats, rejected = A.apply(work, judge(work, self.ROLE), StubGate(),
                                        strength_judged=judge(work, {"testdrug": picks}))
        rows = out["stahl"]["testdrug"]
        return rows, [line.split("]")[0][1:] for line in rejected]

    def test_a_tier_sentence_rides_the_kept_row_as_an_extra_source(self):
        rows, why = self.tier([{"n": 1, "enzyme": "cyp2d6", "role": "substrate",
                                "strength": "major"}])
        self.assertEqual(why, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual([s["quote"] for s in rows[0]["sources"]],
                         ["It is metabolized by CYP2D6 .",
                          "It is mainly metabolized by CYP2D6 ."])
        # Unstamped: the recheck has to judge it before it can ship.
        self.assertNotIn("llm", rows[0]["sources"][1])

    def test_a_tier_pick_never_changes_the_stored_strength(self):
        rows, why = self.tier([{"n": 2, "enzyme": "cyp2c9", "role": "substrate",
                                "strength": "minor"},
                               {"n": 1, "enzyme": "cyp2d6", "role": "substrate",
                                "strength": "minor"}])
        self.assertEqual(why, ["tier pick restates no kept pair",
                               "tier pick contradicts the stored strength"])
        self.assertEqual(rows[0]["strength"], "major")
        self.assertEqual(len(rows[0]["sources"]), 1)

    def test_a_tier_sentence_must_carry_the_tier_word(self):
        _rows, why = self.tier([{"n": 0, "enzyme": "cyp2d6", "role": "substrate",
                                 "strength": "major"}])
        self.assertEqual(why, ["quote states no tier word"])


def shipped():
    """Every (drug, enzyme, role) triple in the two committed caches."""
    out = set()
    for name in ("drug_enzymes.json", "drug_enzymes_wikipedia.json"):
        for drug, rows in json.loads((CACHE / name).read_text(encoding="utf-8")).items():
            for row in rows:
                out.add((drug, row["enzyme"], row["role"]))
    return out


class ShippedRowsTest(unittest.TestCase):
    """Rows a pattern match got wrong, and rows only a reader can get right."""

    @classmethod
    def setUpClass(cls):
        cls.rows = shipped()

    def test_a_denial_is_not_a_substrate_claim(self):
        # desvenlafaxine's drugbox reads "CYP2C19 , CYP3A4 , ( CYP2D6 is not involved)".
        self.assertNotIn(("desvenlafaxine", "cyp2d6", "substrate"), self.rows)
        self.assertIn(("desvenlafaxine", "cyp2c19", "substrate"), self.rows)

    def test_somebody_elses_inhibitors_are_not_this_drugs_role(self):
        # doxepin's article warns against "taking potent CYP2D6 inhibitors such as
        # fluoxetine": the inhibitor is the co-prescribed drug, not doxepin.
        self.assertNotIn(("doxepin", "cyp2d6", "inhibitor"), self.rows)
        self.assertIn(("doxepin", "cyp2d6", "substrate"), self.rows)

    def test_induction_is_not_inhibition(self):
        # Stahl's topiramate line is "Inhibits CYP2C19 and induces CYP3A4": one verb each.
        self.assertNotIn(("topiramate", "cyp3a4", "inhibitor"), self.rows)
        self.assertIn(("topiramate", "cyp3a4", "inducer"), self.rows)
        self.assertIn(("topiramate", "cyp2c19", "inhibitor"), self.rows)

    def test_a_plural_subject_still_names_this_drug(self):
        # "Bupropion and its metabolites are inhibitors of CYP2D6" and "Both are potent
        # inhibitors of CYP2D6 ... and CYP2C19" (fluoxetine with paroxetine): the claim is
        # about this drug however many subjects the sentence carries.
        self.assertIn(("bupropion", "cyp2d6", "inhibitor"), self.rows)
        self.assertIn(("fluoxetine", "cyp2c19", "inhibitor"), self.rows)

    def test_a_class_that_includes_this_drug_still_names_it(self):
        # "Nitrobenzodiazepines such as nitrazepam ... are metabolically activated by
        # CYP3A4".
        self.assertIn(("nitrazepam", "cyp3a4", "substrate"), self.rows)

    def test_the_contradicted_rows_still_exist_to_be_doubted(self):
        # contradictions.py raises at build time when one of its keys names no row, so a
        # re-judged cache that dropped one would take the flag down with it.
        for key in (("fluoxetine", "cyp3a4", "inhibitor"),
                    ("armodafinil", "cyp1a2", "inducer"),
                    ("modafinil", "cyp2c9", "inhibitor")):
            self.assertIn(key, self.rows)


class SharedGateTest(unittest.TestCase):
    """The two ``prose_gate`` seams this applier relies on beyond ``on_page``."""

    def test_text_distinguishes_a_missing_page_from_a_present_one(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "7.md").write_text("Metabolized  by CYP2D6.", encoding="utf-8")
            gate = A.PageGate({"stahl": Path(tmp)})
            self.assertEqual(gate.text("stahl", 7), A.normalize_for_match("Metabolized by CYP2D6."))
            self.assertIsNone(gate.text("stahl", 8))
            self.assertIsNone(gate.text("wikipedia_pharm", 7))

    def test_add_source_key_dedups_spellings_of_one_sentence(self):
        bucket = [{"quote": "Inhibits  CYP2D6."}]
        self.assertTrue(A.add_source(list(bucket), {"quote": "Inhibits CYP2D6."}))
        self.assertFalse(A.add_source(bucket, {"quote": "Inhibits CYP2D6."},
                                      key=A.normalize_for_match))
        self.assertEqual(len(bucket), 1)


class EuropePmcLegTest(unittest.TestCase):
    """The corpus #17 leg of ``fetch_cyp_worklist``: routed PK pages, offer-everything."""

    PAGE = (
        "# Cenobamate induces CYP3A4 in humans.\n"
        "\n"
        "pmid: 34877801\n"
        "doi: 10.1234/example\n"
        "\n"
        "An abstract sentence naming no isoform at all.\n"
        "The 90% CIs indicated that cenobamate induces the CYP3A4/5 isoenzymes.\n"
        "A reference line PMID: 12345 naming CYP2D6.\n"
        "\n"
        "## Full text (open access, CC BY, PMC1)\n"
        "\n"
        "Co-administration with cenobamate increased CYP2B6 activity in volunteers.\n"
        "The 90% CIs indicated that cenobamate induces the CYP3A4/5 isoenzymes.\n"
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        (Path(self.tmp.name) / "34877801.md").write_text(self.PAGE, encoding="utf-8")

    def candidates(self, pmids=("34877801",)):
        return F.europepmc_candidates(pmids, pages_dir=self.tmp.name)

    def test_offers_isoform_sentences_with_corpus_page_and_heading(self):
        by_quote = {c["quote"]: c for c in self.candidates()}
        pick = by_quote["The 90% CIs indicated that cenobamate induces the CYP3A4/5 isoenzymes."]
        self.assertEqual(pick["corpus"], "europepmc")
        self.assertEqual(pick["page"], "34877801")
        self.assertEqual(pick["heading"], "Cenobamate induces CYP3A4 in humans.")
        body = by_quote["Co-administration with cenobamate increased CYP2B6 activity in volunteers."]
        self.assertEqual(body["heading"], "Full text (open access, CC BY, PMC1)")

    def test_skips_lines_naming_no_isoform_and_reference_lines(self):
        quotes = [c["quote"] for c in self.candidates()]
        self.assertNotIn("An abstract sentence naming no isoform at all.", quotes)
        self.assertFalse(any("PMID" in q for q in quotes))

    def test_a_repeated_sentence_is_offered_once(self):
        quotes = [c["quote"] for c in self.candidates()]
        self.assertEqual(quotes.count(
            "The 90% CIs indicated that cenobamate induces the CYP3A4/5 isoenzymes."), 1)

    def test_a_missing_page_offers_nothing(self):
        self.assertEqual(self.candidates(("99999999",)), [])


class EuropePmcCorpusTest(unittest.TestCase):
    """A judged #17 pick lands in its own corpus cache, gated like every other."""

    def test_a_routed_study_pick_writes_the_europepmc_cache(self):
        work = worklist("It is metabolized by CYP2D6 .")
        work["drugs"]["testdrug"]["candidates"][0].update(corpus="europepmc", page="34877801")
        out, _stats, rejected = A.apply(
            work, judge(work, {"testdrug": [{"n": 0, "enzyme": "cyp2d6", "role": "substrate"}]}),
            StubGate())
        self.assertEqual(rejected, [])
        rows = out["europepmc"].get("testdrug", [])
        self.assertEqual([r["enzyme"] for r in rows], ["cyp2d6"])
        self.assertEqual(rows[0]["sources"][0]["corpus"], "europepmc")
        self.assertEqual(rows[0]["sources"][0]["page"], "34877801")
        self.assertNotIn("testdrug", out["stahl"])


if __name__ == "__main__":
    unittest.main()


class VocabularyTest(unittest.TestCase):
    """The worklist's isoform vocabulary is ENZYMES itself. Regression: a hand-copied
    mirror in fetch_cyp_wikipedia lagged six isoforms behind (CYP1A1, UGT1A1, UGT1A3,
    UGT1A6, UGT2B4, UGT2B10), so no sentence naming them could ever become a row."""

    def setUp(self):
        sys.path.insert(0, str(ROOT / "tools"))
        sys.path.insert(0, str(ROOT / "tools" / "fetch"))

    def test_known_enzymes_is_the_modeled_vocabulary(self):
        from lib.corpora import wikipedia as wikistore
        from data_generators.drugs import ENZYMES
        self.assertEqual(set(wikistore.KNOWN_ENZYMES), set(ENZYMES))

    def test_every_modeled_ugt_isoform_is_read(self):
        import fetch_cyp
        self.assertEqual(fetch_cyp.isoforms("by UGT1A1, UGT1A3 and UGT2B10"),
                         ["ugt1a1", "ugt1a3", "ugt2b10"])

    def test_amidase_and_aldehyde_oxidase_are_read_and_offered(self):
        # Busby 2022 names both routes for metopimazine; before they were modeled no
        # sentence naming them could be offered or pass the quote-must-name gate.
        import fetch_cyp
        amidase = "The formation of MPZA was primarily catalyzed by human liver microsomal amidase."
        ao = "human liver cytosolic aldehyde oxidase (AO) catalyzes the formation of MPZA, in vitro"
        self.assertEqual(fetch_cyp.isoforms(amidase), ["amidase"])
        self.assertEqual(fetch_cyp.isoforms(ao), ["aldehyde_oxidase"])
        self.assertTrue(fetch_cyp.ENZYME_RE.search(amidase))
        self.assertTrue(fetch_cyp.ENZYME_RE.search(ao))
        # The bare "AO" abbreviation is deliberately not matched (stray sentences).
        self.assertEqual(fetch_cyp.isoforms("AO catalyzes the formation"), [])
        self.assertIsNone(fetch_cyp.ENZYME_RE.search("AO catalyzes the formation"))


class EnzymeMergeOrderTest(unittest.TestCase):
    """The corpus priority ``_load_drug_enzymes`` merges by, pinned so a reorder cannot
    slip through silently: Stahl > DailyMed > Europe PMC > Wikipedia (an official label
    or a peer-reviewed study outranks the tertiary article, the Ki-fallback discipline).
    The applier's OUT order must mirror it, because a tier quote rides the first corpus
    holding the pair."""

    ORDER = [("drug_enzymes.json", "stahl"),
             ("drug_enzymes_dailymed.json", "dailymed"),
             ("drug_enzymes_europepmc.json", "europepmc"),
             ("drug_enzymes_wikipedia.json", "wikipedia_pharm")]

    def test_the_applier_out_order_mirrors_the_merge_priority(self):
        self.assertEqual(list(A.OUT), [corpus for _name, corpus in self.ORDER])

    def test_the_first_cache_holding_a_pair_wins(self):
        import generate_data as G
        for keep in range(len(self.ORDER)):
            with self.subTest(dropped=self.ORDER[:keep]):
                with tempfile.TemporaryDirectory() as tmp:
                    d = Path(tmp)
                    for name, corpus in self.ORDER[keep:]:
                        row = {"enzyme": "cyp2d6", "role": "substrate",
                               "sources": [{"corpus": corpus, "page": "p",
                                            "quote": f"q-{corpus}",
                                            "provenance": "verified"}]}
                        (d / name).write_text(json.dumps({"testdrug": [row]}),
                                              encoding="utf-8")
                    merged = G._load_drug_enzymes(cache_dir=d)
                    won = [r for r in merged.get("testdrug", [])
                           if (r["enzyme"], r["role"]) == ("cyp2d6", "substrate")]
                    self.assertEqual(len(won), 1, "the pair must survive exactly once")
                    self.assertEqual(won[0]["sources"][0]["corpus"], self.ORDER[keep][1])
