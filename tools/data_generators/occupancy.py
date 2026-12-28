"""How much of a target a dose of a drug occupies in the living human brain (PET / SPECT).

Node kind ``drug_occupancy`` (BETA): ONE node per (drug, target, measure, figures), read
off human PET / SPECT abstracts (Europe PMC #17, found by ``fetch_europepmc.py
--occupancy-search``). It is the measured anchor a dose -> occupancy curve needs, the
``occ = D / (D + ED50)`` hyperbola a taper planner works on. Three measures:

* ``ed50``: the dose occupying half the target, ``value`` + ``unit`` (``mg`` or
  ``mg/kg``), e.g. paroxetine SERT ``{"value": 5.8, "unit": "mg"}``;
* ``ec50``: the plasma concentration occupying half the target, ``value`` + a
  concentration ``unit`` (``ng/mL``, ``nM``, ``nmol/L``, ``µg/L``);
* ``at_dose``: the occupancy (``value`` in ``%``, ``value_max`` for a range) measured at
  one ``dose`` + ``dose_unit``, e.g. venlafaxine SERT ``{"value": 84, "unit": "%",
  "dose": 75, "dose_unit": "mg"}``.

Optional ``regimen`` (``single`` dose or ``repeated`` dosing) says whether the figure is
at steady state. An optional ``species`` marker (a :data:`lib.species.SPECIES` key) says
the figure's PET / SPECT data come from that species rather than from humans: it rides
with its own attesting ``species_sources`` citation (the figures line often names no
species), is part of the node key, and rewords the claim (no living-human-brain opener,
"estimated" rather than a flat measurement). Every figure (``value``, ``value_max``, ``dose``) must be a number
written in the node's quote, and every unit and the measure itself must be attested by
it (:func:`node_error`), so the applier refuses a pick whose sentence does not state
what it is filed under, and the generator refuses a hand edit that drifted. Numbers stay
numbers (unlike ``excretion.amount``): a planner computes with them.

Labels are authored bilingually inline and emitted into meta ``occupancy_measures``.
Data lives in the committed ``tools/generated_cache/drug_occupancy.json``
(applier-written, never hand-edited), ``{"drugs": {drug: [node]}}``.

Built with the help of Claude Code.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from . import caches
from .caches import attests, labels
from lib.parse.numbers import fmt_number, fmt_range, number
from lib.species import SPECIES, names as species_names

CACHE = caches.CACHE_DIR / "drug_occupancy.json"

# "half-maximal", "50% occupancy", "50% of maximal D2 occupancy", "50% SERT occupancy",
# "occupancy of 50%", "50% D2/3 receptors occupancy", "50% and 90% occupancy": a
# half-occupancy figure, up to three words between "50%" (or "50% and 90%") and it.
_HALF = (r"half[- ]maximal|\b50\s?%(?:\s+(?:and|or|to)\s+\d+\s?%)?(?:\s+[\w/-]+){0,3}?\s+occupancy|"
         r"occupancy (?:of|at|reach\w*) 50\s?%")

# Measure -> {en, fr, attests, units}. ``attests`` is the pattern the quote must hold for
# the measure; ``units`` the closed unit vocabulary of ``value``. Order is display order.
MEASURES: dict[str, dict[str, Any]] = {
    "ed50": {"en": "dose for 50% occupancy (ED50)", "fr": "dose pour 50 % d'occupation (DE50)",
             "attests": r"\bED\s?50|\bED\(?50|" + _HALF,
             "units": ("mg", "mg/kg")},
    "ec50": {"en": "plasma level for 50% occupancy (EC50)",
             "fr": "concentration plasmatique pour 50 % d'occupation (CE50)",
             "attests": r"\bE[CD]\s?50|\bE[CD]\(?50|\bIC\s?50|K\s?(?:D|d|i),?\s?(?:app|plasma)|"
                        + _HALF,
             "units": ("ng/mL", "nM", "nmol/L", "µg/L")},
    "at_dose": {"en": "occupancy at a dose", "fr": "occupation à une dose",
                "attests": r"occup", "units": ("%",)},
}

# Unit -> the pattern a quote must hold for it (case-sensitive: "nM" is not "nm").
# ``_U`` instead of a leading ``\b``: a unit glued to its number ("160mg") still counts.
_U = r"(?<![A-Za-z])"
UNITS: dict[str, str] = {
    "mg": _U + r"mg\b(?!\s*/\s*kg)|" + _U + r"mg\s*/\s*(?:d|day)\b",
    "mg/kg": _U + r"mg\s*/\s*kg\b|" + _U + r"mg\s*kg",
    "ng/mL": _U + r"ng\s*/\s*m[lL]\b|" + _U + r"ng\s*m[lL]",
    "nM": _U + r"nM\b",
    "nmol/L": _U + r"nmol\s*/\s*[lL]\b",
    "µg/L": r"[µμu]g\s*/\s*[lL]\b",
    "%": r"%|\bper ?cent",
}
DOSE_UNITS = ("mg", "mg/kg")

REGIMENS: dict[str, dict[str, str]] = {
    "single": {"en": "single dose", "fr": "dose unique"},
    "repeated": {"en": "repeated dosing", "fr": "doses répétées"},
}

FIELDS = ("target", "measure", "value", "value_max", "unit", "dose", "dose_unit",
          "regimen", "species")

# A number as an abstract writes it: "5.8", "5,8" (decimal comma), "1,200" is not ours
# (no dose or percentage that large is filed), so a comma always reads as a decimal.
_NUMBER = re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?(?![\d])")


def numbers_in(text: str | None) -> set[float]:
    """Every number written in ``text``, decimal commas read as points.

    >>> sorted(numbers_in("ED50 of 5,8 mg (range 76-85%)"))
    [5.8, 76.0, 85.0]
    """
    return {number(m) for m in _NUMBER.findall(text or "")}


def says_unit(unit: str, text: str | None) -> bool:
    """Whether ``text`` writes ``unit`` (an unknown unit never matches)."""
    pat = UNITS.get(unit)
    return bool(pat and text and re.search(pat, text))


def says_measure(measure: str, text: str | None) -> bool:
    """Whether ``text`` states ``measure`` (its ``attests`` pattern)."""
    return attests(MEASURES, measure, text)


def node_error(node: dict, quote: str | None, targets: set[str] | None = None,
               species_quotes: tuple[str, ...] = ()) -> str | None:
    """Why ``node`` cannot be filed under ``quote``, or None. ``targets`` (when given) is
    the set of known receptor / target ids; ``species_quotes`` are the node's
    ``species_sources`` quotes, which must name its ``species`` marker (the figures
    line itself often names no species)."""
    measure, unit = node.get("measure"), node.get("unit")
    if measure not in MEASURES:
        return f"measure {measure!r} not in occupancy.MEASURES"
    if unit not in MEASURES[measure]["units"]:
        return f"unit {unit!r} not allowed for {measure}"
    if targets is not None and node.get("target") not in targets:
        return f"target {node.get('target')!r} is not a modeled receptor / target"
    if node.get("regimen") is not None and node["regimen"] not in REGIMENS:
        return f"regimen {node['regimen']!r} not in occupancy.REGIMENS"
    species = node.get("species")
    if species is not None:
        if species not in SPECIES:
            return f"species {species!r} not in species.SPECIES"
        if not any(species_names(species, q) for q in species_quotes):
            return f"species {species!r} is not named in any species_sources quote"
    has_dose = node.get("dose") is not None
    if (measure == "at_dose") != has_dose or has_dose != (node.get("dose_unit") is not None):
        return "a dose (+ dose_unit) is required for at_dose and only for it"
    if has_dose and node["dose_unit"] not in DOSE_UNITS:
        return f"dose_unit {node['dose_unit']!r} not in occupancy.DOSE_UNITS"
    figures = {k: node.get(k) for k in ("value", "value_max", "dose") if node.get(k) is not None}
    if "value" not in figures:
        return "no value"
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0
           for v in figures.values()):
        return f"figures must be positive numbers: {figures}"
    if node.get("value_max") is not None and node["value_max"] <= node["value"]:
        return "value_max must exceed value"
    if unit == "%" and max(figures.get("value_max", 0), figures["value"]) > 100:
        return "an occupancy above 100%"
    written = numbers_in(quote)
    missing = [k for k, v in figures.items() if float(v) not in written]
    if missing:
        return f"{', '.join(missing)} not written in the quote"
    if not says_measure(measure, quote):
        return f"the quote does not state a {measure}"
    for u in (unit, node.get("dose_unit")):
        if u is not None and not says_unit(u, quote):
            return f"the quote does not write the unit {u!r}"
    return None


def _fig(node: dict) -> str:
    """``value`` or ``value-value_max``, unitless: ``76-85``."""
    return fmt_range(node["value"], node.get("value_max"))


def node_key(node: dict) -> str:
    """The node's identity within a drug, e.g. ``sert:at_dose:84%@75mg``,
    ``sert:ed50:5.8mg``, ``d2:at_dose:60-70%@2mg:repeated``; a ``species`` marker
    closes the key (``gaba_a:at_dose:66.9%@50mg:monkey``), the same figures in
    another species being another claim."""
    key = f"{node['target']}:{node['measure']}:{_fig(node)}{node['unit']}"
    if node.get("dose") is not None:
        key += f"@{fmt_number(node['dose'])}{node['dose_unit']}"
    if node.get("regimen"):
        key += f":{node['regimen']}"
    if node.get("species"):
        key += f":{node['species']}"
    return key


def figure_en(node: dict) -> str:
    """The node's figure as prose, e.g. ``76-85%`` or ``14.4 mg``."""
    return _fig(node) + ("%" if node["unit"] == "%" else f" {node['unit']}")


def claim_en(node: dict, drug: str, target: str) -> str:
    """The English claim one node makes, the sentence a quote judge checks.

    >>> claim_en({"target": "sert", "measure": "at_dose", "value": 76, "value_max": 85,
    ...           "unit": "%", "dose": 75, "dose_unit": "mg", "regimen": "repeated"},
    ...          "venlafaxine", "SERT")
    'In the living human brain (PET / SPECT), drug venlafaxine at 75 mg occupies 76-85% of target SERT (repeated dosing).'
    >>> claim_en({"target": "sert", "measure": "ed50", "value": 14.4, "unit": "mg"},
    ...          "desvenlafaxine", "SERT")
    'In the living human brain (PET / SPECT), the dose of drug desvenlafaxine occupying half of target SERT is 14.4 mg.'
    >>> claim_en({"target": "gaba_a", "measure": "at_dose", "value": 66.9, "unit": "%",
    ...           "dose": 50, "dose_unit": "mg", "species": "monkey"},
    ...          "diazepam", "GABA-A")
    'Drug diazepam at 50 mg is estimated to occupy 66.9% of target GABA-A.'
    """
    m = node["measure"]
    species = node.get("species")
    nonhuman = bool(species) and species != "human"
    if m == "at_dose":
        # A non-human marker means the figure is not a human measurement: say
        # "estimated" and drop the living-human-brain opener rather than misstate
        # it. The species itself is claimed by the node's species_sources citation,
        # which claim_walk words at its own site.
        verb = "is estimated to occupy" if nonhuman else "occupies"
        body = (f"drug {drug} at {fmt_number(node['dose'])} {node['dose_unit']} {verb} "
                f"{figure_en(node)} of target {target}")
    else:
        what = "dose" if m == "ed50" else "plasma concentration"
        body = f"the {what} of drug {drug} occupying half of target {target} is {figure_en(node)}"
    reg = f" ({REGIMENS[node['regimen']]['en']})" if node.get("regimen") else ""
    if nonhuman:
        return f"{body[0].upper()}{body[1:]}{reg}."
    return f"In the living human brain (PET / SPECT), {body}{reg}."


def meta_vocab() -> dict[str, Any]:
    """The ``occupancy_measures`` / ``occupancy_regimens`` meta maps (patterns author-side)."""
    return {"occupancy_measures": labels(MEASURES), "occupancy_regimens": labels(REGIMENS)}


def load_cache() -> dict:
    return caches.load(CACHE.name, required=False)


def drug_occupancy(drug_id: str, quote_sources: Callable, data: dict | None = None,
                   targets: set[str] | None = None) -> dict[str, Any]:
    """The emitted ``occupancy`` field of one drug: ``[{target, measure, value, ...,
    species?, sources, species_sources?}]`` sorted by target then measure order, or
    ``{}``. Re-runs :func:`node_error` against the quotes (a ``species`` marker against
    its ``species_sources`` quotes too), so a hand edit of the cache fails the build."""
    rows = ((data if data is not None else load_cache()).get("drugs") or {}).get(drug_id) or []
    out, seen = [], set()
    for r in rows:
        what = f"Drug {drug_id!r} occupancy {r.get('target')!r}:{r.get('measure')!r}"
        if not r.get("sources"):
            raise ValueError(f"{what}: no source")
        attest = tuple(s.get("quote") for s in r.get("species_sources") or [])
        if r.get("species") is not None and not attest:
            raise ValueError(f"{what}: species {r['species']!r} with no species_sources")
        errs = [node_error(r, s.get("quote"), targets, attest) for s in r["sources"]]
        if all(errs):
            raise ValueError(f"{what}: {errs[0]}")
        key = node_key(r)
        if key in seen:
            raise ValueError(f"{what}: duplicate node {key}")
        seen.add(key)
        row = {k: r[k] for k in FIELDS if r.get(k) is not None}
        row["sources"] = quote_sources(r["sources"], what)
        if r.get("species_sources"):
            row["species_sources"] = quote_sources(r["species_sources"], f"{what} species")
        out.append(row)
    order = {m: i for i, m in enumerate(MEASURES)}
    out.sort(key=lambda r: (r["target"], order[r["measure"]], r.get("dose") or 0, r["value"]))
    return {"occupancy": out} if out else {}
