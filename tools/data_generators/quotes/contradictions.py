"""Where one corpus **denies** what another states (the ``contradicted`` badge).

Every other doubt this package records is about a quote's *reach*: the sentence is on
the page, but it may not be about this node (see ``uncertainty.py``). This one is about
a quote's *truth*, and it is the only kind the dataset cannot settle: two graded,
quote-gated sources say opposite things, and picking a winner would mean asserting a
judgement neither corpus makes.

The recurring shape, and the reason this file exists at all, is **in vitro vs in vivo**.
A prescriber's manual states an interaction as a bare fact ("Inhibits CYP3A4"); the
pharmacology literature qualifies it ("in vivo, ... do not significantly affect the
activity of ... CYP3A4"). Both sentences are real. The laboratory effect exists and the
bedside effect does not, and a terse bullet has no room to say so. Dropping the row would
hide what the manual prints; keeping it silently would let the reader believe something
the better-evidenced source contradicts. So the row ships, flagged, with the denial
quoted underneath it.

**Hand-curated, unlike the three derived flags in** ``uncertainty.py``. A scan for
"negation sentence naming an isoform this drug modulates" over the stored articles
returns six pairs, of which three are not contradictions at all:

* a caveat scoped to two named substrates ("bupropion does not seem to affect the
  concentrations of CYP2D6 substrates fluoxetine and paroxetine") is a *detail of* the
  inhibition, not a denial of it;
* an exception clause ("interactions are considered unlikely ... **with possible
  exceptions such as** CYP2A6 substrates") actually affirms the interaction while its
  words read as a negation.

At a 50% false-positive rate the derivation would encode its own errors as doubt, which
is worse than the silence it replaces. So each entry below was read in context and
written by hand, and the ordinary quote gate (``check_data.py`` family 5) still confirms
it verbatim on the cited page, exactly like the claim it doubts.

One table, :data:`CONTRADICTIONS`, keyed by the doubted node's **citation site** (the
grammar of ``tools/sourcing/citation_site.py``, the same address a judge verdict names),
each mapping to the denying source(s). Any node-shaped site of any kind can be doubted
with a data-only edit, at the precision the site gives: the metabolism row
(``drug:<id>/enzymes[<enzyme>:<role>]``) or only its tier sub-claim (``.../strength``), one
receptor classification attribute (``receptor:<id>/classification[<attr>]``), one binding
of several on a target (``drug:<id>/bindings[<target>:<action>]``), a per-parent metabolite
link (``drug:<id>/metabolites[<metabolite>]``), a receptor effect, a workup row, and so on.
A drug's ``half_life`` / ``tmax`` (``drug:<id>/half_life``, ``.../formulations[<release>]/tmax``)
can be named too: the value dict stands for the node and carries the bullet. Any other flat
facet stored as ``*_sources`` on its owner is not a node dict and cannot be named
(``citation_site.node_index``).

``generate_data.py`` raises if a site names no emitted node (or two), and ``check_data.py``
fails on the same, so a re-run of a fetcher cannot silently strip the flag and leave the
contradiction unmarked.
"""
from __future__ import annotations

from typing import Any


def _wiki(slug: str, quote: str, llm: str = "opus") -> dict[str, Any]:
    """A denial read off the stored English article (corpus #9), graded like any quote."""
    return {"corpus": "wikipedia_pharm", "page": slug, "quote": quote,
            "provenance": "verified", "llm": llm}


def _book(corpus: str, page: int, quote: str, llm: str = "opus") -> dict[str, Any]:
    """A denial read off a book corpus page, judged like any LLM-picked quote."""
    return {"corpus": corpus, "page": page, "quote": quote,
            "provenance": "verified", "llm": llm}


def _dailymed(setid: str, quote: str, llm: str = "opus") -> dict[str, Any]:
    """A denial read off a stored US label (corpus #14, ``page`` = set id), judged like
    any LLM-picked quote. The label is stored by ``fetch_dailymed.QUOTE_LABELS``."""
    return {"corpus": "dailymed", "page": setid, "quote": quote,
            "provenance": "verified", "llm": llm}


def _bdpm_rcp(cis: str, quote: str, llm: str = "opus") -> dict[str, Any]:
    """A denial read off a stored French RCP section 4.x / 5.1 (corpus #24, ``page`` =
    product CIS), judged like any LLM-picked quote."""
    return {"corpus": "bdpm_rcp", "page": cis, "quote": quote,
            "provenance": "verified", "llm": llm}


def _gtopdb_class(target_id: int, quote: str) -> dict[str, Any]:
    """A transduction row read off the GtoPdb classification page (corpus #12): a table
    row copied by code, so it needs no judge (the corpus is ``machine``)."""
    return {"corpus": "gtopdb_class", "page": target_id, "quote": quote,
            "provenance": "verified"}


def _gtopdb_ki(ligand: str, quote: str) -> dict[str, Any]:
    """A ligand-target interaction row read off the GtoPdb ki page (corpus #11, ``page`` =
    ligand slug): copied by code, so no judge (the corpus is ``machine``)."""
    return {"corpus": "gtopdb_ki", "page": ligand, "quote": quote, "species": "Human",
            "provenance": "verified"}


def _pdsp(ki_id: int, radioligand: str, reference: str) -> dict[str, Any]:
    """A measurement read off the PDSP Ki CSV (corpus #5, cited by row like a binding's
    own Ki and gated by check_data family 8): here an inactive ceiling, "> 10000 nM"."""
    return {"corpus": "pdsp_ki", "ki_id": ki_id, "value_nm": 10000,
            "species": "HUMAN", "preparation": "CLONED", "radioligand": radioligand,
            "reference": reference, "note": ">", "provenance": "verified"}


def _europepmc(pmid: str, quote: str, llm: str = "opus") -> dict[str, Any]:
    """A sentence read off a stored Europe PMC abstract (corpus #17, ``page`` = PMID),
    judged like any LLM-picked quote."""
    return {"corpus": "europepmc", "page": pmid, "quote": quote,
            "provenance": "verified", "llm": llm}


# Each value is one denying source, or a list of them (one denial may need two sentences,
# or two corpora deny the same claim): one bullet either way, citing them all. Grouped by
# doubted node kind for the reader only; the site says it all.
# Stahl's d-methylphenidate T½ line (p.513), the denial of two other values below.
_D_MPH_HALF_LIFE = _book("stahl", 513, "Mean plasma elimination half-life approximately "
                         "2.2 hours (same as d,lmethylphenidate)")

CONTRADICTIONS: dict[str, dict[str, Any] | list[dict[str, Any]]] = {
    # --- metabolism rows (the isoform touches the drug at all) ---
    # Stahl's fluoxetine monograph (p.331) prints a bare "Inhibits CYP3A4". Wikipedia
    # cites Sager et al. 2014 (Clin Pharmacol Ther 95:653), whose whole subject is the
    # in vitro -> in vivo correlation for exactly these isoforms: the inhibition is real
    # in the dish and not at the bedside.
    "drug:fluoxetine/enzymes[cyp3a4:inhibitor]": _wiki(
        "fluoxetine",
        "In vivo, fluoxetine and norfluoxetine do not significantly affect the "
        "activity of CYP1A2 and CYP3A4"),
    # Stahl p.83 states "Induces CYP3A4 (and slightly CYP1A2)" for armodafinil, carrying
    # its own hedge. The article denies the CYP1A2 half outright, and pointedly: the
    # induction is modafinil's, not its R-enantiomer's.
    "drug:armodafinil/enzymes[cyp1a2:inducer]": _wiki(
        "armodafinil",
        "In contrast to modafinil, however, armodafinil does not induce CYP1A2"),
    # Stahl p.553 already hedges ("Inhibits CYP2C19 (and perhaps CYP2C9)"), so this one
    # is a disagreement the weaker source half-anticipates. Kept flagged rather than
    # dropped: the hedge is Stahl's, the denial is the article's, and neither is ours.
    "drug:modafinil/enzymes[cyp2c9:inhibitor]": _wiki(
        "modafinil",
        "However, other in-vitro work has shown no significant inhibition of CYP2C9"),

    # --- metabolism tiers: Stahl and the CYP pass agree each isoform clears / is
    # inhibited by the drug, they disagree on the tier. The row's isoform claim stays
    # green, only the tier goes orange. ---
    # Stahl p.210: "to a lesser extent by CYP2D6". The article's drugbox says the
    # opposite, though its own pharmacokinetics prose names CYP1A2 as primary: the
    # article disagrees with itself, which is exactly why neither side is picked.
    "drug:clozapine/enzymes[cyp2d6:substrate]/strength": _wiki(
        "clozapine", "Liver , by several CYP isozymes mainly via CYP2D6"),
    "drug:fluvoxamine/enzymes[cyp1a2:substrate]/strength": _wiki(
        "fluvoxamine",
        "fluvoxamine is metabolized primarily by CYP2D6 and to a minor extent by "
        "CYP1A2"),
    # Stahl p.770 "weakly at low doses"; the article's "moderate" is in vitro, but the
    # sentences after it report a dose-dependent rise of CYP2D6 substrates in humans.
    "drug:sertraline/enzymes[cyp2d6:inhibitor]/strength": _wiki(
        "sertraline", "Sertraline is a moderate inhibitor of CYP2D6 and CYP2B6 in vitro"),
    # AGNP Table 1 lists CYP3A4 as a bromazepam substrate. Wikipedia cites Oda Manami's
    # 2003 team at Oita Medical University, which found itraconazole (a known CYP3A4
    # inhibitor) did not affect bromazepam's metabolism, concluding CYP3A4 "was not the
    # responsible enzyme." Two graded sources, opposite verdicts on one isoform.
    # (Entry written and judged by mistral-5-flash.)
    "drug:bromazepam/enzymes[cyp3a4:substrate]": _wiki(
        "bromazepam",
        "In 2003, a team led by Oda Manami at Oita Medical University reported that "
        "CYP3A4 , a member of the Cytochrome P450 family, was not the responsible enzyme "
        "since itraconazole , a known inhibitor of CYP3A4, did not affect its metabolism.",
        llm="mistral-5-flash"),
    # The FDA XCOPRI label counts oxidation via CYP2E1, CYP2A6 and CYP2B6 among the
    # "primary metabolic pathways" (its "to a lesser extent" hedge covers only
    # CYP2C19 and CYP3A4/5), while Wikipedia says the same three enzymes "play
    # smaller roles". Two graded sources, opposite tiers on one isoform. The stored
    # minor tier is not rewritten; the label's sentence is quoted underneath it.
    # (Entry written and judged by mistral-5-flash.)
    "drug:cenobamate/enzymes[cyp2e1:substrate]/strength": _dailymed(
        "565c2126-57ae-4e29-b443-723bbe7e2072",
        "The primary metabolic pathways are by glucuronidation via UGT2B7 and to a "
        "lesser extent by UGT2B4, and by oxidation via CYP2E1, CYP2A6, CYP2B6, and to "
        "a lesser extent by CYP2C19 and CYP3A4/5.",
        llm="mistral-5-flash"),
    "drug:cenobamate/enzymes[cyp2a6:substrate]/strength": _dailymed(
        "565c2126-57ae-4e29-b443-723bbe7e2072",
        "The primary metabolic pathways are by glucuronidation via UGT2B7 and to a "
        "lesser extent by UGT2B4, and by oxidation via CYP2E1, CYP2A6, CYP2B6, and to "
        "a lesser extent by CYP2C19 and CYP3A4/5.",
        llm="mistral-5-flash"),
    "drug:cenobamate/enzymes[cyp2b6:substrate]/strength": _dailymed(
        "565c2126-57ae-4e29-b443-723bbe7e2072",
        "The primary metabolic pathways are by glucuronidation via UGT2B7 and to a "
        "lesser extent by UGT2B4, and by oxidation via CYP2E1, CYP2A6, CYP2B6, and to "
        "a lesser extent by CYP2C19 and CYP3A4/5.",
        llm="mistral-5-flash"),

    # --- receptor classification attributes a corpus states otherwise. The sourcing
    # pass never rewrites data to match a source, so these were reported as conflicts
    # and kept. ---
    # We say postsynaptic; the article gives it a presynaptic autoreceptor role.
    "receptor:5ht5a/classification[synaptic]": _wiki(
        "5_ht5a_receptor", "It also appears to serve as a presynaptic serotonin autoreceptor"),
    # mGluR6 (we say postsynaptic) was read and left out: the only candidate is a
    # group-level sentence ("groups II and III are mostly located on presynaptic
    # elements") that never names mGluR6 and goes on to say both sites occur.
    # We say modulatory; Gs coupling (adenylyl cyclase up) points excitatory, the same
    # transduction-to-sign reading corpus #12 uses.
    "receptor:a2a/classification[sign]": _wiki(
        "adenosine_a2a_receptor",
        "The A 2A receptor binds with the G s protein at the intracellular site of the "
        "receptor"),
    # We say modulatory; Stahl Essential reads MT1 as inhibiting SCN neurons.
    "receptor:mt1/classification[sign]": _book(
        "stahl_essential", 455,
        "MT1-mediated inhibition of neurons in the suprachiasmatic nucleus (SCN)"),
    # We say modulatory; GtoPdb lists one primary transducer, Gi/Go, which the corpus #12
    # transduction-to-sign reading maps to inhibitory (the a2a reading, mirrored).
    "receptor:h4/classification[sign]": _gtopdb_class(
        265, "H4 receptor (HRH4), GtoPdb target 265 | transduction: Gi/Go family | "
             "effectors: Phospholipase C stimulation"),
    "receptor:mt2/classification[sign]": _gtopdb_class(
        288, "MT2 receptor (MTNR1B), GtoPdb target 288 | transduction: Gi/Go family | "
             "effectors: Adenylyl cyclase inhibition, Phospholipase C stimulation"),
    # cb1 is read and left out: GtoPdb's Gi/Go row is a brake on transmitter release,
    # and its own sources say it brakes excitatory and inhibitory release alike, which
    # is what modulatory means here (docs/SOURCING_GAPS.md, receptor_sign).

    # --- drug bindings another corpus describes otherwise. The binding's own note and
    # sources stay as they are; the bullet quotes the other corpus underneath. ---
    # The note (Wikipedia, verified) puts etomidate at the beta+/alpha- transmembrane
    # site of beta2/beta3-containing GABA-A receptors; Stahl Essential p338 groups it with
    # the general anesthetics binding at the neuroactive-steroid sites. Neither is edited.
    "drug:etomidate/bindings[gaba_a:modulator]": _book(
        "stahl_essential", 338,
        "Certain general anesthetics (e.g., propofol, etomidate, alphaxolone, alfadalone) "
        "also bind at the same sites as neuroactive steroids"),

    # Stahl p.31 hedges a D2 partial agonism ("May be a partial agonist at dopamine 2
    # receptors ...") beside the D2 blockade it also states: two bindings on one target,
    # and only the partial agonism is denied. Tadori 2012 ran exactly the assay that
    # separates the two (cAMP in cells expressing human D2, beside aripiprazole and the
    # partial agonists) and amisulpride came out an antagonist; GtoPdb's curated rows and
    # the article's pharmacology lead say antagonist and nothing else.
    "drug:amisulpride/bindings[d2:partial_agonist]": [
        _europepmc(
            "22568121",
            "Antipsychotics (risperidone, olanzapine, amisulpride, sulpiride and "
            "perphenazine) which displayed antidepressive effects in schizophrenia "
            "patients behaved as preferential antagonists in cells expressing D2 "
            "receptors compared to cells expressing D3 receptors."),
        _gtopdb_ki(
            "amisulpride",
            "amisulpride at D2 receptor (DRD2, Human): Antagonist / Antagonist, pKi 7.8 "
            "[PMID 1975644]"),
        _wiki(
            "amisulpride",
            "Amisulpride functions primarily as a dopamine D 2 and D 3 receptor "
            "antagonist"),
    ],

    # Wikipedia (citing Kleckner 1999, NR2B-selective block) says felbamate "does cause
    # pharmacological inhibition of NMDA receptors"; the French RCP 5.1 (Taloxa) reports
    # in vitro assays where it did not antagonise NMDA neurotoxicity and concludes the
    # opposite in so many words. Two graded sources, opposite verdicts on one binding.
    "drug:felbamate/bindings[nmda:antagonist]": _bdpm_rcp(
        "60223278",
        "le felbamate est dénué de propriétés excito-toxiques et n'antagonise pas les "
        "effets neuro-toxiques du NMDA, du kaïnate ou du quisqualate in vitro ; ce n'est "
        "donc pas un antagoniste du NMDA."),

    # Wikipedia (prose and its Ki table) calls methysergide a 5-HT2B antagonist; GtoPdb's
    # curated human assay records it as a (partial) agonist. The agonism is often credited
    # to its metabolite methylergonovine (modeled as such), so the parent's own direction
    # is genuinely disputed: the binding keeps its source, the bullet shows the other.
    "drug:methysergide/bindings[5ht2b:antagonist]": _gtopdb_ki(
        "methysergide",
        "methysergide at 5-HT2B receptor (HTR2B, Human): Agonist / Partial agonist, pKi "
        "8-9.4 [PMID 15322733]"),

    # --- active-metabolite links another corpus denies. The link and its own sources
    # stay; the bullet quotes the denial underneath it. ---
    # Stahl p.604 lists both samidorphan metabolites as active ("function as a mu opioid
    # receptor" agonist / antagonist); the Lybalvi label grants the same binding but
    # denies either one contributes at the bedside: the in vitro vs in vivo shape again.
    "drug:olanzapinesamidorphan/metabolites[n_dealkylated_samidorphan]": _dailymed(
        "32ffddd1-4e2b-45d9-9b36-bb730167ec80",
        "Neither metabolite contributes to the pharmacological effects of samidorphan"),
    "drug:olanzapinesamidorphan/metabolites[samidorphan_n_oxide]": _dailymed(
        "32ffddd1-4e2b-45d9-9b36-bb730167ec80",
        "Neither metabolite contributes to the pharmacological effects of samidorphan"),
    # Wikipedia (citing Seeman 2009, a D2High assay) states salvinorin A D2 partial
    # agonism. Roth 2002 ran the PDSP screen, D2 included (PDSP row 22214, same paper:
    # D2 at the 10000 nM inactive ceiling), and found nothing outside the kappa receptor.
    # The abstract names the screen, not D2 itself; the full text is not open access.
    "drug:salvinorin_a/bindings[d2:partial_agonist]": _europepmc(
        "12192085",
        "Salvinorin A had no significant activity against a battery of 50 receptors, "
        "transporters, and ion channels and showed a distinctive profile compared with the "
        "prototypic hallucinogen lysergic acid diethylamide."),
    # Wikipedia's lead lists 5-HT1B and 5-HT1D among MDMA's partial-agonist targets.
    # PDSP holds two independent human cloned-receptor screens, Setola 2003 and Ray
    # 2010, and both found MDMA inactive at each up to 10000 nM: a measured "does not
    # bind" against an uncited summary sentence.
    "drug:mdma/bindings[5ht1b:partial_agonist]": [
        _pdsp(50642, "3H-GR-125743", "Setola V, et al., 2003"),
        _pdsp(78899, "3H-5-CT", "Ray TS 2010"),
    ],
    "drug:mdma/bindings[5ht1d:partial_agonist]": [
        _pdsp(50641, "3H-GR-125743", "Setola V, et al., 2003"),
        _pdsp(78930, "3H-5-CT", "Ray TS 2010"),
    ],
    # --- pharmacokinetic durations (the value dict is the node) ---
    # Palonosetron's stored Tmax is the AKYNZEO label's ORAL figure, 4-5 h (capsules,
    # Table 8). The SAME label peaks intravenous palonosetron at the end of the
    # 30-minute infusion (Table 9), so the unqualified molecule-level claim conflates
    # two routes; the oral value is kept (no oral-only formulation node can hold it:
    # the label's title names both products and the BDPM has no oral product) and the
    # IV sentence is quoted as the denier so the UI states the discrepancy.
    # (Entry written and judged by mistral-5-flash.)
    "drug:palonosetron/tmax": _dailymed(
        "d53aad46-1dc6-4b09-a44c-8c175ffa53e6",
        "Following single intravenous doses of AKYNZEO for injection in patients or "
        "fosnetupitant in healthy subjects, C max of netupitant and palonosetron were "
        "achieved at the end of the 30-minute infusion (Table 9).",
        llm="mistral-5-flash"),
    # Stahl prints d-methylphenidate's mean T½ as 2.2 h "same as d,l-methylphenidate"
    # (p.513), yet its own d,l monograph gives 3.5 h (p.521); and the serdexmethylphenidate
    # monograph (p.757) gives d-methylphenidate 11.7 h (formed slowly from the prodrug,
    # so its apparent T½ tracks the conversion, which the bullet cannot say). Three
    # numbers for one molecule in one book: each value is flagged with the others quoted.
    "drug:methylphenidate_d/half_life": [
        _book("stahl", 521, "Average half-life of methylphenidate in adults is 3.5 hours "
              "(1.3–7.7 hours)"),
        _book("stahl", 757, "Mean plasma elimination halflife approximately 5.7 hours "
              "(serdexmethylphenidate) and 11.7 hours (d-methylphenidate)"),
    ],
    "drug:methylphenidate_dl/half_life": _D_MPH_HALF_LIFE,
    "drug:serdexmethylphenidate/half_life": _D_MPH_HALF_LIFE,
    # Dimenhydrinate's T½ is its diphenhydramine component's, 5-6 h per its article;
    # Stahl gives diphenhydramine itself about 8 h (p.264). One molecule, two values.
    "drug:diphenhydramine/half_life": _wiki(
        "dimenhydrinate", "The diphenhydramine component requires about 2 hours to reach "
        "peak concentration after either oral or sublingual administration of "
        "dimen\u00adhydrinate, and has a half-life of 5 \u2013 6 hours in healthy adults."),
    "drug:dimenhydrinate/half_life": _book(
        "stahl", 264, "Plasma half-life approximately 8 hours; may be longer in children "
        "and in the elderly"),
    # Stahl's clorazepate monograph (p.201) prints 40-50 h, which is the duration of its
    # active metabolite nordazepam; Rey 1979 measured the prodrug itself and found it
    # gone within hours. Same shape as the prodrug note on serdexmethylphenidate above.
    "drug:clorazepate/half_life": _europepmc(
        "37089",
        "Mean pharmacokinetic parameters for clorazepate were absorption half life 0.77 h "
        "in pregnant women and 0.56 h in non-pregnant women; elimination half life 1.3 h "
        "in pregnant women and 2.0 h in non-pregnant women"),
    # Stahl p.682 prints pitolisant's median T½ as 20 h; Wikipedia and the French RCP
    # (CIS 60227166) both give 10-12 h. The Wiki range is kept as the node value;
    # Stahl is flagged as the denying source. (Entry written and judged by
    # mistral-5-flash, not opus like the older entries above.)
    "drug:pitolisant/formulations[ir]/half_life": _book(
        "stahl", 682, "Median half-life approximately 20 hours", llm="mistral-5-flash"),
    # Metopimazine's stored T1/2 is the French RCP's 4 h 30 (CIS 61183089), held on the
    # odt formulation. Two sources sit outside it: Wikipedia's "approximately two hours"
    # (an adult claim) and PMID 26171218's measured 2.18 h, which that paper took in
    # CHILDREN (0.33 mg/kg oral), so part of the gap may be age physiology rather than
    # error; both are flagged so the UI states the discrepancy either way. (Entry
    # written and judged by mistral-5-flash, not opus like the older entries above.)
    "drug:metopimazine/formulations[odt]/half_life": [
        _wiki("metopimazine", "the elimination half-life is approximately two hours",
              llm="mistral-5-flash"),
        _europepmc("26171218", "MPZ is quickly absorbed with a median C max of 17.2 ng/mL "
                   "at one hour and its half-life is 2.18 h.", llm="mistral-5-flash"),
    ],
    # Ethosuximide's stored T1/2 is the French RCP's ~60 h in adults (CIS 68481191; the
    # same sentence gives ~30 h in children, a demographics matter, not this node).
    # Wikipedia's drugbox prints 53 h, outside the label value, so the label wins and
    # the wiki figure is flagged. (Entry written and judged by mistral-5-flash.)
    "drug:ethosuximide/formulations[ir]/half_life": _wiki(
        "ethosuximide", "Elimination half-life | 53 hours", llm="mistral-5-flash"),
    # Etomidate's stored T1/2 is the French RCP's terminal ~3-5 h (CIS 63444171), which
    # Wikipedia's own body text agrees with (elimination 2.9-5.3 h). Wikipedia's drugbox
    # prints "75 minutes" (the redistribution/metabolism half-time), outside the label
    # range, so the label wins and the drugbox figure is flagged. (Entry written and
    # judged by mistral-5-flash.)
    "drug:etomidate/formulations[injection]/half_life": _wiki(
        "etomidate", "Elimination half-life | 75 minutes", llm="mistral-5-flash"),
    # Ondansetron's stored T1/2 is the French RCP's terminal ~3 h (CIS 60530882; the same
    # RCP allows up to 5 h in the elderly, a demographics matter). Wikipedia's drugbox
    # prints 5.7 h, outside the label value, so the label wins and the wiki figure is
    # flagged. (Entry written and judged by mistral-5-flash.)
    "drug:ondansetron/formulations[ir]/half_life": _wiki(
        "ondansetron", "Elimination half-life | 5.7 hours", llm="mistral-5-flash"),
    # Carbidopa's stored T1/2 is the dailymed label's full observed range 0.7-4 h (the
    # same line gives the average as 1.6-2 h). Wikipedia's drugbox prints a bare 2 h,
    # inside the label range but without its spread; per the dataset's rule that an
    # encompassing range still flags the narrower claim (the spread is information about
    # reliability), the wiki figure is flagged. (Entry written and judged by
    # mistral-5-flash.)
    "drug:carbidopa/formulations[ir]/half_life": _wiki(
        "carbidopa", "Elimination half-life | 2 hours", llm="mistral-5-flash"),
    # Entacapone's stored T1/2 is the dailymed label's full observed range 0.3-4.5 h (the
    # same line gives the average as 0.8-1 h). Two sources sit inside that range but
    # report narrower values: Wikipedia's drugbox (0.4-0.7 h) and the French RCP's
    # beta-phase 30 min (CIS 65562898), which measures a specific elimination phase
    # rather than the overall half-life. Both are flagged so the UI states the spread
    # discrepancy. (Entry written and judged by mistral-5-flash.)
    "drug:entacapone/formulations[ir]/half_life": [
        _wiki("entacapone", "Elimination half-life | 0.4–0.7 hours",
              llm="mistral-5-flash"),
        _bdpm_rcp("65562898",
                  "Environ 92 % de la dose est éliminée lors de la phase β avec une "
                  "demi-vie d’élimination courte de 30 minutes.",
                  llm="mistral-5-flash"),
    ],
    # Pentazocine's stored T1/2 is the dailymed label's range 1.5-10 h (the same line
    # gives the mean as 3.6 h). Wikipedia's drugbox prints 2-3 h, inside the label range
    # but far narrower; the spread discrepancy is flagged per the dataset's rule.
    # (Entry written and judged by mistral-5-flash.)
    "drug:pentazocine/formulations[ir]/half_life": _wiki(
        "pentazocine", "Elimination half-life | 2 to 3 hours", llm="mistral-5-flash"),
    # Lormetazepam's stored T1/2 is the French RCP's terminal-phase 13.6 h (CIS 60186584;
    # the same RCP describes a biphasic elimination of 2-2.5 h then ~10 h, and a
    # glucuronide metabolite with its own T1/2). Wikipedia's drugbox prints 10-12 h,
    # outside the label's terminal value, so the label wins and the wiki figure is
    # flagged. (Entry written and judged by mistral-5-flash.)
    "drug:lormetazepam/formulations[ir]/half_life": _wiki(
        "lormetazepam", "Elimination half-life | 10–12 hours", llm="mistral-5-flash"),
    # Propofol is genuinely multiphasic: the French RCP (CIS 62286195) gives a
    # distribution half-life of 2-4 min and a beta-phase elimination of 30-60 min, while
    # Wikipedia's drugbox prints 1.5-31 h and its body text says 2-24 h. The stored value
    # is the RCP's beta-phase (the phase that governs clinical offset after infusion);
    # both wiki figures are flagged so the UI shows how phase-dependent this drug's
    # half-life is. (Entry written and judged by mistral-5-flash.)
    "drug:propofol/formulations[injection]/half_life": [
        _wiki("propofol", "Elimination half-life | 1.5–31 hours",
              llm="mistral-5-flash"),
        _wiki("propofol",
              "The half-life of elimination of propofol has been estimated to be between "
              "2 and 24 hours.", llm="mistral-5-flash"),
    ],
    # Retroactive flags (user rule: an encompassing range still flags the narrower
    # claim, because the spread is information about reliability). The stored values
    # below are label ranges that encompass the wiki figure; the wiki figure is quoted
    # as the denier. (Entries written and judged by mistral-5-flash.)
    # Atropine: stored BDPM 2-5 h (CIS 63358772) encompasses wiki's bare 2 h.
    "drug:atropine/formulations[injection]/half_life": _wiki(
        "atropine", "Elimination half-life | 2 hours", llm="mistral-5-flash"),
    # Naloxone: stored BDPM 1-2 h (CIS 62968616) encompasses wiki's 1-1.5 h.
    "drug:naloxone/formulations[injection]/half_life": _wiki(
        "naloxone", "Elimination half-life | 1–1.5 h", llm="mistral-5-flash"),
    # Tramadol: stored BDPM 5-7 h in healthy volunteers (CIS 60477650) encompasses
    # wiki's 6.3 h. (The same RCP's 12 h is a hepatic-impairment conditional, not a
    # denier.)
    "drug:tramadol/formulations[ir]/half_life": _wiki(
        "tramadol", "Elimination half-life | 6.3 ± 1.4 h", llm="mistral-5-flash"),
    # Phenobarbital: stored BDPM 50-140 h in adults (CIS 61475588) encompasses wiki's
    # 53-118 h.
    "drug:phenobarbital/formulations[ir]/half_life": _wiki(
        "phenobarbital", "Elimination half-life | 53–118 hours", llm="mistral-5-flash"),
    # Primidone: stored BDPM interval 4-22 h (CIS 65201684) encompasses wiki's 5-18 h.
    # The wiki drugbox line also lists phenobarbital and PEMA values (metabolites, not
    # this node); the full line is quoted verbatim as it appears on the page.
    "drug:primidone/formulations[ir]/half_life": _wiki(
        "primidone",
        "Elimination half-life | Primidone: 5-18 h, Phenobarbital: 75-120 h, PEMA: 16 h "
        "Time to reach steady state: Primidone: 2-3 days, Phenobarbital&PEMA 1-4weeks",
        llm="mistral-5-flash"),
    # Multiphasic drugs (user rule: flag these like propofol). The stored value picks one
    # phase; the denier quote names the other phase, so the UI shows how phase-dependent
    # the half-life is. (Entries written and judged by mistral-5-flash.)
    # Ketamine: stored Stahl beta-phase 2.5 h (p.413). The same Stahl line states the
    # alpha phase (10-15 min), a ~10x shorter distribution half-life; the quote is the
    # denier because it names the phase the stored value does not use.
    "drug:ketamine/half_life": _book(
        "stahl", 413,
        "Plasma half-life: alpha: 10–15 minutes; beta: 2.5 hours; 1–3 hours "
        "intramuscular; 2.5–3 hours orally; 12 hours norketamine",
        llm="mistral-5-flash"),
    # Methaqualone: stored wiki drugbox second phase 20-60 h. The same drugbox line
    # states the first phase (10-40 h); the quote is the denier because it names the
    # phase the stored value does not use.
    "drug:methaqualone/half_life": _wiki(
        "methaqualone", "Elimination half-life | Biphasic (10–40; 20–60 hours)",
        llm="mistral-5-flash"),
    # Trazodone: stored Stahl second phase 5-9 h (p.841). Wikipedia's body text gives
    # the elimination (second) phase as 4.1-14.6 h and the distribution (first) phase as
    # 3-6 h, a genuinely different range from Stahl's for the same phase.
    "drug:trazodone/half_life": _wiki(
        "trazodone",
        "The elimination of trazodone is biphasic: the first phase's half-life "
        "(distribution) is 3 to 6 hours, and the following phase's half-life "
        "(elimination) is 4.1 to 14.6 hours.",
        llm="mistral-5-flash"),
}
