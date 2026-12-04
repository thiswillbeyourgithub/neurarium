"""Structure collectives: the collective names textbooks give a set of modeled structures.

Node kind ``collectives`` (one node per collective, ``collectives.jsonl``). A collective
is a name ("striatum", "ventral striatum", "basal ganglia", ...) that a book defines as a
set of structures the viewer already models, so it is searchable and has its own panel
(members, the live Wikipedia lead, and the pathways in / out of the set, derived at
runtime from ``projections.jsonl``, never stored here).

A collective only names modeled structures (base ids, expanded to both hemispheres by
``generate_data._expand_bases``); a part a book lists that the viewer does not draw
(the olfactory tubercle of the ventral striatum) goes in ``unmodeled`` as text, never as
invented anatomy. Every membership is backed by a verbatim sentence from Kandel (#2),
Nieuwenhuys (#6) or Nolte (#26); Nolte's text layer drops some "l"s and ligatures, so
its quotes are copied as the page has them ("nuc eus", "diencepha ic").

``aliases`` are search-only (never rendered nor graded), like a structure's.

Built with the help of Claude Code.
"""
from __future__ import annotations

from typing import Any

from .provenance import _kandel, _nieuwenhuys, _nolte

WIKI = "https://en.wikipedia.org/wiki/"


def _c(cid: str, en: str, fr: str, title: str, structures: list[str],
       sources: list[dict], aliases: list[str] | None = None,
       unmodeled: list[dict[str, str]] | None = None) -> dict[str, Any]:
    return {"id": cid, "name": {"en": en, "fr": fr}, "structures": structures,
            "wikipedia": WIKI + title, "sources": sources,
            "aliases": aliases or [], "unmodeled": unmodeled or []}


# Ventral vs dorsal striatum in one sentence, cited by both.
_VENTRAL_DORSAL = _nieuwenhuys(
    415, "pass via the stria terminalis to the ventral as well as the dorsal striatum. "
         "The former includes the accumbens nucleus and certain striatal-like portions of "
         "the olfactory tubercle; the latter is composed of the caudate nucleus and the "
         "putamen")

COLLECTIVES: list[dict[str, Any]] = [
    _c("striatum", "Striatum", "Striatum", "Striatum",
       ["caudate", "putamen", "accumbens"],
       [_kandel(981, "The striatum (a collective term for the caudate nucleus and putamen; "
                     "see Figure 38–1)"),
        _nolte(478, "caudate nuc eus, and nuc eus accumbens together are referred to as "
                    "the striatum")],
       aliases=["neostriatum"]),
    _c("dorsal_striatum", "Dorsal striatum", "Striatum dorsal", "Dorsal_striatum",
       ["caudate", "putamen"], [_VENTRAL_DORSAL]),
    _c("ventral_striatum", "Ventral striatum", "Striatum ventral", "Ventral_striatum",
       ["accumbens"],
       [_VENTRAL_DORSAL,
        _nieuwenhuys(460, "In addition to the accumbens nucleus, the ventral striatum "
                          "comprises the ventromedial and caudoventral parts of both the "
                          "caudate nucleus and the putamen"),
        _nieuwenhuys(932, "which is why it is often designated as the limbic striatum")],
       aliases=["limbic striatum", "striatum limbique"],
       unmodeled=[{"en": "striatal-like portions of the olfactory tubercle",
                   "fr": "portions striatales du tubercule olfactif"},
                  {"en": "ventromedial and caudoventral parts of the caudate and putamen",
                   "fr": "parties ventromédiane et caudoventrale du caudé et du putamen"}]),
    _c("lentiform_nucleus", "Lentiform nucleus", "Noyau lenticulaire", "Lentiform_nucleus",
       ["putamen", "globus_pallidus"],
       [_nieuwenhuys(433, "The putamen is situated medial to the insula and constitutes, "
                          "with the pallidum or globus pallidus, the lentiform nucleus")],
       aliases=["lenticular nucleus"]),
    _c("corpus_striatum", "Corpus striatum", "Corps strié", "Corpus_striatum",
       ["caudate", "putamen", "globus_pallidus"],
       [_nieuwenhuys(218, "The corpus striatum is located lateral to the thalamus. It "
                          "consists of the caudate nucleus, the putamen and the globus "
                          "pallidus.")]),
    _c("basal_ganglia", "Basal ganglia", "Noyaux gris centraux", "Basal_ganglia",
       ["putamen", "caudate", "accumbens", "globus_pallidus", "subthalamic_nucleus",
        "substantia_nigra"],
       [_nolte(477, "hemisphere—the putamen, caudate, nucleus accumbens, and globus "
                    "pallidus—together with the diencepha ic subthalamic nucleus and the "
                    "substantia nigra of the rostra midbrain")],
       aliases=["basal nuclei", "ganglions de la base", "noyaux de la base"]),
    _c("diencephalon", "Diencephalon", "Diencéphale", "Diencephalon",
       ["thalamus", "hypothalamus", "pineal", "subthalamic_nucleus", "mammillary",
        "suprachiasmatic", "tuberomammillary"],
       [_nolte(401, "parts are the (1) epithalamus, which includes the pineal gland and a "
                    "few nearby neural structures, (2) dorsal thalamus, which is usually "
                    "referred to simply as the thalamus, (3) subthalamus, and (4) "
                    "hypothalamus"),
        _nolte(401, "the inferior surface of the hypothalamus (see Figs. 3.16 and 3.17), "
                    "which includes the mammillary bodies and the infundibular stalk"),
        _nolte(404, "The Subthalamus Includes the Subthalamic Nucleus and the Zona Incerta"),
        _nolte(448, "the suprachiasmatic nucleus, a small hypothalamic nucleus above the "
                    "optic chiasm"),
        _kandel(1048, "Histaminergic cell groups are mainly found in the tuberomammillary "
                      "nucleus and adjacent areas of the posterior hypothalamus (near the "
                      "mammillary body)")]),
    _c("brainstem", "Brainstem", "Tronc cérébral", "Brainstem",
       ["midbrain", "pons", "medulla", "locus_coeruleus", "raphe", "vta",
        "substantia_nigra", "periaqueductal_gray", "pedunculopontine",
        "laterodorsal_tegmental"],
       [_nolte(69, "brainstem is subdivided into the midbrain, which is continuous with the "
                   "diencephalon, the pons, and the medulla"),
        _kandel(408, "locus coeruleus, a nucleus of the brain stem with many complex "
                     "modulatory functions"),
        _kandel(410, "serotonergic neurons are found in and around the midline raphe nuclei "
                     "of the brain stem"),
        _kandel(1560, "neurons in the ventral tegmental area and substantia nigra pars "
                      "compacta of the midbrain"),
        _kandel(1072, "The periaqueductal gray, which surrounds the cerebral aqueduct in the "
                      "midbrain"),
        _nieuwenhuys(306, "Two cell masses, the laterodorsal tegmental (LDT) and "
                          "pedunculopontine tegmental (PPT) nuclei, both situated in the "
                          "tegmentum of the caudal midbrain and rostral pons")],
       aliases=["brain stem"]),
]
