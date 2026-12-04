"""Dose units a French product offers (corpus #27 ``bdpm_compo``): pure parsers, no I/O.

Read by ``tools/fetch/fetch_dose_units.py``, which joins the BDPM composition table
(``bdpm.load_compo``: one line per substance per product) with the product's RCP. A *dose
unit* is what a patient can actually take one of: a 37.5 mg tablet, a half of a scored
25 mg tablet, one drop of a 40 mg/ml solution. Everything here is a code read: a number is
kept only when the line or sentence it comes from states it.

>>> amount_mg("37,5 mg"), amount_mg("4,0000 g"), amount_mg("500 microgrammes")
(37.5, 4000.0, 0.5)
>>> per_of("comprimé pelliculé sécable", "un comprimé"), per_of("solution buvable en gouttes", "100 ml")
('tablet', 'drop')
"""
from __future__ import annotations

import re

from data_generators import formulations
from lib.corpora import bdpm

# Head noun of the BDPM product form -> the countable unit. The composition line's
# reference must name the same noun ("un comprimé"), which drops the table's glitches (a
# homeopathic drop solution whose line says "un comprimé").
COUNTABLE = {
    "comprimé": "tablet", "gélule": "capsule", "capsule": "capsule",
    "lyophilisat": "lyophilisate", "pastille": "lozenge",
}
# A sachet's form names its contents ("granulés en sachet"), so it is recognised by the
# reference alone.
SACHET_REFS = ("un sachet", "un sachet-dose")
ORAL_ROUTES = ("orale", "sublinguale", "buccale")

_NUM = r"\d+(?:[.,]\d+)?"
_UNITS = {"mg": 1.0, "milligramme": 1.0, "milligrammes": 1.0, "g": 1000.0,
          "gramme": 1000.0, "grammes": 1000.0, "µg": 0.001, "μg": 0.001,
          "microgramme": 0.001, "microgrammes": 0.001}
_AMOUNT = re.compile(rf"^({_NUM})\s*({'|'.join(sorted(_UNITS, key=len, reverse=True))})$",
                     re.IGNORECASE)
_VOLUME = re.compile(rf"^({_NUM})\s*ml\b", re.IGNORECASE)

# Drops per ml a dropper bottle can plausibly deliver; a derived figure outside it means
# the sentence was misread (or is about another substance), so nothing is published.
DROPS_PER_ML = (10.0, 60.0)


def number(text: str) -> float:
    return float(text.replace(",", "."))


def amount_mg(strength: str) -> float | None:
    """A composition strength ("37,5 mg", "4,0000 g", "250 µg") in mg, else None."""
    m = _AMOUNT.match(strength.strip())
    return number(m.group(1)) * _UNITS[m.group(2).lower()] if m else None


def volume_ml(reference: str) -> float | None:
    """A composition reference that is a volume ("100 ml", "1 mL de solution"), else None."""
    m = _VOLUME.match(reference.strip())
    return number(m.group(1)) if m else None


def per_of(form: str, reference: str) -> str | None:
    """The unit one composition line is per, or None when it is not one we model.

    Countable forms need the reference to name the same noun; a drop solution needs a
    volume reference (its strength is a concentration until the RCP gives the drop size).
    Any oral solution is a drop candidate (Nozinan 4% is a "solution buvable" dosed in
    drops): ``drop_size`` publishes nothing unless the RCP states a plausible drop.
    """
    form, ref = form.lower(), reference.lower().strip()
    if ref in SACHET_REFS:
        return "sachet"
    head = form.split()[0] if form.split() else ""
    if head in COUNTABLE and ref.split()[-1:] == [head]:
        return COUNTABLE[head]
    if ("gouttes" in form or "solution buvable" in form) and volume_ml(ref):
        return "drop"
    return None


def is_oral(product: dict) -> bool:
    route = product["route"].lower()
    return any(r in route for r in ORAL_ROUTES)


def release_of(product: dict) -> str:
    """The product's release type in the ``formulations.RELEASES`` vocabulary: its own
    classifier first, then ANSM's bare suffixes it does not know ("CHRONO", "LI",
    "RETARD", which ``bdpm.MODIFIED_RELEASE`` does) as extended release, else ``ir``."""
    text = f"{product['denomination']} {product['form']}"
    return formulations.classify(text) or ("xr" if bdpm.MODIFIED_RELEASE.search(text) else "ir")


def strength_line(lines: list[dict]) -> dict | None:
    """The composition line whose strength is the dose: the FT line (the active moiety,
    which the denomination states) when it has a readable amount, else the SA line."""
    for nature in ("FT", "SA"):
        for ln in lines:
            if ln.get("nature") == nature and amount_mg(ln.get("strength", "")) is not None:
                return ln
    return None


def compo_quote(line: dict) -> str:
    """The page-file line one composition row is quoted as (code copy, no judge)."""
    return (f"Composition: {line['element']} | {line['name']} | {line['strength']} | "
            f"{line['reference']} | {line['nature']}")


# --- drops -------------------------------------------------------------------------

# "5 gouttes correspondent à 5 mg de cyamémazine", "1 goutte = 0,1 mg de clonazépam",
# "Chaque goutte contient 1 mg d'escitalopram", "chaque goutte de la solution buvable
# contient 0,1 mg d'halopéridol". The substance must follow, or "Chaque goutte contient
# 4,8 mg d'éthanol" would size escitalopram's drop.
_DROP_AMOUNT = re.compile(
    rf"\b(chaque|une|\d+)\s+gouttes?(?:\s+de\s+(?:la\s+)?solution(?:\s+buvable)?)?\s*"
    rf"(?:=|contien(?:t|nent)|correspond(?:ent)?\s+à|"
    rf"équivau(?:t|lent)\s+à|soit)\s*({_NUM})\s*(mg|µg|μg|microgrammes?)\s+(?:de\s+|d['’]\s*)?"
    rf"((?:\S+\s*){{1,4}})", re.IGNORECASE)
# "1 ml de solution correspond à 20 gouttes", "1 mL de solution = 40 gouttes",
# "1 ml contient 30 gouttes".
_DROPS_IN_ML = re.compile(
    rf"\b({_NUM})\s*ml(?:\s+de\s+solution)?\s*(?:=|contient|correspond\s+à|équivaut\s+à)\s*"
    rf"(\d+)\s+gouttes", re.IGNORECASE)


def _names_substance(words: str, names: set[str]) -> bool:
    """True when one of the first words after the amount is the drug (a 6-letter folded
    prefix, so "cyamémazine" and "CYAMEMAZINE" agree and "pipampérone base" passes)."""
    return any(w[:6] == n[:6] for w in bdpm.fold(words).split() for n in names if len(w) >= 6)


def drop_size(sentences: list[str], names: set[str], mg_per_ml: float
              ) -> tuple[float, str] | None:
    """``(mg per drop, the sentence stating it)`` from an RCP's lines, or None.

    A sentence giving mg per drop wins; else one giving drops per ml is divided into the
    composition's concentration. Either way the implied drops per ml must fall within
    ``DROPS_PER_ML``, so a misread sentence publishes nothing.
    """
    def plausible(mg: float) -> bool:
        return mg > 0 and DROPS_PER_ML[0] <= mg_per_ml / mg <= DROPS_PER_ML[1]

    for s in sentences:
        for m in _DROP_AMOUNT.finditer(s):
            if not _names_substance(m.group(4), names):
                continue
            count = 1.0 if m.group(1).lower() in ("chaque", "une") else number(m.group(1))
            mg = number(m.group(2)) * _UNITS[m.group(3).lower()] / count
            if count and plausible(mg):
                return round(mg, 4), s
    for s in sentences:
        m = _DROPS_IN_ML.search(s)
        if m and number(m.group(1)):
            mg = mg_per_ml * number(m.group(1)) / number(m.group(2))
            if plausible(mg):
                return round(mg, 4), s
    return None


# --- score lines -------------------------------------------------------------------

# A score line that only eases swallowing ("elle ne le divise pas en doses égales",
# "uniquement pour faciliter la prise") or a tablet that must not be cut overrides a
# "sécable" form: the label says halving does not give a known dose.
_NO_SPLIT = re.compile(
    r"pas\s+(?:en\s+)?(?:deux\s+)?(?:demi-)?doses?\s+égales|(?:uniquement|seulement|que)\s+"
    r"(?:pour|de|à)\s+faciliter\s+la\s+prise|(?:\bne\s+(?:\w+\s+)?pas|\bsans|\bnon|\bni)\b"
    r"[^.;]{0,50}?\b(?:divis|coup|cass|fractionn)", re.IGNORECASE)
# "Le comprimé peut être divisé en doses égales", "... en quatre doses égales".
_SPLIT = re.compile(r"divis\w*\s+en\s+(?:(deux|2|quatre|4)\s+)?(?:(?:doses?|parties?)\s+égales|demi-doses)",
                    re.IGNORECASE)
_FOUR = ("quatre", "4")


def parts_of(form: str, sentences: list[str]) -> tuple[int, str | None]:
    """``(equal pieces one tablet gives, the RCP sentence deciding it or None)``.

    The RCP wins over the form: a sentence denying an equal split gives 1, one stating it
    gives 2 (4 when it says four). Else the form: "quadrisécable" 4, "sécable" 2, else 1.
    ``None`` as the sentence means the form decided (or nothing did).
    """
    for s in sentences:
        if _NO_SPLIT.search(s):
            return 1, s
    for s in sentences:
        m = _SPLIT.search(s)
        if m:
            return (4 if (m.group(1) or "").lower() in _FOUR else 2), s
    form = form.lower()
    return (4, None) if "quadrisécable" in form else (2, None) if "sécable" in form else (1, None)
