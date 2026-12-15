"""How much of a benzodiazepine or z-drug stands for one dose of diazepam.

Node kind ``drug_diazepam_equivalent`` (BETA): ONE node per (drug, published table), each
``{mg, mg_max?, diazepam_mg, route, sources, scale_sources}``. Alprazolam carries two:
``{"mg": 0.5, "diazepam_mg": 10, "route": "oral"}`` (Cloos 2021) and ``{"mg": 0.25,
"diazepam_mg": 5, "route": "oral"}`` (Horowitz 2026). They agree: 10 / 0.5 == 5 / 0.25 ==
20, so alprazolam is about twenty times diazepam's strength per milligram, which is the
invariant :func:`ratio` publishes and the panel shows beside the two figures.

**Each source's own reference dose is stored, never normalized.** Cloos tabulates against
10 mg of diazepam (its EDD10 column) and Horowitz against 5 mg, so a stored ``mg`` is the
number its own quote writes. Rewriting Horowitz's 0.25 mg of alprazolam as "0.5 mg per 10
mg" would put a figure in our data that no source states, and the quote gate would be
right to fail it.

Two citations per node, the second for the scale (as a formulation's ``release_sources``
or a bioavailability node's ``route_sources``): a table row reads ``Alprazolam | 0.5 |
1.00 | 0.25 | 4.00 | 10.00`` and says nothing about diazepam, so ``scale_sources`` carries
the line that defines the column (Cloos's abbreviation note, Horowitz's own diazepam row).

The figure gate (:func:`node_error`), shared by the fetcher and the generator:

* ``mg`` (and ``mg_max``, a range "0.5-2") are positive and ``mg_max`` exceeds ``mg``;
* both are written in the row quote, a decimal comma read as a point;
* ``diazepam_mg`` is positive and written in a ``scale_sources`` quote that names
  diazepam, so the reference dose is never the parser's own idea;
* ``route`` is from the shared :data:`routes.ROUTES`; anything but ``DEFAULT_ROUTE``
  must be named by the row itself ("Midazolam (IV) | 5-7.5 | ..."), the oral default
  being the table's (both tabulate oral products, Cloos marking its one exception).

Data lives in the committed ``tools/generated_cache/diazepam_equivalents.json``
(``tools/fetch/fetch_diazepam_equivalents.py``-written, never hand-edited).

Built with the help of Claude Code.
"""
from __future__ import annotations

from typing import Any, Callable

from . import caches
from .routes import ROUTES, named as routes_named
from .occupancy import numbers_in
from lib.parse.numbers import fmt_number, fmt_range

CACHE = caches.CACHE_DIR / "diazepam_equivalents.json"

# The route a published equivalence table is about unless a row says otherwise.
DEFAULT_ROUTE = "oral"


def ratio(node: dict) -> float:
    """How many milligrams of diazepam one milligram of the drug stands for.

    >>> ratio({"mg": 0.5, "diazepam_mg": 10})
    20.0
    >>> round(ratio({"mg": 0.25, "mg_max": 0.5, "diazepam_mg": 10}), 3)
    26.667
    """
    mg = node["mg"]
    if node.get("mg_max") is not None:
        mg = (mg + node["mg_max"]) / 2
    return node["diazepam_mg"] / mg


def figure(node: dict) -> str:
    """The drug-side dose with its unit: ``0.5 mg``, ``0.5-2 mg``."""
    return fmt_range(node["mg"], node.get("mg_max")) + " mg"


def node_error(node: dict, quote: str | None, scale_quotes: tuple[str, ...] = ()
               ) -> str | None:
    """Why ``node`` is not backed by ``quote`` (its table row) plus ``scale_quotes`` (its
    ``scale_sources``), or ``None``. See the module docstring."""
    figures = {k: node.get(k) for k in ("mg", "mg_max") if node.get(k) is not None}
    if "mg" not in figures:
        return "no mg"
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0
           for v in figures.values()):
        return f"figures must be positive numbers: {figures}"
    if "mg_max" in figures and figures["mg_max"] <= figures["mg"]:
        return "mg_max must exceed mg"
    written = numbers_in(quote)
    missing = [k for k, v in figures.items() if float(v) not in written]
    if missing:
        return f"{', '.join(missing)} not written in the row quote"
    reference = node.get("diazepam_mg")
    if isinstance(reference, bool) or not isinstance(reference, (int, float)) \
            or reference <= 0:
        return f"diazepam_mg must be a positive number: {reference!r}"
    backed = [q for q in scale_quotes
              if float(reference) in numbers_in(q) and "diazepam" in (q or "").lower()]
    if not backed:
        return (f"diazepam_mg {fmt_number(reference)} is not written beside the word "
                f"diazepam in any scale_sources quote")
    route = node.get("route")
    if route not in ROUTES:
        return f"route {route!r} not in routes.ROUTES"
    said = routes_named(quote)
    if route != DEFAULT_ROUTE and route not in said:
        return f"the row does not name the {route} route"
    others = [r for r in said if r != route]
    if route == DEFAULT_ROUTE and others:
        return f"the row names another route than {route} ({', '.join(others)})"
    return None


def claim_en(node: dict, name: str) -> str:
    """The node's claim in one English sentence (a recheck judge would read this)."""
    return (f"{figure(node)} of drug {name} is the {ROUTES[node['route']]['en']} dose "
            f"equivalent to {fmt_number(node['diazepam_mg'])} mg of diazepam.")


_DATA = caches.load(CACHE.name, required=False)


def drug_diazepam_equivalents(drug_id: str, quote_sources: Callable,
                              data: dict | None = None) -> dict[str, Any]:
    """The emitted ``diazepam_equivalent`` field of one drug: ``[{mg, mg_max?,
    diazepam_mg, route, sources, scale_sources}]``, strongest reference dose last, or
    ``{}``. ``quote_sources`` is ``provenance._quote_sources``. Re-runs
    :func:`node_error` against every quote, so a hand edit of the cache fails the build
    instead of shipping an unbacked figure."""
    rows = ((data if data is not None else _DATA).get("drugs") or {}).get(drug_id) or []
    out, seen = [], set()
    for r in rows:
        what = f"Drug {drug_id!r} diazepam equivalent {fmt_number(r.get('mg', 0))} mg"
        key = (r.get("route"), r.get("diazepam_mg"))
        if key in seen:
            raise ValueError(f"{what}: duplicate (route, diazepam_mg) node {key}")
        seen.add(key)
        if not r.get("sources"):
            raise ValueError(f"{what}: no source")
        if not r.get("scale_sources"):
            raise ValueError(f"{what}: no scale_sources")
        scale = tuple(s.get("quote") for s in r["scale_sources"])
        for s in r["sources"]:
            why = node_error(r, s.get("quote"), scale)
            if why:
                raise ValueError(f"{what}: {why} ({s.get('corpus')} {s.get('page')})")
        row = {"mg": r["mg"]}
        if r.get("mg_max") is not None:
            row["mg_max"] = r["mg_max"]
        row["diazepam_mg"] = r["diazepam_mg"]
        row["route"] = r["route"]
        row["sources"] = quote_sources(r["sources"], what)
        row["scale_sources"] = quote_sources(r["scale_sources"], f"{what} scale")
        out.append(row)
    order = {k: i for i, k in enumerate(ROUTES)}
    out.sort(key=lambda r: (order[r["route"]], r["diazepam_mg"], r["mg"]))
    return {"diazepam_equivalent": out} if out else {}
