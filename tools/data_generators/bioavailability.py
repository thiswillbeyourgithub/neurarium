"""How much of a dose reaches the circulation, per administration route.

Node kind ``drug_bioavailability`` (BETA): ONE node per (drug, route), read off the same
stored pharmacokinetics prose the T½ / Tmax / excretion passes read (Wikipedia #9,
Stahl #1, DailyMed #14, BDPM #16, held papers #25). A node is
``{route, percent, percent_max?, sources}``: tropatepine
``{"route": "oral", "percent": 76.1}`` from Bun 1997 "A bioavailability of approximately
76.1 ± 24% is good for oral administration."

``route`` is a closed vocabulary (:data:`ROUTES`, emitted into meta
``bioavailability_routes``); intravenous is not in it, being 100% by definition. Each
route carries a pattern its quote must contain (``attests``, like ``excretion.ASPECTS``),
so "oral" cannot ride a sentence about an injection.

The figure gate (:func:`node_error`), shared by the applier and the generator:

* ``percent`` (and ``percent_max``, a range "60-80%") are positive, at most 100, and
  ``percent_max`` exceeds ``percent`` (an equal pair is not a range);
* each figure is written in the quote, a decimal comma read as a point ("76,1");
* a ± spread is not a range and is never read as a figure: "76.1 ± 24%" gives
  ``percent`` 76.1, and 24 is not written as far as the gate is concerned;
* a fraction written in the quote counts as its percent ("F = 0.76" backs 76), which is
  the only case: the quote must still name bioavailability, so a bare 0.76 elsewhere
  in an unrelated sentence is never offered;
* the quote names bioavailability (:data:`ABOUT`) and the route, or names no route at all
  while the node's ``route_sources`` carry the header line of the same French RCP page
  (:func:`header_route`): levomepromazine's 5.2 says only "La biodisponibilité est de
  50 %.", and its page header ``route: orale`` (the BDPM product's one route, code-read)
  is the second citation that makes it oral, like a formulation's ``release_sources``.
  A route the sentence names always wins: a header never re-routes a sentence naming one.

Data lives in the committed ``tools/generated_cache/bioavailability.json``
(``tools/sourcing/apply_bioavailability.py``-written, never hand-edited).

Built with the help of Claude Code.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from . import caches
from .caches import attests, labels
from .occupancy import numbers_in

CACHE = caches.CACHE_DIR / "bioavailability.json"

# A line about bioavailability, English or French.
ABOUT = re.compile(r"bioavailab|biodisponib", re.IGNORECASE)

# A ± spread ("± 24%", "+/- 24", "±24,5 %"): stripped before reading figures.
_SPREAD = re.compile(r"(?:±|\+/-|\+-)\s*\d+(?:[.,]\d+)?\s*%?")

# Route -> {en, fr, attests}. Order is display order. Patterns are case-insensitive
# and bilingual (EN corpora + the French RCP 5.2).
ROUTES: dict[str, dict[str, str]] = {
    "oral": {"en": "oral", "fr": "orale",
             "attests": r"\boral|by mouth|per os|tablet|capsule|comprim|g[ée]lule"},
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


# BDPM ``route:`` header word -> route. Only a single-route header maps: a multi-route
# one ("intramusculaire;intraveineuse") or a word outside this map ("intraveineuse",
# "cutanée", "voie buccale autre", which may be buccal or sublingual) maps to nothing.
HEADER_ROUTES: dict[str, str] = {
    "orale": "oral", "intramusculaire": "intramuscular", "sous-cutanée": "subcutaneous",
    "rectale": "rectal", "sublinguale": "sublingual", "nasale": "intranasal",
    "transdermique": "transdermal", "inhalée": "inhaled",
}
_HEADER_LINE = re.compile(r"^route:\s*(\S.*?)\s*$")


def header_route(line: str | None) -> str | None:
    """The route a BDPM page's ``route:`` header line names, or ``None``.

    >>> header_route("route: orale"), header_route("route: intramusculaire;intraveineuse")
    ('oral', None)
    """
    m = _HEADER_LINE.match(line or "")
    return HEADER_ROUTES.get(m.group(1).lower()) if m else None


def says(route: str, *texts: str | None) -> bool:
    """Whether any of ``texts`` names ``route`` (its ``attests`` pattern)."""
    return attests(ROUTES, route, *texts)


def figures_in(text: str | None) -> set[float]:
    """Every figure ``text`` writes, ± spreads left out.

    >>> sorted(figures_in("a bioavailability of 76.1 ± 24% (range 60-80)"))
    [60.0, 76.1, 80.0]
    """
    return numbers_in(_SPREAD.sub(" ", text or ""))


def _written(percent: float, written: set[float]) -> bool:
    """``percent`` is written as itself, or as its fraction (76.1 as 0.761)."""
    return float(percent) in written or round(percent / 100, 6) in written


def named(text: str) -> list[str]:
    """Every route ``text`` names, in vocabulary order, when it is about bioavailability
    and writes a figure (the fetcher's ``values``), else ``[]``."""
    if not ABOUT.search(text or "") or not figures_in(text):
        return []
    return routes_in(text)


def routes_in(text: str | None) -> list[str]:
    """Every route ``text`` names, figure or not."""
    return [r for r in ROUTES if says(r, text)]


def route_quote(node: dict, src: dict) -> str | None:
    """The ``route_sources`` header line on ``src``'s own page, or ``None``: a header
    attests the route only of a sentence on the same RCP page."""
    for r in node.get("route_sources") or []:
        if (r.get("corpus"), str(r.get("page"))) == (src.get("corpus"), str(src.get("page"))):
            return r.get("quote")
    return None


def node_error(node: dict, quote: str | None, header: str | None = None) -> str | None:
    """Why ``node`` is not backed by ``quote`` (see the module docstring), or ``None``.
    ``header`` is the page's ``route:`` line, consulted only when ``quote`` names no
    route."""
    route = node.get("route")
    if route not in ROUTES:
        return f"route {route!r} not in bioavailability.ROUTES"
    figures = {k: node.get(k) for k in ("percent", "percent_max") if node.get(k) is not None}
    if "percent" not in figures:
        return "no percent"
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 100
           for v in figures.values()):
        return f"figures must be numbers in (0, 100]: {figures}"
    if "percent_max" in figures and figures["percent_max"] <= figures["percent"]:
        return "percent_max must exceed percent"
    written = figures_in(quote)
    missing = [k for k, v in figures.items() if not _written(v, written)]
    if missing:
        return f"{', '.join(missing)} not written in the quote"
    if not ABOUT.search(quote or ""):
        return "the quote does not name bioavailability"
    if says(route, quote):
        return None
    if routes_in(quote):
        return f"the quote names another route than {route} ({', '.join(routes_in(quote))})"
    if header is None:
        return f"the quote does not name the {route} route"
    if header_route(header) != route:
        return f"the page header {header!r} does not name the {route} route alone"
    return None


def figure(node: dict) -> str:
    """``percent`` or ``percent-percent_max``, with the % sign: ``76.1%``, ``60-80%``."""
    hi = node.get("percent_max")
    return f"{node['percent']:g}" + (f"-{hi:g}" if hi is not None else "") + "%"


def claim_en(node: dict, name: str, quote_of=lambda r: r.get("quote")) -> str:
    """The node's claim in one English sentence (the recheck judge reads it). A route
    taken off the page header says so, so the judge reads the header as context.
    ``quote_of`` reads a ``route_sources`` entry's text: the authoring entry holds it,
    an emitted one is a ``{quote_id}`` ref the caller resolves through the quote table."""
    claim = (f"The {ROUTES[node['route']]['en']} bioavailability of drug {name} is "
             f"{figure(node)}.")
    headers = sorted({quote_of(r) or "" for r in node.get("route_sources") or []})
    if headers:
        claim += (f" The sentence names no route: the route comes from the French label's "
                  f"header line {' / '.join(repr(h) for h in headers)}, the product's only "
                  f"route, so judge whether the sentence gives that product's figure.")
    return claim


def meta_labels() -> dict[str, dict[str, str]]:
    """The ``bioavailability_routes`` meta map: route -> ``{en, fr}`` (patterns stay
    author-side)."""
    return labels(ROUTES)


_DATA = caches.load(CACHE.name, required=False)


def drug_bioavailability(drug_id: str, quote_sources: Callable, data: dict | None = None
                         ) -> dict[str, Any]:
    """The emitted ``bioavailability`` field of one drug: ``[{route, percent,
    percent_max?, sources, route_sources?}]`` in route order, or ``{}``. ``quote_sources`` is
    ``provenance._quote_sources``. Re-runs :func:`node_error` against every quote so a
    hand edit of the cache fails the build instead of shipping an unbacked figure."""
    rows = ((data if data is not None else _DATA).get("drugs") or {}).get(drug_id) or []
    out, seen = [], set()
    for r in rows:
        route = r.get("route")
        what = f"Drug {drug_id!r} bioavailability {route!r}"
        if route in seen:
            raise ValueError(f"{what}: duplicate route node")
        seen.add(route)
        if not r.get("sources"):
            raise ValueError(f"{what}: no source")
        for s in r["sources"]:
            why = node_error(r, s.get("quote"), route_quote(r, s))
            if why:
                raise ValueError(f"{what}: {why} ({s.get('corpus')} {s.get('page')})")
        for h in r.get("route_sources") or []:
            if header_route(h.get("quote")) != route:
                raise ValueError(f"{what}: route_sources {h.get('quote')!r} does not name "
                                 f"the {route} route alone")
        row = {"route": route, "percent": r["percent"]}
        if r.get("percent_max") is not None:
            row["percent_max"] = r["percent_max"]
        row["sources"] = quote_sources(r["sources"], what)
        if r.get("route_sources"):
            row["route_sources"] = quote_sources(r["route_sources"], f"{what} route")
        out.append(row)
    order = {k: i for i, k in enumerate(ROUTES)}
    out.sort(key=lambda r: order[r["route"]])
    return {"bioavailability": out} if out else {}
