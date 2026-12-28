"""How much of a dose reaches the circulation, per administration route.

Node kind ``drug_bioavailability`` (BETA): ONE node per (drug, route), read off the same
stored pharmacokinetics prose the T½ / Tmax / excretion passes read (Wikipedia #9,
Stahl #1, DailyMed #14, BDPM #16, held papers #25). A node is
``{route, percent, percent_max?, sources}``: tropatepine
``{"route": "oral", "percent": 76.1}`` from Bun 1997 "A bioavailability of approximately
76.1 ± 24% is good for oral administration."

``route`` is a closed vocabulary (:data:`ROUTES`), the shared ``routes.ROUTES`` minus
intravenous, which is 100% by definition; its labels ride the shared meta map
``administration_routes``. Each route carries a pattern its quote must contain (``attests``,
like ``excretion.ASPECTS``), so "oral" cannot ride a sentence about an injection.

The figure gate (:func:`node_error`), shared by the applier and the generator:

* ``percent`` (and ``percent_max``, a range "60-80%") are positive, at most 100, and
  ``percent_max`` exceeds ``percent`` (an equal pair is not a range);
* each figure is written in the quote, a decimal comma read as a point ("76,1");
* a ± spread is not a range and is never read as a figure: "76.1 ± 24%" gives
  ``percent`` 76.1, and 24 is not written as far as the gate is concerned;
* a figure written with its % sign reads as a percent ("0.5%" backs 0.5, never 50), a
  bare figure above one reads as a percent by convention, and a bare figure at most one
  reads as a fraction backing its percent ("F = 0.76" backs 76, never 0.76): the two
  readings of a small bare number never both pass;
* the quote names bioavailability (:data:`ABOUT`) and the route, or names no route at all
  while the node's ``route_sources`` carry the header line of the same French RCP page
  (:func:`header_route`): levomepromazine's 5.2 says only "La biodisponibilité est de
  50 %.", and its page header ``route: orale`` (the BDPM product's one route, code-read)
  is the second citation that makes it oral, like a formulation's ``release_sources``.
  A route the sentence names always wins: a header never re-routes a sentence naming one.
* the same route-less exception exists for a single-study page (a PK_PAPERS-routed
  Europe PMC abstract, corpus #17) whose line names the fraction itself ("F value",
  "absolute bioavailability", :func:`definitional`): F is defined against an
  intravenous reference, and the page naming exactly one extravascular route (the
  ``route_frame`` the fetcher computes and the applier re-reads off the page) attests
  it. The node carries ``route_frame`` so :func:`claim_en` tells the judge the route
  was inferred, never read off the sentence. A page naming two extravascular routes,
  or none, frames nothing, and a route-less line that is not definitional ("Assuming
  100 per cent bioavailability...") is never offered: an assumption is not a measurement.

Data lives in the committed ``tools/generated_cache/bioavailability.json``
(``tools/sourcing/apply_bioavailability.py``-written, never hand-edited).

Built with the help of Claude Code.
"""
from __future__ import annotations

import re
from typing import Any, Callable

from . import caches, routes
from .caches import attests
from .occupancy import numbers_in
from lib.parse.numbers import fmt_range
from lib.parse.durations import SPREAD as _SPREAD  # stripped before reading figures

CACHE = caches.CACHE_DIR / "bioavailability.json"

# A line about bioavailability, English or French.
ABOUT = re.compile(r"bioavailab|biodisponib", re.IGNORECASE)

# A line naming the fraction itself: "F value" (case-sensitive: the PK fraction F, not
# a statistic's f) or "absolute bioavailability", both defined against an intravenous
# reference. Such a line names no route; the page frame attests it (see node_error).
_F_VALUE = re.compile(r"\bF\s*[- ]?\s*value\b")
_ABSOLUTE = re.compile(r"absolute\s+bioavailab|biodisponib\w*\s+absolue", re.IGNORECASE)


def definitional(text: str | None) -> bool:
    """Whether ``text`` names the bioavailability fraction itself (F value, absolute).

    >>> definitional("The F value (bioavailability) of the parent drug was 0.36+/-0.13.")
    True
    >>> definitional("Absolute bioavailability is 99 +/- 29%.")
    True
    >>> definitional("Assuming 100 per cent bioavailability, clearance was estimated.")
    False
    >>> definitional("The f value was 0.36.")  # a statistic's f, not the fraction
    False
    """
    return bool(_F_VALUE.search(text or "") or _ABSOLUTE.search(text or ""))


# The shared route vocabulary (``routes.ROUTES``) minus intravenous: see the docstring.
ROUTES: dict[str, dict[str, str]] = routes.without("intravenous")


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


def _stripped(text: str | None) -> str:
    """``text`` with every ± spread blanked out (a spread is never a figure)."""
    return _SPREAD.sub(" ", text or "")


def figures_in(text: str | None) -> set[float]:
    """Every figure ``text`` writes, ± spreads left out.

    >>> sorted(figures_in("a bioavailability of 76.1 ± 24% (range 60-80)"))
    [60.0, 76.1, 80.0]
    """
    return numbers_in(_stripped(text))


_PCT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")


def percent_figures(text: str | None) -> set[float]:
    """Every figure ``text`` writes WITH its % sign, ± spreads left out first.

    >>> sorted(percent_figures("a bioavailability of 76.1 ± 24% (range 60-80%)"))
    [80.0]
    >>> percent_figures("76.1 ± 24%")  # the spread's % sign is stripped with it
    set()
    """
    return {float(m.group(1).replace(",", ".")) for m in _PCT.finditer(_stripped(text))}


def _written(percent: float, written: set[float], pct: set[float]) -> bool:
    """How ``percent`` may be read off the quote (see the module docstring): written
    with its % sign, bare above one (a percent by convention), or bare at most one (a
    fraction backing its percent). A small bare number never reads both ways."""
    percent = float(percent)
    if percent in pct:
        return True
    if percent > 1 and percent in written:
        return True
    frac = round(percent / 100, 6)
    return frac in written and frac not in pct


def named(text: str) -> list[str]:
    """Every route ``text`` names, in vocabulary order, when it is about bioavailability
    and writes a figure (the fetcher's ``values``), else ``[]``."""
    if not ABOUT.search(text or "") or not figures_in(text):
        return []
    return routes_in(text)


def routes_in(text: str | None) -> list[str]:
    """Every route ``text`` names, figure or not."""
    return routes.named(text, ROUTES)


def route_quote(node: dict, src: dict) -> str | None:
    """The ``route_sources`` header line on ``src``'s own page, or ``None``: a header
    attests the route only of a sentence on the same RCP page."""
    for r in node.get("route_sources") or []:
        if (r.get("corpus"), str(r.get("page"))) == (src.get("corpus"), str(src.get("page"))):
            return r.get("quote")
    return None


def node_error(node: dict, quote: str | None, header: str | None = None,
               frame: str | None = None) -> str | None:
    """Why ``node`` is not backed by ``quote`` (see the module docstring), or ``None``.
    ``header`` is the page's ``route:`` line, ``frame`` the one extravascular route a
    single-study page names; both are consulted only when ``quote`` names no route."""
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
    written, pct = figures_in(quote), percent_figures(quote)
    missing = [k for k, v in figures.items() if not _written(v, written, pct)]
    if missing:
        return f"{', '.join(missing)} not written in the quote"
    if not ABOUT.search(quote or ""):
        return "the quote does not name bioavailability"
    if says(route, quote):
        return None
    if routes_in(quote):
        return f"the quote names another route than {route} ({', '.join(routes_in(quote))})"
    if frame is not None:
        if frame != route:
            return f"the page frame attests {frame}, not {route}"
        if not definitional(quote):
            return "the quote is not an F-value / absolute-bioavailability line"
        return None
    if header is None:
        return f"the quote does not name the {route} route"
    if header_route(header) != route:
        return f"the page header {header!r} does not name the {route} route alone"
    return None


def figure(node: dict) -> str:
    """``percent`` or ``percent-percent_max``, with the % sign: ``76.1%``, ``60-80%``."""
    return fmt_range(node["percent"], node.get("percent_max")) + "%"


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
    if node.get("route_frame"):
        claim += (f" A source sentence names no route: it states the bioavailability "
                  f"fraction itself (an F value / absolute bioavailability, defined against "
                  f"an intravenous reference), and its page names "
                  f"{ROUTES[node['route_frame']]['en']} as its only extravascular route, "
                  f"so judge whether that sentence gives that route's figure.")
    return claim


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
            # The frame attests only a source whose own sentence names no route: a source
            # naming the route, or riding its page header, is validated without it (one
            # node can merge a header-routed label line and a frame-routed study line).
            header = route_quote(r, s)
            frame = r.get("route_frame")
            if frame and (says(route, s.get("quote")) or header):
                frame = None
            why = node_error(r, s.get("quote"), header, frame=frame)
            if why:
                raise ValueError(f"{what}: {why} ({s.get('corpus')} {s.get('page')})")
        for h in r.get("route_sources") or []:
            if header_route(h.get("quote")) != route:
                raise ValueError(f"{what}: route_sources {h.get('quote')!r} does not name "
                                 f"the {route} route alone")
        if r.get("route_frame") is not None and r["route_frame"] != route:
            raise ValueError(f"{what}: route_frame {r['route_frame']!r} is not {route!r}")
        row = {"route": route, "percent": r["percent"]}
        if r.get("percent_max") is not None:
            row["percent_max"] = r["percent_max"]
        if r.get("route_frame") is not None:
            row["route_frame"] = r["route_frame"]
        row["sources"] = quote_sources(r["sources"], what)
        if r.get("route_sources"):
            row["route_sources"] = quote_sources(r["route_sources"], f"{what} route")
        out.append(row)
    order = {k: i for i, k in enumerate(ROUTES)}
    out.sort(key=lambda r: order[r["route"]])
    return {"bioavailability": out} if out else {}
