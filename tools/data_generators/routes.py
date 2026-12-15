"""The administration routes a dose can be given by, shared by every kind that needs one.

One closed vocabulary (:data:`ROUTES`): route -> ``{en, fr, attests}``, where ``attests``
is the case-insensitive bilingual pattern a quote must match to name that route (EN
corpora + the French RCP). Order is display order.

Two kinds read it today and each takes the slice it needs, rather than keeping its own
copy: ``bioavailability`` drops ``intravenous`` (100% by definition, so never a node) and
``diazepam_equivalents`` keeps it (Cloos tabulates midazolam intravenously). The labels the
viewer shows come from one meta map, ``administration_routes``
(:func:`meta_labels`), covering every route whatever slice a kind gates on.

Built with the help of Claude Code.
"""
from __future__ import annotations

import re

from .caches import labels

ROUTES: dict[str, dict[str, str]] = {
    "oral": {"en": "oral", "fr": "orale",
             "attests": r"\boral|by mouth|per os|tablet|capsule|comprim|g[ée]lule"},
    "intravenous": {"en": "intravenous", "fr": "intraveineuse",
                    "attests": r"intra-?veno?u|intra-?veineu|\bi\.?v\.?(?![a-z])"},
    "intramuscular": {"en": "intramuscular", "fr": "intramusculaire",
                      "attests": r"intra-?muscula|\bi\.?m\.?(?![a-z])"},
    "subcutaneous": {"en": "subcutaneous", "fr": "sous-cutanée",
                     "attests": r"subcutan|sous-cutan|\bs\.?c\.?(?![a-z])"},
    "rectal": {"en": "rectal", "fr": "rectale", "attests": r"rectal|suppositor"},
    "sublingual": {"en": "sublingual", "fr": "sublinguale", "attests": r"sub-?lingu"},
    "buccal": {"en": "buccal", "fr": "buccale", "attests": r"buccal|jugal"},
    "intranasal": {"en": "intranasal", "fr": "intranasale",
                   "attests": r"\bnasal|intra-?nasal"},
    "transdermal": {"en": "transdermal", "fr": "transdermique",
                    "attests": r"transderm|\bpatch"},
    "inhaled": {"en": "inhaled", "fr": "inhalée", "attests": r"inhal"},
}


def without(*routes: str) -> dict[str, dict[str, str]]:
    """:data:`ROUTES` minus ``routes``, order kept (an unknown name raises, so a typo
    cannot silently leave the vocabulary whole).

    >>> list(without("intravenous"))[:2]
    ['oral', 'intramuscular']
    """
    unknown = [r for r in routes if r not in ROUTES]
    if unknown:
        raise ValueError(f"not routes: {', '.join(unknown)}")
    return {k: v for k, v in ROUTES.items() if k not in routes}


def named(text: str | None, vocab: dict[str, dict[str, str]] | None = None) -> list[str]:
    """Every route ``text`` names, in vocabulary order.

    >>> named("5 mg IV, or one 10 mg tablet")
    ['oral', 'intravenous']
    """
    table = ROUTES if vocab is None else vocab
    return [r for r in table
            if text and re.search(table[r]["attests"], text, re.IGNORECASE)]


def meta_labels(vocab: dict[str, dict[str, str]] | None = None) -> dict[str, dict[str, str]]:
    """The ``administration_routes`` meta map: route -> ``{en, fr}`` (the ``attests``
    patterns stay author-side, being a gate, not a label).

    >>> meta_labels()["oral"]
    {'en': 'oral', 'fr': 'orale'}
    """
    return labels(ROUTES if vocab is None else vocab)
