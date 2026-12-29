"""Drug presentation maps + binding vocabularies (emitted into meta.json).

The drug "schema": the coarse category labels, the action -> {label, net effect}
map, the effect colours/labels, the non-receptor DRUG_TARGETS registry and the
target type labels/colours. ``build_records`` validates every category / target /
action / effect a drug uses against these. All are authored bilingually inline
(the drug data comes from a separate extraction JSON, so its translations stay
self-contained rather than growing the shared FR table).
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Drug presentation maps + binding vocabularies (emitted into meta.json).
#
# Drugs (the psychoactive medications authored in ``tools/data/drugs_data.jsonl``, see
# "Changing the data") are sourced from Stahl's Prescriber's Guide, 8th ed. Each
# drug has one or more coarse ``categories`` (SSRI, tricyclic, ...) and a list of
# ``bindings`` to molecular targets (receptors, transporters, enzymes, ion
# channels), each binding carrying an ``action`` (antagonist, agonist, reuptake
# inhibitor, ...). Focusing a drug in the viewer dims the brain and animates its
# effect on every region carrying its targets, coloured by each action's net
# ``effect`` (boost / block / modulate).
#
# These four maps are the drug "schema": ``build_records`` validates every
# category / target / action / effect a drug uses against them (and every target
# region against the known structure bases), so a typo in the authored JSON fails
# the build. All are emitted bilingually ({en, fr}) straight into meta.json, so
# (like the receptor maps) the viewer needs no hardcoded drug palette or labels.
# Unlike the anatomy strings, the drug maps are authored bilingually inline rather
# than through the shared FR table: the drug data comes from extraction (a
# separate JSON), so keeping its translations self-contained avoids growing FR.
# ---------------------------------------------------------------------------

# Coarse drug category (a key) -> bilingual legend/search label. Object key order
# is the drug legend's category display order. A drug may list several (e.g. an
# SNRI that is also a chronic-pain treatment); the first is its primary heading.
DRUG_CATEGORY_LABELS: dict[str, dict[str, str]] = {
    "ssri": {"en": "SSRI", "fr": "ISRS"},
    "snri": {"en": "SNRI", "fr": "IRSN"},
    "tricyclic": {"en": "Tricyclic / tetracyclic antidepressant",
                  "fr": "Antidépresseur tricyclique / tétracyclique"},
    "maoi": {"en": "MAO inhibitor", "fr": "Inhibiteur de la MAO"},
    "antidepressant_other": {"en": "Other antidepressant",
                             "fr": "Autre antidépresseur"},
    "antipsychotic_atypical": {"en": "Atypical antipsychotic",
                               "fr": "Antipsychotique atypique"},
    "antipsychotic_conventional": {"en": "Conventional antipsychotic",
                                   "fr": "Antipsychotique classique"},
    "anxiolytic": {"en": "Anxiolytic", "fr": "Anxiolytique"},
    "hypnotic": {"en": "Hypnotic / sedative", "fr": "Hypnotique / sédatif"},
    "benzodiazepine": {"en": "Benzodiazepine", "fr": "Benzodiazépine"},
    "mood_stabilizer": {"en": "Mood stabilizer / anticonvulsant",
                        "fr": "Thymorégulateur / anticonvulsivant"},
    "stimulant": {"en": "Stimulant / wake-promoting",
                  "fr": "Stimulant / éveillant"},
    "adhd_nonstimulant": {"en": "ADHD non-stimulant",
                          "fr": "Non-stimulant (TDAH)"},
    "cognitive_enhancer": {"en": "Cognitive enhancer",
                           "fr": "Activateur cognitif"},
    "substance_use": {"en": "Substance-use treatment",
                      "fr": "Traitement des addictions"},
    "opioid": {"en": "Opioid / opioid modulator",
               "fr": "Opioïde / modulateur opioïde"},
    "recreational": {"en": "Recreational / psychoactive",
                     "fr": "Récréatif / psychoactif"},
    # First-generation H1 antihistamines + muscarinic anticholinergics used in
    # psychiatry (sleep aids, movement-disorder agents): kept as their own classes
    # rather than dumped in "other", so Stahl's/Carlat's own class line ("Antihistamine;
    # anticholinergic agent") is respected. A drug may list both (doxylamine).
    "antihistamine": {"en": "Antihistamine", "fr": "Antihistaminique"},
    "anticholinergic": {"en": "Anticholinergic", "fr": "Anticholinergique"},
    # Adrenergic blockers repurposed in psychiatry (prazosin for PTSD nightmares,
    # propranolol for performance anxiety / akathisia) + the H3 antagonist wake
    # promoter (pitolisant): each carried a distinct Stahl class line collapsed to
    # "other". Kept as their own classes so that source line is respected.
    "alpha_blocker": {"en": "Alpha blocker", "fr": "Alpha-bloquant"},
    "beta_blocker": {"en": "Beta blocker", "fr": "Bêta-bloquant"},
    "h3_antagonist": {"en": "H3 antagonist (wake-promoter)",
                      "fr": "Antagoniste H3 (éveillant)"},
    # Dopamine-blocking antiemetics / prokinetics (domperidone first; the
    # metoclopramide-style CNS-penetrant ones will join it): outside Stahl's
    # roster, so bindings come from PDSP Ki + the drug's own Wikipedia
    # pharmacology, like the recreational class.
    "antiemetic": {"en": "Antiemetic / prokinetic",
                   "fr": "Antiémétique / procinétique"},
    "anesthetic": {"en": "Anesthetic", "fr": "Anesthésique"},
    # Only for the drugs whose whole indication is seizures. The older
    # anticonvulsants that psychiatry prescribes for mood (carbamazepine,
    # valproate, lamotrigine) keep the mood_stabilizer class their own source
    # states, which is how a prescriber meets them.
    "anticonvulsant": {"en": "Anticonvulsant", "fr": "Anticonvulsivant"},
    "antiparkinson": {"en": "Antiparkinson", "fr": "Antiparkinsonien"},
    "antimigraine": {"en": "Antimigraine", "fr": "Antimigraineux"},
    # The anorectics. Their own class, not stimulant: several are stimulants
    # too (phentermine) and carry both, but sibutramine and fenfluramine are
    # not, and it is the appetite indication that groups them.
    "appetite_suppressant": {"en": "Appetite suppressant",
                             "fr": "Anorexigène"},
    "other": {"en": "Other", "fr": "Autre"},
}

# Broad families over the categories above (group id -> member categories, in display
# order), for a filter that offers "every antidepressant" in one click (the drug map's
# class chips). Every category sits in exactly one group (checked below).
DRUG_CATEGORY_GROUPS: dict[str, list[str]] = {
    "antidepressants": ["ssri", "snri", "tricyclic", "maoi", "antidepressant_other"],
    "antipsychotics": ["antipsychotic_atypical", "antipsychotic_conventional"],
    "anxiolytics_sedatives": ["anxiolytic", "benzodiazepine", "hypnotic", "anesthetic"],
    "mood_anticonvulsants": ["mood_stabilizer", "anticonvulsant"],
    "stimulants": ["stimulant", "adhd_nonstimulant", "h3_antagonist", "appetite_suppressant"],
    "addiction_opioids": ["substance_use", "opioid", "recreational"],
    "neurology": ["cognitive_enhancer", "antiparkinson", "anticholinergic", "antimigraine"],
    "other": ["antihistamine", "antiemetic", "alpha_blocker", "beta_blocker", "other"],
}
DRUG_CATEGORY_GROUP_LABELS: dict[str, dict[str, str]] = {
    "antidepressants": {"en": "Antidepressants", "fr": "Antidépresseurs"},
    "antipsychotics": {"en": "Antipsychotics", "fr": "Antipsychotiques"},
    "anxiolytics_sedatives": {"en": "Anxiolytics & sedatives", "fr": "Anxiolytiques et sédatifs"},
    "mood_anticonvulsants": {"en": "Mood stabilizers & anticonvulsants",
                             "fr": "Thymorégulateurs et anticonvulsivants"},
    "stimulants": {"en": "Stimulants & ADHD", "fr": "Stimulants et TDAH"},
    "addiction_opioids": {"en": "Opioids, addiction & recreational",
                          "fr": "Opioïdes, addictions et usage récréatif"},
    "neurology": {"en": "Neurology", "fr": "Neurologie"},
    "other": {"en": "Other", "fr": "Autre"},
}
_grouped = [c for cats in DRUG_CATEGORY_GROUPS.values() for c in cats]
assert sorted(_grouped) == sorted(DRUG_CATEGORY_LABELS), \
    "DRUG_CATEGORY_GROUPS must hold every DRUG_CATEGORY_LABELS key exactly once"
assert DRUG_CATEGORY_GROUP_LABELS.keys() == DRUG_CATEGORY_GROUPS.keys()

# The plural of each category label, for a sentence naming the class as a whole (the
# drug map's plot title, js/drug-map/title.js: "Antihistamines by H1 vs M1"), where the
# singular legend heading would read "Antihistamine by ...".
DRUG_CATEGORY_PLURALS: dict[str, dict[str, str]] = {
    "ssri": {"en": "SSRIs", "fr": "ISRS"},
    "snri": {"en": "SNRIs", "fr": "IRSN"},
    "tricyclic": {"en": "Tricyclic / tetracyclic antidepressants", "fr": "Antidépresseurs tricycliques / tétracycliques"},
    "maoi": {"en": "MAO inhibitors", "fr": "Inhibiteurs de la MAO"},
    "antidepressant_other": {"en": "Other antidepressants", "fr": "Autres antidépresseurs"},
    "antipsychotic_atypical": {"en": "Atypical antipsychotics", "fr": "Antipsychotiques atypiques"},
    "antipsychotic_conventional": {"en": "Conventional antipsychotics", "fr": "Antipsychotiques classiques"},
    "anxiolytic": {"en": "Anxiolytics", "fr": "Anxiolytiques"},
    "hypnotic": {"en": "Hypnotics / sedatives", "fr": "Hypnotiques / sédatifs"},
    "benzodiazepine": {"en": "Benzodiazepines", "fr": "Benzodiazépines"},
    "mood_stabilizer": {"en": "Mood stabilizers / anticonvulsants", "fr": "Thymorégulateurs / anticonvulsivants"},
    "stimulant": {"en": "Stimulants / wake-promoting agents", "fr": "Stimulants / éveillants"},
    "adhd_nonstimulant": {"en": "ADHD non-stimulants", "fr": "Non-stimulants (TDAH)"},
    "cognitive_enhancer": {"en": "Cognitive enhancers", "fr": "Activateurs cognitifs"},
    "substance_use": {"en": "Substance-use treatments", "fr": "Traitements des addictions"},
    "opioid": {"en": "Opioids / opioid modulators", "fr": "Opioïdes / modulateurs opioïdes"},
    "recreational": {"en": "Recreational / psychoactive drugs", "fr": "Substances récréatives / psychoactives"},
    "antihistamine": {"en": "Antihistamines", "fr": "Antihistaminiques"},
    "anticholinergic": {"en": "Anticholinergics", "fr": "Anticholinergiques"},
    "alpha_blocker": {"en": "Alpha blockers", "fr": "Alpha-bloquants"},
    "beta_blocker": {"en": "Beta blockers", "fr": "Bêta-bloquants"},
    "h3_antagonist": {"en": "H3 antagonists (wake-promoters)", "fr": "Antagonistes H3 (éveillants)"},
    "antiemetic": {"en": "Antiemetics / prokinetics", "fr": "Antiémétiques / procinétiques"},
    "anesthetic": {"en": "Anesthetics", "fr": "Anesthésiques"},
    "anticonvulsant": {"en": "Anticonvulsants", "fr": "Anticonvulsivants"},
    "antiparkinson": {"en": "Antiparkinson drugs", "fr": "Antiparkinsoniens"},
    "antimigraine": {"en": "Antimigraine drugs", "fr": "Antimigraineux"},
    "appetite_suppressant": {"en": "Appetite suppressants", "fr": "Anorexigènes"},
    "other": {"en": "Other drugs", "fr": "Autres substances"},
}
assert DRUG_CATEGORY_PLURALS.keys() == DRUG_CATEGORY_LABELS.keys(), \
    "every DRUG_CATEGORY_LABELS key needs its DRUG_CATEGORY_PLURALS entry"

# Binding action (a key) -> {label {en,fr}, effect}. ``effect`` (boost / block /
# modulate) is the net direction of the drug's action at that target and drives
# the animation colour (DRUG_EFFECT_COLORS). A binding may override ``effect`` for
# an edge case (e.g. an enzyme inhibitor that does not raise a transmitter).
# The one action a prodrug keeps of its own: being the substrate of the enzyme that
# activates it (levodopa at AADC) IS the conversion, not pharmacology the metabolite
# owns, so apply_prodrug.py keeps it and the generator allows it (js/data.js then adds
# the borrowed metabolite bindings after it).
PRODRUG_OWN_ACTIONS = frozenset({"precursor"})

DRUG_ACTIONS: dict[str, dict[str, Any]] = {
    "agonist": {"label": {"en": "Agonist", "fr": "Agoniste"}, "effect": "boost"},
    "partial_agonist": {"label": {"en": "Partial agonist", "fr": "Agoniste partiel"},
                        "effect": "modulate"},
    "antagonist": {"label": {"en": "Antagonist", "fr": "Antagoniste"},
                   "effect": "block"},
    "inverse_agonist": {"label": {"en": "Inverse agonist", "fr": "Agoniste inverse"},
                        "effect": "block"},
    "reuptake_inhibitor": {"label": {"en": "Reuptake inhibitor",
                                     "fr": "Inhibiteur de la recapture"},
                           "effect": "boost"},
    "releaser": {"label": {"en": "Releaser", "fr": "Libérateur"}, "effect": "boost"},
    # A *vesicular* transporter inhibitor (VMAT2): unlike a plasma-membrane reuptake
    # pump, blocking vesicular loading DEPLETES the transmitter, so the net effect is
    # a block (tone down), not a boost. Kept distinct from reuptake_inhibitor so the
    # direction is never conflated. See toneSignOf in js/data/bindings.js.
    "vesicular_inhibitor": {"label": {"en": "Vesicular transport inhibitor",
                                      "fr": "Inhibiteur du transport vésiculaire"},
                            "effect": "block"},
    # The OTHER way to engage a vesicular transporter, and the opposite outcome: a
    # substrate (the amphetamines, MDMA) rides VMAT2 into the vesicle and dumps the
    # stored monoamine into the cytosol, which then floods out through the reversed
    # plasma-membrane transporter. Same target as tetrabenazine, opposite direction:
    # tetrabenazine empties the vesicle by never filling it (tone down), amphetamine
    # empties it into the synapse (tone up). Modeling both as "vesicular_inhibitor"
    # would have coloured amphetamine's VMAT2 action block-red and driven its
    # dopaminergic flow *downward*, i.e. exactly backwards.
    "vesicular_releaser": {"label": {"en": "Vesicular store releaser",
                                     "fr": "Libérateur des stocks vésiculaires"},
                           "effect": "boost"},
    "enzyme_inhibitor": {"label": {"en": "Enzyme inhibitor",
                                   "fr": "Inhibiteur enzymatique"}, "effect": "boost"},
    # An enzyme that BUILDS a transmitter takes two actions its degrading siblings
    # never do: a drug can be its substrate (levodopa), or block the synthesis
    # (carbidopa). Both are enzyme_inhibitor's mirror, so they need their own names:
    # see the "enzyme" bucket in TONE_RULES, where the direction rides the action.
    "precursor": {"label": {"en": "Precursor (substrate)",
                            "fr": "Précurseur (substrat)"}, "effect": "boost"},
    "synthesis_inhibitor": {"label": {"en": "Synthesis inhibitor",
                                      "fr": "Inhibiteur de la synthèse"},
                            "effect": "block"},
    "pam": {"label": {"en": "Positive allosteric modulator",
                      "fr": "Modulateur allostérique positif"}, "effect": "boost"},
    "nam": {"label": {"en": "Negative allosteric modulator",
                      "fr": "Modulateur allostérique négatif"}, "effect": "block"},
    "blocker": {"label": {"en": "Channel blocker", "fr": "Bloqueur de canal"},
                "effect": "block"},
    "modulator": {"label": {"en": "Modulator", "fr": "Modulateur"},
                  "effect": "modulate"},
}

# Net-effect (a key) -> animation swatch colour and bilingual label. Distinct hues
# from the projection/sign palette so a drug focus reads as its own thing.
DRUG_EFFECT_COLORS: dict[str, str] = {
    "boost": "#00e5a0",     # emerald: increases activity / transmitter availability
    "block": "#ff2e63",     # crimson: blocks / dampens the target
    "modulate": "#b14bff",  # violet: mixed / context-dependent
}
DRUG_EFFECT_LABELS: dict[str, dict[str, str]] = {
    "boost": {"en": "Enhances", "fr": "Renforce"},
    "block": {"en": "Blocks", "fr": "Bloque"},
    "modulate": {"en": "Modulates", "fr": "Module"},
}

# --- Tone rules (the by-mechanism flow model) ------------------------------------
# Which bindings SET a transmitter's tone, and in which direction. This is the single
# source of truth for the flow overlay: emitted as ``meta.tone_rules`` and read by
# BOTH consumers (``toneSignOf`` in js/data/bindings.js, which animates it, and ``_tone_of`` in
# tools/check_data.py, which cross-checks it). It used to be transcribed by hand in
# each language, which is exactly how the VMAT2 direction bug survived a release in
# one copy: a rule you have to remember to change twice is a rule that drifts.
#
# Shape: bucket -> {action -> [tone, mechanism]}. ``tone`` is +1 (raises the
# transmitter's tone) or -1 (lowers it); an action absent from its bucket contributes
# nothing, which is the common case (a postsynaptic receptor binding stays dots-only
# and never draws flow). ``mechanism`` is a stable snake_case KEY, not display text:
# nothing renders it, check_data spells it out in a warning so a reader can see *why*
# a system's flow points the way it does.
#
# Picking the bucket is the one part each consumer still does itself, because it is a
# join rather than a rule: the target's ``type`` (plus its ``vesicular`` flag) selects
# the first four, and the last needs the RECEPTOR record behind the binding, since a
# receptor only feeds back when it is presynaptic AND inhibitory.
TONE_RULES: dict[str, dict[str, list]] = {
    # A plasma-membrane reuptake pump (SERT / DAT / NET / GAT): blocking it, or
    # running it backwards, leaves more transmitter in the synapse.
    "transporter": {
        "reuptake_inhibitor": [1, "reuptake_block"],
        "releaser": [1, "transporter_release"],
    },
    # A vesicular transporter (VMAT2, flagged ``vesicular`` in DRUG_TARGETS) is the
    # mirror image, and the direction comes from the ACTION, not from the target:
    # inhibiting it never fills the vesicle (depletion, tone down), while riding it as
    # a substrate dumps the stores into the cytosol (tone up).
    "vesicular_transporter": {
        "vesicular_inhibitor": [-1, "vesicular_depletion"],
        "blocker": [-1, "vesicular_depletion"],
        "vesicular_releaser": [1, "vesicular_store_release"],
        "releaser": [1, "vesicular_store_release"],
    },
    # A degrading enzyme (MAO, AChE, COMT): inhibiting it spares the transmitter.
    # A SYNTHESIZING one (AADC) runs the other way, and the direction cannot ride the
    # target (both kinds are `type: enzyme`), so it rides the action: feeding the
    # enzyme its substrate makes more transmitter, blocking the synthesis makes less.
    "enzyme": {"enzyme_inhibitor": [1, "enzyme_inhibition"],
               "precursor": [1, "precursor_supply"],
               "synthesis_inhibitor": [-1, "synthesis_inhibition"]},
    # A vesicle protein (SV2A): blocking it impairs release.
    "vesicle_protein": {"blocker": [-1, "vesicle_protein_block"]},
    # A PRESYNAPTIC INHIBITORY receptor (the autoreceptor case, e.g. alpha-2, 5-HT1A,
    # D2 on the source neuron): engaging it is negative feedback, so an agonist damps
    # release and an antagonist disinhibits it. This is why a D2-antagonist
    # antipsychotic reads dopaminergic-UP (see the caveat in CLAUDE.md "Drugs").
    "autoreceptor": {
        "agonist": [-1, "autoreceptor_agonism"],
        "partial_agonist": [-1, "autoreceptor_agonism"],
        "antagonist": [1, "autoreceptor_block"],
        "inverse_agonist": [1, "autoreceptor_block"],
    },
}

# How much one binding of a bucket counts toward its system's indicative tone,
# relative to a reuptake block (1). An autoreceptor only trims feedback on release,
# so blocking or engaging it moves the tone less than stopping reuptake does; at full
# weight a few weak 5-HT1 autoreceptor hits outranked every SSRI. Emitted as
# ``meta.tone_factors``; a bucket not listed counts 1.
TONE_FACTORS: dict[str, float] = {
    "autoreceptor": 0.5,
}

# --- Drug metabolism (the enzymes a drug is handled by, or acts on) -------------
# A separate axis from the binding targets above: this is pharmacokinetics, so it has
# no anatomy and never lights the 3D scene (these are liver enzymes). It answers
# "which drug touches which CYP", and the derived drug -> drug interaction edges fall
# out of it in the viewer (an inhibitor of an enzyme plus a substrate of the same
# enzyme). Filled from Stahl's per-drug Pharmacokinetics block by
# tools/fetch/fetch_cyp.py -> tools/generated_cache/drug_enzymes.json.
#
# Named `enzyme` rather than `cyp` on purpose: the non-CYP routes (UGT
# glucuronidation, plasma esterases, MAO) are common and will want the same field.
ENZYMES: dict[str, dict[str, Any]] = {
    "cyp1a2": {"label": "CYP1A2", "wikipedia": "https://en.wikipedia.org/wiki/CYP1A2"},
    "cyp1a1": {"label": "CYP1A1", "wikipedia": "https://en.wikipedia.org/wiki/CYP1A1"},
    "cyp2a6": {"label": "CYP2A6", "wikipedia": "https://en.wikipedia.org/wiki/CYP2A6"},
    "cyp2b6": {"label": "CYP2B6", "wikipedia": "https://en.wikipedia.org/wiki/CYP2B6"},
    "cyp2c8": {"label": "CYP2C8", "wikipedia": "https://en.wikipedia.org/wiki/CYP2C8"},
    "cyp2c9": {"label": "CYP2C9", "wikipedia": "https://en.wikipedia.org/wiki/CYP2C9"},
    "cyp2c19": {"label": "CYP2C19", "wikipedia": "https://en.wikipedia.org/wiki/CYP2C19"},
    "cyp2d6": {"label": "CYP2D6", "wikipedia": "https://en.wikipedia.org/wiki/CYP2D6"},
    "cyp2e1": {"label": "CYP2E1", "wikipedia": "https://en.wikipedia.org/wiki/CYP2E1"},
    "cyp3a4": {"label": "CYP3A4", "wikipedia": "https://en.wikipedia.org/wiki/CYP3A4"},
    "cyp3a5": {"label": "CYP3A5", "wikipedia": "https://en.wikipedia.org/wiki/CYP3A5"},
    "adh": {"label": "Alcohol dehydrogenase",
            "wikipedia": "https://en.wikipedia.org/wiki/Alcohol_dehydrogenase"},
    # The non-cytochrome routes. A drug cleared by one of these has no CYP row at
    # all (methylphenidate is hydrolysed by CES1, lamotrigine glucuronidated by
    # UGT1A4), so leaving them out of the vocabulary did not make the metabolism
    # merely coarse: it made the drug look unmetabolized. Labels stay acronyms,
    # which read the same in both languages.
    "ces1": {"label": "CES1",
             "wikipedia": "https://en.wikipedia.org/wiki/Carboxylesterase_1"},
    "fmo3": {"label": "FMO3",
             "wikipedia": "https://en.wikipedia.org/wiki/FMO3"},
    # Busby 2022 (corpus #17) found metopimazine's major route is a liver amidase,
    # with aldehyde oxidase a minor one: both sat outside the vocabulary, which would
    # have made the drug look CYP-only. Neither is a modeled drug target (the reason
    # MAO stays out, see fetch_cyp.NON_CYP_ENZYMES), so a sentence naming them reads
    # as clearance BY them.
    "amidase": {"label": "Amidase",
                "wikipedia": "https://en.wikipedia.org/wiki/Amidase"},
    "aldehyde_oxidase": {"label": "Aldehyde oxidase",
                         "wikipedia": "https://en.wikipedia.org/wiki/Aldehyde_oxidase"},
    # A drugbox often names glucuronidation without an isoform ("UGTs"), and the
    # dataset does not guess which: that source gets the generic row, and only a
    # source naming the isoform gets one of the isoform rows below.
    "ugt": {"label": "UGT (glucuronidation)",
            "wikipedia":
                "https://en.wikipedia.org/wiki/UDP-glucuronosyltransferase"},
    "ugt1a1": {"label": "UGT1A1",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT1A1"},
    "ugt1a3": {"label": "UGT1A3",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT1A3"},
    "ugt1a4": {"label": "UGT1A4",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT1A4"},
    "ugt1a6": {"label": "UGT1A6",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT1A6"},
    "ugt1a9": {"label": "UGT1A9",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT1A9"},
    "ugt2b4": {"label": "UGT2B4",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT2B4"},
    "ugt2b7": {"label": "UGT2B7",
               "wikipedia": "https://en.wikipedia.org/wiki/UGT2B7"},
    "ugt2b10": {"label": "UGT2B10",
                "wikipedia": "https://en.wikipedia.org/wiki/UGT2B10"},
    "ugt2b15": {"label": "UGT2B15",
                "wikipedia": "https://en.wikipedia.org/wiki/UGT2B15"},
}

# The role a drug plays at an enzyme. ``direction`` is what the drug does to that
# enzyme's activity, and it is what makes the derived interaction edge readable: an
# inhibitor RAISES a co-prescribed substrate's level, an inducer LOWERS it.
ENZYME_ROLES: dict[str, dict[str, Any]] = {
    # `heading` titles a drug panel's group of enzyme rows ("Substrate of" CYP1A2,
    # CYP3A4, ...), where `label` names the role on its own.
    "substrate": {"label": {"en": "Substrate", "fr": "Substrat"},
                  "heading": {"en": "Substrate of", "fr": "Substrat de"}, "direction": 0},
    "inhibitor": {"label": {"en": "Inhibitor", "fr": "Inhibiteur"},
                  "heading": {"en": "Inhibitor of", "fr": "Inhibiteur de"}, "direction": 1},
    "inducer": {"label": {"en": "Inducer", "fr": "Inducteur"},
                "heading": {"en": "Inducer of", "fr": "Inducteur de"}, "direction": -1},
}

# How much of the role. Ordinal on purpose (see docs/DRUGS.md "Drug metabolism"): the
# AUC fold-changes that define the regulatory tiers are essentially never in the corpora,
# and a number we cannot source is never published. A
# substrate is major/minor (which metabolic route dominates), an inhibitor or inducer
# strong/moderate/weak. Absent when the source does not qualify it.
ENZYME_STRENGTHS: dict[str, dict[str, str]] = {
    "major": {"en": "major route", "fr": "voie principale"},
    "minor": {"en": "minor route", "fr": "voie secondaire"},
    "strong": {"en": "strong", "fr": "puissant"},
    "moderate": {"en": "moderate", "fr": "modéré"},
    "weak": {"en": "weak", "fr": "faible"},
}

# The chemical step by which an enzyme turns a drug into one of its active metabolites
# (the `reaction` on a METABOLITE_ENZYME_QUOTES row). A closed vocabulary rather than
# free text, so it can be translated and cannot be misspelled; it holds only the verbs
# the curated sources actually state, and a new one is a single line here. Optional on
# a row: a source that names the enzyme but not the step leaves it out.
ENZYME_REACTIONS: dict[str, dict[str, str]] = {
    "demethylation": {"en": "demethylation", "fr": "déméthylation"},
    "hydroxylation": {"en": "hydroxylation", "fr": "hydroxylation"},
}

# How fast a person clears a drug through one enzyme, as the pharmacogenomics
# literature grades it. Ordered slowest to fastest, because that is the axis a reader
# is asking about ("am I likely to clear this slowly?"), and the order is the render
# order. Each carries a one-line meaning, since PM/IM/NM/UM are jargon a visitor has no
# reason to know. Used by the population-frequency profile below, never by a drug row:
# this is a property of people, not of a prescription.
METABOLIZER_PHENOTYPES: dict[str, dict[str, Any]] = {
    "PM": {"label": {"en": "Poor", "fr": "Lent"},
           "note": {"en": "little or no enzyme activity",
                    "fr": "activité enzymatique faible ou nulle"}},
    "IM": {"label": {"en": "Intermediate", "fr": "Intermédiaire"},
           "note": {"en": "reduced activity",
                    "fr": "activité réduite"}},
    "NM": {"label": {"en": "Normal", "fr": "Normal"},
           "note": {"en": "the activity dosing guidance assumes",
                    "fr": "l'activité que suppose la posologie usuelle"}},
    "RM": {"label": {"en": "Rapid", "fr": "Rapide"},
           "note": {"en": "somewhat increased activity",
                    "fr": "activité un peu augmentée"}},
    "UM": {"label": {"en": "Ultrarapid", "fr": "Ultrarapide"},
           "note": {"en": "much increased activity",
                    "fr": "activité fortement augmentée"}},
}

# The biogeographic groupings PharmFreq (corpus #13) aggregates its allele-frequency
# studies into. A closed, ordered vocabulary keyed by slug, so the emitted profile
# cannot carry a group the viewer has no label for. These are **coarse continental
# groupings of study cohorts**, not ancestries and certainly not nationalities; the
# caveat is shipped next to the figures in the panel (see `enzyme.variabilityCaveat`),
# because a frequency across a group says nothing about any individual in it.
METABOLIZER_GROUPS: dict[str, dict[str, str]] = {
    "european": {"en": "European", "fr": "Europe"},
    "sub_saharan_african": {"en": "Sub-Saharan African", "fr": "Afrique subsaharienne"},
    "middle_east_north_africa": {"en": "Middle East & North Africa",
                                 "fr": "Moyen-Orient et Afrique du Nord"},
    "central_south_asian": {"en": "Central/South Asian", "fr": "Asie centrale et du Sud"},
    "east_asian": {"en": "East Asian", "fr": "Asie de l'Est"},
    "oceanian": {"en": "Oceanian", "fr": "Océanie"},
    "north_american": {"en": "North American", "fr": "Amérique du Nord"},
    "south_american": {"en": "South American", "fr": "Amérique du Sud"},
}

# A chemical synonym SHOWN beside a drug's name ("Paliperidone (9-OH-risperidone)"),
# for the rare drug better understood through another molecule it literally is.
# Display-only: the record's `name` stays the INN, since the fetchers join corpora on
# it (PDSP, DailyMed, Wikipedia). Also searchable. Ungraded like DRUG_ALIASES (a
# naming fact, not a brain claim); the relationship itself is sourced elsewhere
# (risperidone's `metabolites[]` entry links paliperidone with a Stahl quote).
DRUG_NAME_QUALIFIERS: dict[str, str] = {
    "paliperidone": "9-OH-risperidone",
}

# The drugs that are stereo forms of ONE molecule (a racemate and its single
# enantiomer), one group each. A source often states a fact for one form only (the
# French label lists checks for D,L-methylphenidate, none for the D form), so a
# panel section empty on one form points at the form where it is filled
# (js/panel/other-forms.js). Navigation only, like DRUG_ALIASES: a chemical identity
# fact, not a brain claim, so ungraded; it never lends one form's data to the other
# (an enantiomer's assay is not the racemate's, see lib/chirality.py).
DRUG_STEREO_FORMS: list[tuple[str, ...]] = [
    ("amphetamine_dl", "amphetamine_d"),
    ("methylphenidate_dl", "methylphenidate_d"),
    ("ketamine", "esketamine"),
    ("modafinil", "armodafinil"),
    ("citalopram", "escitalopram"),
    ("zopiclone", "eszopiclone"),
    ("milnacipran", "levomilnacipran"),
]


def stereo_forms_of(drug_id: str) -> list[str]:
    """The other stereo forms of `drug_id`'s molecule, in table order ([] if none)."""
    for group in DRUG_STEREO_FORMS:
        if drug_id in group:
            return [d for d in group if d != drug_id]
    return []

# Extra names a user might type in the search box for a drug we already model:
# street names, chemical synonyms, abbreviations, and the alternate INN/USAN spellings
# a non-English reader reaches for. Search-only, never displayed, which is why they are
# plain tokens rather than the usual {en, fr} pairs: put every spelling in the one list
# and the search matches whichever the user types. (The search box already folds
# accents and hyphens, so a French spelling that differs only in accents needs no
# entry; only genuinely DIFFERENT words belong here.) Brand names are searchable
# already, as sourced `drug_brands` nodes.
#
# NOT a knowledge node and deliberately ungraded: an alias is a fact about what people
# call the molecule, not a claim about the brain, so it earns no provenance grade and
# does not enter the sourcing tally.
DRUG_ALIASES: dict[str, list[str]] = {
    # The one that prompted this: GHB is modeled under its medicine name.
    "sodium_oxybate": ["GHB", "gamma-hydroxybutyrate", "gamma hydroxybutyrate",
                       "gamma-hydroxybutyric acid", "oxybate", "Xyrem"],
    "gbl": ["gamma-butyrolactone", "γ-butyrolactone", "butyrolactone", "4-butyrolactone"],
    "ethanol": ["alcohol", "alcool", "ethyl alcohol", "EtOH", "booze"],
    "mdma": ["ecstasy", "molly", "XTC", "3,4-methylenedioxymethamphetamine"],
    "methamphetamine": ["meth", "crystal meth", "crystal", "ice", "metamfetamine",
                        "methamfetamine"],
    "amphetamine_d": ["dexamfetamine", "dextroamphetamine", "dexamphetamine",
                      "amfetamine", "speed"],
    "amphetamine_dl": ["racemic amphetamine", "amfetamine", "speed"],
    "lsd": ["acid", "lysergide", "lysergic acid diethylamide", "LSD-25"],
    "dmt": ["dimethyltryptamine", "N,N-dimethyltryptamine", "ayahuasca"],
    "psilocybin": ["magic mushrooms", "shrooms", "psilocybe", "champignons hallucinogènes"],
    "salvinorin_a": ["salvia", "Salvia divinorum", "diviner's sage", "sauge des devins"],
    "2cb": ["nexus", "bromo-mescaline", "4-bromo-2,5-dimethoxyphenethylamine"],
    "nitrous_oxide": ["laughing gas", "protoxyde d'azote", "gaz hilarant", "N2O",
                      "whippets", "MEOPA"],
    "phencyclidine": ["PCP", "angel dust", "poussière d'ange"],
    "ibogaine": ["iboga", "Tabernanthe iboga"],
    "mescaline": ["peyote", "peyotl", "San Pedro cactus", "mescalin"],
    "thc": ["THC", "delta-9-tetrahydrocannabinol", "cannabis",
            "marijuana", "weed", "dronabinol", "haschisch", "hashish"],
    "cannabidiol": ["CBD", "Epidiolex", "Epidyolex", "cannabis", "hemp", "chanvre"],
    "cannabinol": ["CBN", "cannabis"],
    "nabilone": ["Cesamet", "Canemes"],
    "rimonabant": ["Acomplia", "SR141716", "SR141716A"],
    "ketamine": ["special K", "ketalar"],
    "esketamine": ["S-ketamine", "S(+)-ketamine"],
    # The acronyms clinicians write: MPH (methylphenidate), DXM (dextromethorphan).
    "methylphenidate_d": ["MPH", "d-MPH", "dexmethylphenidate"],
    "methylphenidate_dl": ["MPH"],
    "paliperidone": ["9-hydroxyrisperidone"],
    "dextromethorphanbupropion": ["DXM"],
    "dextromethorphanquinidine": ["DXM"],
    "cocaine": ["coke", "crack", "benzoylmethylecgonine"],
    "nicotine": ["tobacco", "tabac", "cigarette", "vaping"],
    "caffeine": ["coffee", "cafe", "the", "tea", "guarana"],
    "methaqualone": ["quaalude", "mandrax"],
    "triiodothyronine": ["T3", "liothyronine", "thyroid hormone"],
    "methylfolate_l": ["L-methylfolate", "levomefolic acid", "5-MTHF", "vitamin B9",
                       "folate"],
    "valproate": ["valproic acid", "sodium valproate", "divalproex", "valproate semisodium"],
    "lithium": ["lithium carbonate", "lithium citrate"],
    # Loop diuretics: the reason NKCC1 is modeled at all, and both are better known
    # by their kidney indication than by their brain one.
    "furosemide": ["frusemide", "loop diuretic"],
    "bumetanide": ["loop diuretic"],
    "reserpine": ["rauwolfia", "Rauwolfia serpentina"],
    # The INN spelling the French label uses, where the roster id keeps the older BAN.
    "flupenthixol": ["flupentixol"],
    "dothiepin": ["dosulepin"],
    "loflazepate": ["ethyl loflazepate"],
}


# Non-receptor binding targets (a key) -> {name {en,fr}, type, system, regions,
# optional wikipedia}. Receptors already modeled in RECEPTORS are ALSO valid targets
# (a binding may use any receptor id directly); the generator merges them into the
# emitted target map automatically (linking the receptor so its lit regions come
# from its locations), so this table holds only the targets the receptor dataset
# lacks: the reuptake pumps (the core of the SSRIs/SNRIs/TCAs/stimulants), metabolic
# enzymes, ion channels, and a few receptor groups not modeled individually.
# ``type`` is a TARGET_TYPE_LABELS key (transporter / enzyme / ion_channel /
# vesicle_protein / receptor_group), which drives the merged "Receptors & targets"
# legend's swatch colour + tag. ``system`` is a RECEPTOR_FAMILY_LABELS key (or None,
# grouped under "Other") used to slot the target under its neurotransmitter heading
# next to the matching receptors. ``regions`` are structure *base* ids the viewer
# lights for this target (it expands each to both hemispheres), the editorial
# anatomical footprint, mirroring how RECEPTORS map a transmitter system onto the
# modeled structures; an empty list means "no modeled footprint" (listed but
# unfocusable, like a receptor stub). ``wikipedia`` is an optional reference URL
# (left absent -> the panel shows a TODO pill until a real link is verified).
DRUG_TARGETS: dict[str, dict[str, Any]] = {
    # --- Monoamine / GABA transporters (reuptake pumps) ----------------------
    "sert": {"name": {"en": "Serotonin transporter (SERT)",
                      "fr": "Transporteur de la sérotonine (SERT)"},
             "type": "transporter", "system": "serotonergic",
             "wikipedia": "https://en.wikipedia.org/wiki/Serotonin_transporter",
             "regions": ["raphe", "frontal", "temporal", "cingulate", "hippocampus",
                         "amygdala", "thalamus", "hypothalamus", "accumbens"]},
    "net": {"name": {"en": "Norepinephrine transporter (NET)",
                     "fr": "Transporteur de la noradrénaline (NET)"},
            "type": "transporter", "system": "adrenergic",
            "wikipedia": "https://en.wikipedia.org/wiki/Norepinephrine_transporter",
            "regions": ["locus_coeruleus", "frontal", "hippocampus", "thalamus",
                        "hypothalamus", "amygdala", "cerebellum"]},
    "dat": {"name": {"en": "Dopamine transporter (DAT)",
                     "fr": "Transporteur de la dopamine (DAT)"},
            "type": "transporter", "system": "dopaminergic",
            "wikipedia": "https://en.wikipedia.org/wiki/Dopamine_transporter",
            "regions": ["vta", "substantia_nigra", "caudate", "putamen",
                        "accumbens", "frontal"]},
    "gat": {"name": {"en": "GABA transporter (GAT)",
                     "fr": "Transporteur du GABA (GAT)"},
            "type": "transporter", "system": "gabaergic",
            "wikipedia": "https://en.wikipedia.org/wiki/GABA_transporter",
            "regions": ["frontal", "temporal", "thalamus", "hippocampus",
                        "cerebellum"]},
    # NKCC1 moves no transmitter: it imports chloride, setting the gradient that
    # decides whether opening a GABA-A channel hyperpolarizes a neuron or
    # depolarizes it. That is why it is filed under the GABA system despite being a
    # cotransporter, and why blocking it (bumetanide) is studied where that gradient
    # is thought to be immature or reverted. Do not confuse it with its
    # loop-diuretic sibling NKCC2 / SLC12A1, which GtoPdb itself labels the
    # "Kidney-specific Na-K-Cl symporter": that one is the kidney's, this one is in
    # neurons and glia.
    "nkcc1": {"name": {"en": "Na-K-2Cl cotransporter (NKCC1)",
                       "fr": "Cotransporteur Na-K-2Cl (NKCC1)"},
              "type": "cotransporter", "system": "gabaergic",
              "wikipedia": "https://en.wikipedia.org/wiki/Na-K-Cl_cotransporter",
              "regions": ["frontal", "temporal", "parietal", "occipital",
                          "hippocampus", "thalamus", "hypothalamus", "cerebellum",
                          "caudate", "putamen", "amygdala"]},
    "vmat2": {"name": {"en": "Vesicular monoamine transporter (VMAT2)",
                       "fr": "Transporteur vésiculaire des monoamines (VMAT2)"},
              "type": "transporter", "system": "dopaminergic",
              # A *vesicular* transporter: it loads monoamines into synaptic
              # vesicles, so inhibiting it DEPLETES releasable transmitter and
              # *lowers* the system's tone, the opposite of a plasma-membrane
              # reuptake transporter (SERT/DAT/NET). The viewer's flow overlay
              # reads this flag to sign the tone correctly (js/data/bindings.js toneSignOf).
              "vesicular": True,
              "wikipedia":
                  "https://en.wikipedia.org/wiki/Vesicular_monoamine_transporter_2",
              "regions": ["vta", "substantia_nigra", "raphe", "locus_coeruleus",
                          "caudate", "putamen"]},
    # --- Metabolic enzymes ---------------------------------------------------
    "mao_a": {"name": {"en": "Monoamine oxidase A (MAO-A)",
                       "fr": "Monoamine oxydase A (MAO-A)"},
              "type": "enzyme", "system": "serotonergic",
              "wikipedia": "https://en.wikipedia.org/wiki/Monoamine_oxidase_A",
              "regions": ["raphe", "locus_coeruleus", "vta", "substantia_nigra",
                          "midbrain", "pons", "medulla"]},
    "mao_b": {"name": {"en": "Monoamine oxidase B (MAO-B)",
                       "fr": "Monoamine oxydase B (MAO-B)"},
              "type": "enzyme", "system": "dopaminergic",
              "wikipedia": "https://en.wikipedia.org/wiki/Monoamine_oxidase_B",
              "regions": ["substantia_nigra", "vta", "raphe", "midbrain", "pons", "medulla"]},
    "ache": {"name": {"en": "Acetylcholinesterase",
                      "fr": "Acétylcholinestérase"},
             "type": "enzyme", "system": "cholinergic",
             "wikipedia": "https://en.wikipedia.org/wiki/Acetylcholinesterase",
             "regions": ["frontal", "temporal", "hippocampus", "thalamus",
                         "septal_nuclei"]},
    "bche": {"name": {"en": "Butyrylcholinesterase",
                      "fr": "Butyrylcholinestérase"},
             "type": "enzyme", "system": "cholinergic",
             "wikipedia": "https://en.wikipedia.org/wiki/Butyrylcholinesterase",
             "regions": ["frontal", "temporal", "hippocampus"]},
    "carbonic_anhydrase": {"name": {"en": "Carbonic anhydrase",
                                    "fr": "Anhydrase carbonique"},
                           "type": "enzyme", "system": None,
                           "wikipedia": "https://en.wikipedia.org/wiki/Carbonic_anhydrase",
                           "regions": []},
    "pde5": {"name": {"en": "Phosphodiesterase 5 (PDE5)",
                      "fr": "Phosphodiestérase 5 (PDE5)"},
             "type": "enzyme", "system": None,
             "wikipedia": "https://en.wikipedia.org/wiki/PDE5",
             "regions": []},
    # --- Ion channels / vesicle proteins -------------------------------------
    "nav": {"name": {"en": "Voltage-gated sodium channel",
                     "fr": "Canal sodique voltage-dépendant"},
            "type": "ion_channel", "system": None,
            "wikipedia": "https://en.wikipedia.org/wiki/Sodium_channel",
            "regions": ["frontal", "parietal", "temporal", "occipital",
                        "hippocampus", "thalamus"]},
    "cav": {"name": {"en": "Voltage-gated calcium channel",
                     "fr": "Canal calcique voltage-dépendant"},
            "type": "ion_channel", "system": None,
            "wikipedia":
                "https://en.wikipedia.org/wiki/Voltage-gated_calcium_channel",
            "regions": ["frontal", "temporal", "thalamus", "hippocampus"]},
    "cav_a2d": {"name": {"en": "Calcium channel α2δ subunit",
                         "fr": "Sous-unité α2δ du canal calcique"},
                "type": "ion_channel", "system": None,
                "wikipedia": "https://en.wikipedia.org/wiki/L-type_calcium_channel",
                "regions": ["frontal", "temporal", "thalamus", "hippocampus"]},
    "cav_t": {"name": {"en": "T-type calcium channel",
                       "fr": "Canal calcique de type T"},
              "type": "ion_channel", "system": None,
              "wikipedia": "https://en.wikipedia.org/wiki/T-type_calcium_channel",
              "regions": ["thalamus", "frontal", "temporal"]},
    # The skeletal-muscle calcium-release channel of the sarcoplasmic reticulum,
    # dantrolene's target. Peripheral like the muscle nAChR receptor: no brain
    # region is claimed (empty footprint), so a drug acting on it lights nothing
    # and drives no flow, while its binding still lists and sources normally.
    "ryr1": {"name": {"en": "Ryanodine receptor 1 (RyR1)",
                      "fr": "Récepteur de la ryanodine 1 (RyR1)"},
             "type": "ion_channel", "system": None,
             "wikipedia": "https://en.wikipedia.org/wiki/RYR1",
             "regions": []},
    # The enzyme that MAKES dopamine (and serotonin) out of its amino-acid
    # precursor, so it is the one enzyme here a drug can feed rather than only block:
    # levodopa is its substrate. Filed under the dopaminergic system because every
    # drug modeled against it is aimed at dopamine, not at 5-HTP.
    "aadc": {"name": {"en": "Aromatic L-amino acid decarboxylase (AADC)",
                      "fr": "Décarboxylase des acides aminés aromatiques (AADC)"},
             "type": "enzyme", "system": "dopaminergic",
             "wikipedia": "https://en.wikipedia.org/wiki/Aromatic_L-amino_acid_decarboxylase",
             "regions": ["substantia_nigra", "vta", "raphe", "locus_coeruleus",
                         "caudate", "putamen"]},
    # Catechol-O-methyltransferase, which degrades dopamine (and the other
    # catecholamines), so inhibiting it spares them: the ordinary enzyme direction.
    "comt": {"name": {"en": "Catechol-O-methyltransferase (COMT)",
                      "fr": "Catéchol-O-méthyltransférase (COMT)"},
             "type": "enzyme", "system": "dopaminergic",
             "wikipedia": "https://en.wikipedia.org/wiki/Catechol-O-methyltransferase",
             "regions": ["frontal", "temporal", "caudate", "putamen", "hippocampus"]},
    # The enzyme that DEGRADES GABA, so blocking it raises GABA tone. It sits
    # in the mitochondria of neurons and astrocytes rather than at the synapse,
    # which is why it is an enzyme target and not a transporter like GAT.
    "gaba_t": {"name": {"en": "GABA transaminase (GABA-T)",
                        "fr": "GABA transaminase (GABA-T)"},
               "type": "enzyme", "system": "gabaergic",
               "wikipedia": "https://en.wikipedia.org/wiki/4-Aminobutyrate_aminotransferase",
               "regions": ["frontal", "temporal", "thalamus", "hippocampus",
                           "cerebellum"]},
    "sv2a": {"name": {"en": "Synaptic vesicle protein 2A (SV2A)",
                      "fr": "Protéine 2A des vésicules synaptiques (SV2A)"},
             "type": "vesicle_protein", "system": None,
             "wikipedia": "https://en.wikipedia.org/wiki/SV2A",
             "regions": ["frontal", "temporal", "hippocampus", "thalamus"]},
    # --- Receptor groups -----------------------------------------------------
    # A `receptor_group` is a coarse target kept ONLY where its subtypes cannot be
    # split honestly: glutamate (expanding to all 10 iono/metabotropic subtypes would
    # over-claim), orexin/melanocortin (no subtype modeled), and α2 (its tone-setting
    # autoreceptor character lives on this group node, see alpha2 below). The
    # muscarinic / α1 / β / nicotinic families ARE split: their drug bindings are
    # authored directly against the individual subtype receptors (m1..m5, alpha1a..d,
    # beta1..3, nachr_a4b2/a7) in drugs_data.jsonl, so each subtype carries its own
    # measured per-subtype Ki (fetch_ki, CHRM1..5 / ADRA1A.. etc.) instead of an
    # aggregate, and the drug shows up when browsing that receptor. Their coarse
    # groups (muscarinic, alpha1, dopamine) exist only as the honest target for a
    # source that names the class and no subtype (a French RCP 5.1 "propriétés
    # anticholinergiques", "antidopaminergiques", "adrénolytiques"): binding such a
    # claim to m1..m5 would invent a subtype split the label never states.
    #
    # `subtypes` links a group to its modeled subtype receptor ids: a self-evident
    # taxonomy (α2 -> α2A/B/C/D), so it carries NO source (see CLAUDE.md "Nodes":
    # a group->subtype link is not a sourceable claim). The viewer uses it to list,
    # under the group panel's own interacting drugs, one collapsible dropdown per
    # subtype that has drugs of its own, so a subtype-specific binder (asenapine at
    # α2A) is reachable from the coarse α2 panel. Omit it for a group whose subtypes
    # are not modeled (orexin/melanocortin have no OX1R/OX2R/MC* receptor records).
    "alpha2": {"name": {"en": "α2 adrenergic receptors",
                        "fr": "Récepteurs α2 adrénergiques"},
               "type": "receptor_group", "system": "adrenergic",
               # The α2 family's dominant pharmacology is the presynaptic
               # *inhibitory autoreceptor* on noradrenergic neurons: an agonist
               # (clonidine) damps NA tone, an antagonist (mirtazapine, yohimbine)
               # disinhibits and raises it. Marked so the flow overlay signs the
               # tone (the specific 5-HT1x / D2/D3 autoreceptors carry this on their
               # own receptor records; a receptor_group has none, so it is set here).
               # Kept coarse (not split into alpha2a..d): the tone-setting autoreceptor
               # character lives on THIS group node's sign/synaptic flags, which the
               # individual alpha2a..d receptor records do not carry, so splitting
               # would silently drop the drug-flow overlay for clonidine / mirtazapine
               # / yohimbine.
               "sign": "inhibitory", "synaptic": "presynaptic",
               "subtypes": ["alpha2a", "alpha2b", "alpha2c", "alpha2d"],
               "wikipedia":
                   "https://en.wikipedia.org/wiki/Alpha-2_adrenergic_receptor",
               "regions": ["locus_coeruleus", "frontal", "hippocampus", "thalamus",
                           "hypothalamus", "midbrain", "pons", "medulla"]},
    "muscarinic": {"name": {"en": "Muscarinic acetylcholine receptors",
                            "fr": "Récepteurs muscariniques de l'acétylcholine"},
                   "type": "receptor_group", "system": "cholinergic",
                   "subtypes": ["m1", "m2", "m3", "m4", "m5"],
                   "wikipedia":
                       "https://en.wikipedia.org/wiki/Muscarinic_acetylcholine_receptor",
                   "regions": ["frontal", "parietal", "temporal", "occipital",
                               "cingulate", "hippocampus", "caudate", "putamen",
                               "accumbens", "thalamus"]},
    "alpha1": {"name": {"en": "α1 adrenergic receptors",
                        "fr": "Récepteurs α1 adrénergiques"},
               "type": "receptor_group", "system": "adrenergic",
               "subtypes": ["alpha1a", "alpha1b", "alpha1d"],
               "wikipedia": "https://en.wikipedia.org/wiki/Alpha-1_adrenergic_receptor",
               "regions": ["frontal", "parietal", "temporal", "occipital",
                           "hippocampus", "thalamus", "hypothalamus", "midbrain",
                           "pons", "medulla"]},
    "dopamine": {"name": {"en": "Dopamine receptors",
                          "fr": "Récepteurs de la dopamine"},
                 "type": "receptor_group", "system": "dopaminergic",
                 "subtypes": ["d1", "d2", "d3", "d4", "d5"],
                 "wikipedia": "https://en.wikipedia.org/wiki/Dopamine_receptor",
                 "regions": ["caudate", "putamen", "accumbens", "olfactory_bulb",
                             "substantia_nigra", "vta", "frontal", "amygdala",
                             "hypothalamus"]},
    "glutamate": {"name": {"en": "Glutamate receptors",
                           "fr": "Récepteurs du glutamate"},
                  "type": "receptor_group", "system": "glutamatergic",
                  "subtypes": ["nmda", "ampa", "kainate", "mglur1", "mglur2",
                               "mglur3", "mglur4", "mglur5", "mglur6", "mglur7"],
                  "wikipedia": "https://en.wikipedia.org/wiki/Glutamate_receptor",
                  "regions": ["frontal", "temporal", "hippocampus", "thalamus",
                              "cerebellum", "caudate", "putamen"]},
    "orexin": {"name": {"en": "Orexin receptors (OX1R/OX2R)",
                        "fr": "Récepteurs de l'orexine (OX1R/OX2R)"},
               "type": "receptor_group", "system": None,
               "wikipedia": "https://en.wikipedia.org/wiki/Orexin_receptor",
               "regions": ["hypothalamus", "locus_coeruleus", "raphe", "vta",
                           "thalamus"]},
    "melanocortin": {"name": {"en": "Melanocortin receptors",
                              "fr": "Récepteurs de la mélanocortine"},
                     "type": "receptor_group", "system": None,
                     "wikipedia":
                         "https://en.wikipedia.org/wiki/Melanocortin_receptor",
                     "regions": ["hypothalamus"]},
    # The migraine target. It is a heterodimer (the GPCR calcitonin receptor-like
    # receptor plus the accessory protein RAMP1), so it answers to two genes, which
    # is why the Allen pass keys it on both: neither alone IS the receptor.
    "cgrp": {"name": {"en": "CGRP receptor",
                      "fr": "Récepteur du CGRP"},
             "type": "peptide_receptor", "system": None,
             "wikipedia":
                 "https://en.wikipedia.org/wiki/Calcitonin_gene-related_peptide_receptor",
             "regions": ["cerebellum", "thalamus", "hypothalamus", "amygdala",
                         "pons", "medulla"]},
}

# Coarse kind of a non-receptor drug target -> {en,fr} legend tag. Receptors merged
# in by _build_drug_targets get the implicit "receptor" type (they keep their own
# sign swatch/classification, so they never need this tag). Object key order is the
# within-system row order's secondary sort (receptors first, then these in order).
TARGET_TYPE_LABELS: dict[str, str] = {
    "receptor": "Receptor",
    "transporter": "Transporter",
    # A cotransporter moves ions, not a transmitter, so it can never set a system's
    # tone the way a reuptake pump does. Its own type keeps that distinction visible
    # (and keeps `blocker` a legal action, which it is not on a reuptake pump).
    "cotransporter": "Ion cotransporter",
    "enzyme": "Enzyme",
    "ion_channel": "Ion channel",
    "vesicle_protein": "Vesicle protein",
    "receptor_group": "Receptor group",
    # A neuropeptide receptor. Its own type because the receptor legend groups by
    # neurotransmitter system and a peptide belongs to none of the modeled ones, so
    # it would otherwise have to borrow "receptor group", which it is not.
    "peptide_receptor": "Peptide receptor",
}
# Swatch + expression-dot colour per non-receptor target type (a transporter/enzyme/
# channel has no excit/inhib sign, so it can't reuse SIGN_COLORS like a receptor;
# colour by kind instead). Receptor-linked targets use their sign colour, never
# these. Emitted into meta.json (language-neutral), so the viewer hardcodes nothing.
TARGET_TYPE_COLORS: dict[str, str] = {
    "transporter": "#3fb6a8",      # teal
    "cotransporter": "#4a90d9",    # blue (an ion mover, not a transmitter pump)
    "enzyme": "#d8a23a",           # amber
    "ion_channel": "#7c83ff",      # periwinkle
    "vesicle_protein": "#5fb56a",  # green
    "receptor_group": "#9aa0a6",   # grey (coarse, like a stand-in)
    "peptide_receptor": "#c86fa8", # magenta
}
