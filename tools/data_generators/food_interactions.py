"""What food and drink do to a drug: meals, grapefruit juice, alcohol, St John's wort, ...

Node kind ``drug_food_interactions`` (BETA): ONE node per (drug, effect), a claim about
the drug with one food ("Le jus de pamplemousse augmente les concentrations plasmatiques
de ..."). Each effect belongs to one food (:data:`FOODS`, the ``groups`` of
``DrugEffectKind``), so the panel lists a drug's effects under their food and a food opens
its own view listing every drug it touches. A closed vocabulary, :data:`EFFECTS`, keyed
``<food>_<consequence>``:

* ``meal_*``: a meal raises, lowers, delays or leaves unchanged the absorption;
* ``grapefruit_*``: raises the levels (CYP3A4 inhibition), avoid it, or no relevant effect;
* ``alcohol_*``: adds to the drug's effects, avoid it, or no interaction found;
* ``st_johns_wort_*``: lowers the levels (induction), adds a serotonin syndrome risk;
* ``tyramine_*``: hypertensive reaction (the MAOIs), or no dietary restriction needed;
* ``acidic_lowers`` (fruit juice, vitamin C: the amphetamines), ``protein_lowers``
  (levodopa), ``salt_changes`` (lithium), ``caffeine_changes``.

Tobacco is left out: smoking is not a food, and its CYP1A2 induction would want its own
kind. St John's wort is an herbal supplement, kept here because the labels list it with
grapefruit juice.

Read off the French RCP sections 4.2 / 4.4 / 4.5 / 5.2 (corpus #24 ``bdpm_rcp``) and the
prose corpora ``fetch_tmax`` scans (Stahl #1, Wikipedia #9, DailyMed #14, BDPM #16, the
held papers #25), plus the food-interaction reviews of ``fetch_food_interactions.FOOD_PAPERS``
(#17). Each effect lists patterns its quote must ALL match (``requires``, the applier's
gate). Fetcher ``tools/fetch/fetch_food_interactions.py``, applier
``tools/sourcing/apply_food_interactions.py``, data in the committed
``tools/generated_cache/food_interactions.json``.

Built with the help of Claude Code.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from . import caches
from .drug_effects import DrugEffectKind

CACHE = caches.CACHE_DIR / "food_interactions.json"

# Each food's own words, in either language (the RCPs are French, the rest English).
# Order is display order.
FOOD_PATTERNS: dict[str, str] = {
    "meal": (r"\brepas\b|\baliments?\b|alimentation|nourriture|[àa] jeun|estomac vide|"
             r"\bfood\b|\bmeals?\b|\bfast(?:ing|ed)\b|\bfed\b|high[- ]fat|"
             r"riche en (?:graisses|lipides)|empty stomach"),
    "grapefruit": r"pamplemousse|grapefruit|pomelo",
    "alcohol": r"\balcool|\balcohol|\b[ée]thanol",
    "st_johns_wort": r"millepertuis|st\.? john'?s[- ]wort|hypericum|hyperforin",
    "tyramine": r"tyramin",
    "acidic": (r"acidifiant|acidifying|jus de fruits?|fruit juices?|acide ascorbique|"
               r"ascorbic acid|vitamine? C\b"),
    "protein": (r"(?:repas|r[ée]gime|alimentation|diet|meals?|apports?)\w*[^.]{0,40}"
                r"prot[ée]in|prot[ée]in\w*[^.]{0,25}(?:repas|r[ée]gime|diet|meal|riche|rich)"),
    "salt": (r"\bsel\b|\bsalt\b|hyposod|d[ée]sod|sans sel|low[- ]sodium|sodium (?:intake|diet)|"
             r"apports? (?:en )?(?:sel|sod|hydrique|liquid)|fluid intake|hydratation|"
             r"d[ée]shydrat|dehydrat"),
    "caffeine": r"caf[ée]ine|caffeine|\bcaf[ée]\b|coffee|\bthé\b|\btea\b",
}

# Phrases sharing a food word that are not about eating or drinking: an excipient
# ("alcool benzylique"), plasma protein binding, a regulator's or journal's name, breast
# feeding, a fasting lab test, a chemical salt, alcohol as a disorder the drug treats.
NOISE = re.compile(
    r"alcool (?:benzylique|c[ée]tyl|c[ée]tost[ée]aryl|st[ée]aryl|polyvinyl)\w*|"
    r"(?:benzyl|cetyl|cetostearyl|stearyl|polyvinyl) alcohol|"
    r"food and drug administration|\bfood and drug\b|"
    r"prot[ée]ines? plasmatiques|plasma proteins?|protein[- ]bind\w*|protein[- ]bound|"
    r"li[ée]e?s? aux prot[ée]ines|lait maternel|breast milk|"
    r"\bfast(?:ing|ed)? (?:plasma |blood |serum )?(?:glucose|lipid|triglycerid|insulin|"
    r"blood|sugar|cholesterol)\w*|glyc[ée]mie [àa] jeun|"
    r"\b(?:sodium|potassium|calcium|magnesium|lithium|hydrochloride|acid|acidic|free base|"
    r"any|its|the|as|a|or|maleate|mesylate|tartrate|citrate) salts?\b|salts? (?:form|of)\b|"
    r"\bsels? de\b|"
    r"alcohol(?:ism|ics?)\b|alcohol (?:use disorder|dependence|withdrawal|abuse|addiction)|"
    r"alcoolisme|alcoolo-?d[ée]pendan\w*|sevrage (?:alcoolique|[àa] l'alcool)|"
    r"d[ée]pendance (?:[àa] l')?alcool\w*|\bjournal\b[^.]*",
    re.IGNORECASE)

FOODS: dict[str, dict[str, str]] = {
    "meal": {"en": "Meals", "fr": "Repas"},
    "grapefruit": {"en": "Grapefruit juice", "fr": "Jus de pamplemousse"},
    "alcohol": {"en": "Alcohol", "fr": "Alcool"},
    "st_johns_wort": {"en": "St John's wort", "fr": "Millepertuis"},
    "tyramine": {"en": "Tyramine-rich foods", "fr": "Aliments riches en tyramine"},
    "acidic": {"en": "Fruit juice and vitamin C", "fr": "Jus de fruits et vitamine C"},
    "protein": {"en": "Protein-rich meals", "fr": "Repas riches en protéines"},
    "salt": {"en": "Salt and fluids", "fr": "Sel et apports hydriques"},
    "caffeine": {"en": "Caffeine", "fr": "Caféine"},
}
assert list(FOODS) == list(FOOD_PATTERNS), "FOODS and FOOD_PATTERNS list the same foods"

# What a quote says happens.
UP = r"augment|increas|rais|[ée]lev|hausse|higher|major|inhib|accru|doubl"
DOWN = r"diminu|d[ée]cr|reduc|r[ée]duc|lower|baisse|abaiss|moindre|\bless\b|induc|compet|comp[ée]t"
DELAY = r"retard|delay|ralenti|slow|prolong|t ?max|later"
# A finding that the food leaves the drug unchanged. Never a dosing instruction: "peut être
# pris avec ou sans nourriture", "au cours ou en dehors des repas", "without regard to food"
# say how to take it, not that a meal leaves absorption alone (lasmiditan's label says
# "with or without food" and measures a 19-22% rise), so those phrases are deliberately absent.
NO_EFFECT = (r"pas d['’](?:effet|influence|incidence)|aucun\w* (?:effet|influence|incidence|"
             r"modification|interaction)|n['’](?:a|affecte|modifie|influence|alt[èe]re)\w* (?:pas|ni)|"
             r"ne (?:modifie|affecte|influence|alt[èe]re)\w* (?:pas|ni)|"
             r"\bno\b[^.]{0,40}(?:effect|influence|interaction|impact)|"
             r"not (?:\w+ )?(?:affect|alter|influenc|change|modif)|unaffected|unaltered|"
             r"inchang[ée]|modifications? minimes?|minimal (?:change|effect)|"
             r"not clinically (?:significant|relevant)|pas cliniquement significati")
AVOID = (r"[ée]vit|d[ée]conseill|avoid|not (?:be )?recommended|should not|ne doit pas|"
         r"ne pas (?:consommer|boire|prendre)|contre[- ]?indiqu|contraindicat|proscri|"
         r"abstenir|abstain|interdit")
# "additi" alone matched lab "addition of ethanol" (sample prep) and discourse
# "In addition," / "Additionally,"; keep only the adjective forms that state an
# added effect ("additive CNS effects", "effets additifs", "additional effect").
POTENTIATE = (r"majoration|potentiali|potentiat|renforc|enhanc|additive\b|additifs?\b|additional\b|augment|increas|"
              r"s[ée]dati|sedat|somnolen|drowsi|vigilance|d[ée]presseur|depress|"
              r"alt[ée]ration|impair|antabuse|disulfiram|toxicit|intoxica|worsen|aggrav")
HYPERTENSIVE = r"hypertens|pression art[ée]rielle|blood pressure|fromage|cheese"
NO_RESTRICTION = (r"pas (?:\w+ )?n[ée]cessaire|not (?:\w+ )?(?:necessary|required|needed)|"
                  r"aucune restriction|no (?:\w+ )?restriction|sans restriction|"
                  r"ne n[ée]cessite pas|unnecessary|pas de restriction|pas besoin")
SEROTONIN = r"s[ée]rotonin"
LEVELS = r"lithi|taux|concentration|level|toxic|lith[ée]mie|excr[ée]t|[ée]limin|clairance|clearance"
CHANGES = UP + "|" + DOWN + r"|interact|modif|alter|chang"


def _effect(food: str, en: str, fr: str, *consequence: str) -> dict[str, Any]:
    return {"en": en, "fr": fr, "group": food,
            "requires": (FOOD_PATTERNS[food], *consequence)}


# Effect -> {en, fr, group, requires}. Order is display order (foods in FOODS order).
EFFECTS: dict[str, dict[str, Any]] = {
    "meal_increases": _effect("meal", "Food increases its absorption",
                              "La prise alimentaire augmente son absorption", UP),
    "meal_decreases": _effect("meal", "Food decreases its absorption",
                              "La prise alimentaire diminue son absorption", DOWN),
    "meal_delays": _effect("meal", "Food delays its absorption",
                           "La prise alimentaire retarde son absorption", DELAY),
    "meal_no_effect": _effect("meal", "Food does not change its absorption",
                              "La prise alimentaire ne modifie pas son absorption", NO_EFFECT),
    "grapefruit_raises": _effect("grapefruit", "Grapefruit juice may raise its levels",
                                 "Le jus de pamplemousse peut augmenter ses concentrations", UP),
    "grapefruit_avoid": _effect("grapefruit", "Avoid grapefruit juice",
                                "Éviter le jus de pamplemousse", AVOID),
    "grapefruit_no_effect": _effect("grapefruit", "Grapefruit juice has no relevant effect",
                                    "Le jus de pamplemousse n'a pas d'effet notable", NO_EFFECT),
    "alcohol_potentiates": _effect("alcohol", "Alcohol adds to its effects",
                                   "L'alcool majore ses effets", POTENTIATE),
    "alcohol_avoid": _effect("alcohol", "Avoid alcohol", "Éviter l'alcool", AVOID),
    "alcohol_no_effect": _effect("alcohol", "No interaction with alcohol found",
                                 "Pas d'interaction retrouvée avec l'alcool", NO_EFFECT),
    "st_johns_wort_lowers": _effect("st_johns_wort", "St John's wort may lower its levels",
                                    "Le millepertuis peut diminuer ses concentrations", DOWN),
    "st_johns_wort_serotonin": _effect(
        "st_johns_wort", "St John's wort adds a serotonin syndrome risk",
        "Le millepertuis ajoute un risque de syndrome sérotoninergique", SEROTONIN),
    "tyramine_hypertensive": _effect(
        "tyramine", "Tyramine-rich food can cause a hypertensive reaction",
        "Les aliments riches en tyramine peuvent provoquer une poussée hypertensive",
        HYPERTENSIVE),
    "tyramine_no_restriction": _effect(
        "tyramine", "No dietary tyramine restriction needed",
        "Pas de restriction alimentaire en tyramine nécessaire", NO_RESTRICTION),
    "acidic_lowers": _effect("acidic", "Fruit juice and vitamin C lower its absorption or levels",
                             "Les jus de fruits et la vitamine C diminuent son absorption ou "
                             "ses concentrations", DOWN),
    "protein_lowers": _effect("protein", "Protein-rich meals lower its absorption or effect",
                              "Les repas riches en protéines diminuent son absorption ou son "
                              "effet", DOWN),
    "salt_changes": _effect("salt", "Salt or fluid intake changes its levels",
                            "Les apports en sel ou en eau modifient ses concentrations", LEVELS),
    "caffeine_changes": _effect("caffeine", "Caffeine changes its levels or effects",
                                "La caféine modifie ses concentrations ou ses effets", CHANGES),
}


KIND = DrugEffectKind("drug_food_interactions", "food_interactions", "food interaction",
                      CACHE, EFFECTS, section="food", groups=FOODS, noise=NOISE)
says, meta_labels = KIND.says, KIND.meta_labels


def named(text: str | None) -> list[str]:
    """The effects ``text`` may state (every pattern of each matches once :data:`NOISE` is
    struck out, the very test the applier gates on), in :data:`EFFECTS` order: what the
    fetcher offers on. ``named("Éviter le jus de pamplemousse.")`` ->
    ``["grapefruit_avoid"]``; ``named("Liaison aux protéines plasmatiques : 90 %")`` -> ``[]``."""
    return [e for e in EFFECTS if KIND.says(e, text)]


def drug_food_interactions(drug_id: str, quote_sources: Callable, data: dict | None = None
                           ) -> dict[str, Any]:
    """The emitted ``food_interactions`` field of one drug (see ``DrugEffectKind``)."""
    return KIND.drug_nodes(drug_id, quote_sources, data)
