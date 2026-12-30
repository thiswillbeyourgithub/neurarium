"""``drug_food_interactions``: the vocabulary gate and its noise, the fetcher's filters,
the applier's gate and the generator's validation.

Run: ``python -m unittest discover -s tools/tests -t tools/tests -p test_food_interactions.py``
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "fetch"))
sys.path.insert(0, str(TOOLS / "sourcing"))
from data_generators import food_interactions as F  # noqa: E402
from data_generators.drug_effects import DrugEffectKind  # noqa: E402
import fetch_food_interactions as W  # noqa: E402
import apply_food_interactions as A  # noqa: E402
from pipeline.judged import qid  # noqa: E402


class VocabularyTest(unittest.TestCase):
    def test_food_word_and_consequence_both_needed(self):
        self.assertTrue(F.says("grapefruit_avoid", "Éviter la consommation de jus de pamplemousse."))
        self.assertTrue(F.says("grapefruit_raises",
                               "Grapefruit juice increases plasma concentrations of buspirone."))
        self.assertFalse(F.says("grapefruit_raises", "Éviter le jus de pamplemousse."))
        self.assertTrue(F.says("tyramine_hypertensive",
                               "Tyramine-rich foods can provoke a hypertensive crisis."))
        self.assertFalse(F.says("tyramine_hypertensive", "Une hypertension a été rapportée."))

    def test_noise_is_struck_before_reading(self):
        # An excipient, a lab test, a salt and a disorder share a food word but state no effect.
        self.assertFalse(F.named("Excipient : alcool benzylique, saccharose."))
        self.assertFalse(F.named("Increases in fasting glucose were reported."))
        self.assertFalse(F.named("The sodium salt is more soluble and absorption increases."))
        self.assertFalse(F.named("Approved to treat alcohol use disorder, reducing relapse."))

    def test_named_lists_effect_ids(self):
        self.assertEqual(F.named("La prise d'alcool est déconseillée pendant le traitement."),
                         ["alcohol_avoid"])

    def test_every_effect_is_grouped_under_a_food(self):
        self.assertEqual({e["group"] for e in F.EFFECTS.values()}, set(F.FOODS))
        self.assertEqual(set(F.FOODS), set(F.FOOD_PATTERNS))

    def test_alcohol_word_needs_its_own_boundary(self):
        # "[ée]thanol" without a leading boundary matched inside "methanol", and the
        # POTENTIATE "additi" matched lab "addition of ethanol" and discourse
        # "In addition,"; none of these states an alcohol effect.
        for line in (
                "The milk specimens were stabilized by the addition of ethanol to a final concentration of 10% (v/v).",
                "The reactions were terminated by the addition of chilled acetonitrile: methanol, 90:10, (v/v).",
                "All metabolic reactions were terminated by the addition of chilled organic solvent (acetonitrile:ethanol 90:10, v/v).",
                "In addition, alcohol also inhibits the activity of NMDA receptors (NMDARs).",
                "In addition to opioids, naltrexone blocks the rewarding effects.",
                "Additionally, ethanol was used as a solvent in the assay.",
                "The methanol extract was evaporated."):
            self.assertEqual([e for e in F.named(line) if e.startswith("alcohol")], [], line)

    def test_genuine_alcohol_lines_still_named(self):
        for line, effect in (
                ("Alcohol increases the sedative effects of this drug.", "alcohol_potentiates"),
                ("L'alcool majore les effets s\u00e9datifs de la mol\u00e9cule.", "alcohol_potentiates"),
                ("Additive CNS effects may occur with alcohol.", "alcohol_potentiates"),
                ("Des effets additifs sont attendus avec l'alcool.", "alcohol_potentiates"),
                ("An additional sedative effect is seen when combined with alcohol.", "alcohol_potentiates"),
                ("Ethanol may potentiate the sedation.", "alcohol_potentiates"),
                ("Avoid alcohol while taking this medication.", "alcohol_avoid"),
                ("La consommation d'alcool est d\u00e9conseill\u00e9e pendant le traitement.", "alcohol_avoid"),
                ("No interaction with alcohol was found.", "alcohol_no_effect")):
            self.assertIn(effect, F.named(line), line)


class NoEffectIsAFindingTest(unittest.TestCase):
    """A "no effect" node needs a measured finding: 28 drugs carried meal_no_effect backed
    only by "may be taken with or without food", which is a dosing instruction (lasmiditan's
    label says it and measures a 19-22% rise)."""

    def test_a_dosing_instruction_is_not_a_finding(self):
        for line in ("Les comprimés peuvent être pris au cours ou en dehors des repas.",
                     "La fluoxétine peut être administrée pendant ou en dehors des repas.",
                     "Can be taken with or without food",
                     "Paliperidone can be taken without regard to food.",
                     "Take regardless of meals; food intake is irrelevant to timing."):
            for effect in ("meal_no_effect", "grapefruit_no_effect", "alcohol_no_effect"):
                self.assertFalse(F.says(effect, line), (effect, line))

    def test_a_measured_finding_still_counts(self):
        for line in ("Food does not affect absorption",
                     "The AUC pramipexole remains unaltered regardless food presence.",
                     "Because exposure rasagiline not substantially modified, it can be taken with food.",
                     "La nourriture ne modifie pas l’absorption de RISPERDAL.",
                     "Le clobazam avec la nourriture n’a pas d’influence sur l’absorption globale.",
                     "These differences not clinically significant, tapentadol may be taken with food."):
            self.assertTrue(F.says("meal_no_effect", line), line)


class GroupsAndNoiseTest(unittest.TestCase):
    """The two ``DrugEffectKind`` fields this kind brought: validated groups, noise."""

    def kind(self, **kw):
        return DrugEffectKind("drug_x", "x", "x", Path("x.json"),
                              {"up": {"en": "Up", "fr": "Haut", "requires": (r"rise",),
                                      **kw.pop("effect", {})}}, **kw)

    def test_an_unknown_group_raises(self):
        with self.assertRaises(ValueError):
            self.kind(effect={"group": "nope"}, groups={"a": {"en": "A", "fr": "A"}})
        with self.assertRaises(ValueError):
            self.kind(effect={"group": "a"})

    def test_noise_hides_a_phrase_from_says(self):
        k = self.kind(noise=re.compile(r"sunrise"))
        self.assertTrue(k.says("up", "levels rise"))
        self.assertFalse(k.says("up", "taken at sunrise"))


class FetcherFilterTest(unittest.TestCase):
    def cand(self, line, named, corpus="wikipedia_pharm"):
        return {"corpus": corpus, "line": line, "named": named}

    def test_citation_titles_and_navboxes_are_dropped(self):
        self.assertTrue(W._wiki_noise(self.cand('"Caffeine provokes adverse interactions with MDMA".',
                                                ["caffeine_changes"])))
        self.assertTrue(W._wiki_noise(self.cand("Related crimes | Drunk driving Public intoxication",
                                                ["alcohol_potentiates"])))
        self.assertFalse(W._wiki_noise(self.cand(
            "Onset action | T max : 1-2 hours (delayed by 1.3 hours food)", ["meal_delays"])))
        self.assertFalse(W._wiki_noise(self.cand('"x" | y | z', ["alcohol_avoid"], corpus="stahl")))

    def test_a_drug_that_is_the_food_is_not_offered_it(self):
        cands = [self.cand("Alcohol increases sedation.", ["alcohol_potentiates"]),
                 self.cand("Take with meals; alcohol should be avoided.", ["meal_increases", "alcohol_avoid"])]
        out = W._own_foods("ethanol", cands)
        self.assertEqual([c["named"] for c in out], [["meal_increases"]])
        self.assertIs(W._own_foods("diazepam", cands), cands)


class _Pages:
    def __init__(self, ok=True):
        self.ok = ok

    def on_page(self, corpus, page, line):
        return self.ok


class GateTest(unittest.TestCase):
    LINE = "La consommation de jus de pamplemousse est déconseillée pendant le traitement."

    def offered(self):
        return {"buspirone": {"candidates": [{"index": 0, "corpus": "bdpm_rcp", "page": "1",
                                              "quote": self.LINE, "qid": qid(self.LINE)}]}}

    def pick(self, effect, q=None):
        return {"buspirone": [{"index": 0, "qid": q or qid(self.LINE), "effect": effect}]}

    def test_accepts_a_matching_pick(self):
        out, rej = A.gate(self.pick("grapefruit_avoid"), self.offered(), {"buspirone"}, _Pages())
        self.assertEqual(rej, [])
        self.assertEqual(out["buspirone"][0]["effect"], "grapefruit_avoid")

    def test_refuses_what_the_line_does_not_say(self):
        for effect in ("grapefruit_raises", "alcohol_avoid", "made_up"):
            out, rej = A.gate(self.pick(effect), self.offered(), {"buspirone"}, _Pages())
            self.assertEqual(out, {})
            self.assertEqual(len(rej), 1, effect)

    def test_refuses_a_stale_qid_and_an_off_page_quote(self):
        _, rej = A.gate(self.pick("grapefruit_avoid", "deadbeef"), self.offered(), {"buspirone"}, _Pages())
        self.assertIn("qid mismatch", rej[0])
        _, rej = A.gate(self.pick("grapefruit_avoid"), self.offered(), {"buspirone"}, _Pages(ok=False))
        self.assertIn("not found", rej[0])


class GeneratorTest(unittest.TestCase):
    def emit(self, rows):
        return F.drug_food_interactions("x", lambda s, what: s, {"drugs": {"x": rows}})

    def test_orders_by_vocabulary(self):
        src = [{"quote": "q"}]
        out = self.emit([{"effect": "alcohol_avoid", "sources": src},
                         {"effect": "meal_increases", "sources": src}])
        self.assertEqual([r["effect"] for r in out["food_interactions"]],
                         ["meal_increases", "alcohol_avoid"])
        self.assertEqual(self.emit([]), {})

    def test_every_filed_quote_still_attests_its_effect(self):
        # The applier re-gates every pick with ``says`` on a fresh build, so a tightened
        # pattern that a filed quote no longer matches silently drops the node on the
        # next run. This invariant fails here first, at the pattern edit.
        if not F.CACHE.exists():
            self.skipTest("no food_interactions cache yet")
        data = json.loads(F.CACHE.read_text(encoding="utf-8"))
        for did, rows in data["drugs"].items():
            for r in rows:
                for s in r["sources"]:
                    with self.subTest(drug=did, effect=r["effect"]):
                        self.assertTrue(F.says(r["effect"], s["quote"]),
                                        f"{did} {r['effect']} no longer attested:\n"
                                        f"{s['quote']}")


if __name__ == "__main__":
    unittest.main()
