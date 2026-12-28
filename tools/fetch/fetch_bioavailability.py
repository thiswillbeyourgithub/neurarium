#!/usr/bin/env python
"""Offer the bioavailability lines of every drug's stored pharmacokinetics prose (no verdict).

First of the four steps behind the ``drug_bioavailability`` nodes
(``data_generators/bioavailability.py``): this fetcher writes
``tools/generated_cache/bioavailability_worklist.json``, an LLM answers per drug with
``[{index, qid, route, percent, percent_max?}]`` into ``bioavailability_judged.json``,
``tools/sourcing/apply_bioavailability.py`` gates and writes, ``recheck_quotes.py`` judges.

The scan is ``fetch_tmax.build`` (Wikipedia #9, Stahl #1, DailyMed #14, BDPM #16, held
papers #25 last), a line offered when it names bioavailability, writes a figure and names
a route (``bioavailability.named``, the patterns the applier gates on, so "offered" and
"accepted" cannot drift). A held paper whose title names the drug offers every sentence
(``titled=True``): a single-drug study writes "The bioavailability was 76.1 ± 24%"
without repeating the name. Example offered line, Bun 1997: ``"A bioavailability of
approximately 76.1 ± 24% is good for oral administration."`` -> ``named = ["oral"]``.

A line naming no route (the drugbox row "Bioavailability | 76%") is not offered: the
route is the node's identity and the quote has to say it, with the two exceptions
below. A drugbox row that does name one is offered whole (:func:`drugbox_rows`), since
the shared sentence split cuts a row at its "c." or ";" ("Bioavailability | c. 60% (by
mouth)" would leave "60% (by mouth)", which no longer names bioavailability); the whole
row replaces its fragments in place.

The first exception is a French RCP (BDPM #16) whose page header names exactly one route
(``route: orale``, :func:`bioavailability.header_route`): its route-less lines ("La
biodisponibilité est de 50 %.") are offered too, AFTER the drug's other candidates so no
judged index shifts, each carrying ``route_line`` (the header line, verbatim), which the
applier re-reads off the page and stores as the node's second citation
(``route_sources``). A multi-route header ("intramusculaire;intraveineuse") offers none
(:func:`header_candidates`).

The second exception is a single-study page (a PK_PAPERS-routed Europe PMC abstract,
corpus #17) whose line names the fraction itself ("The F value (bioavailability) of the
parent drug was 0.36+/-0.13.", "Absolute bioavailability is 99 +/- 29%.",
:func:`bioavailability.definitional`): F is defined against an intravenous reference,
so the page naming exactly one extravascular route (:func:`page_frame`) attests it.
These lines are offered last, each carrying ``route_frame``, which the applier re-reads
off the page and stores on the node so the claim tells the judge the route was
inferred. A page naming two extravascular routes frames nothing, and a route-less line
that is not definitional ("Assuming 100 per cent bioavailability...") is never offered:
an assumption is not a measurement.

Usage (repo root), offline::

    python tools/fetch/fetch_bioavailability.py [--only tropatepine]

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import re  # noqa: E402

import fetch_tmax  # noqa: E402
import fetch_europepmc  # noqa: E402 (PK_PAPERS, PAGES_DIR)
from data_generators import bioavailability as B  # noqa: E402
from lib import drugs_io  # noqa: E402
from lib.corpora import wikipedia as wikistore  # noqa: E402
from lib.page_file import page_file, read_page_file  # noqa: E402

OUT_PATH = fetch_tmax.ROOT / "tools" / "generated_cache" / "bioavailability_worklist.json"


# The drugbox row of a stored article: "Bioavailability | 70–100% (oral), 24.4% (rectal)".
DRUGBOX_ROW = re.compile(r"^Bioavailability\s*\|", re.IGNORECASE)


def drugbox_rows(text: str | None, page: str) -> list[dict]:
    """The route-naming drugbox ``Bioavailability`` rows of an article ``text``, unsplit."""
    out = []
    for raw in (text or "").splitlines():
        line = raw.strip()
        if DRUGBOX_ROW.match(line) and len(line) <= fetch_tmax.MAX_LINE and B.named(line):
            out.append({"corpus": "wikipedia_pharm", "page": page, "line": line,
                        "named": B.named(line)})
    return out


def with_rows(cands: list[dict], rows: list[dict]) -> list[dict]:
    """``cands`` with each row in place of its first sentence fragment (dropping the
    others), or ahead of the list (the article first) when no fragment was offered."""
    out, head = list(cands), []
    for row in rows:
        frags = [i for i, c in enumerate(out) if c["corpus"] == row["corpus"]
                 and c["page"] == row["page"] and c["line"] in row["line"]]
        if frags:
            out[frags[0]] = row
            out = [c for i, c in enumerate(out) if i not in frags[1:]]
        else:
            head.append(row)
    return head + out


def page_route_line(text: str | None) -> str | None:
    """The ``route:`` line of a BDPM page's header block (before its first blank line)."""
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            return None
        if line.startswith("route:"):
            return line
    return None


def header_candidates(text: str | None, page) -> list[dict]:
    """The route-less bioavailability lines of a BDPM page ``text`` whose header names
    exactly one route, each offered with that route and its ``route_line``; ``[]`` when
    the header names none, several, or one outside :data:`bioavailability.HEADER_ROUTES`.
    A line naming a route itself is left to the plain scan (it wins over the header)."""
    route_line = page_route_line(text)
    route = B.header_route(route_line)
    if not route:
        return []
    return fetch_tmax.scan_lines(
        fetch_tmax.sentences(text), "bdpm", page, B.ABOUT,
        values=lambda s: [route] if B.figures_in(s) and not B.routes_in(s) else [],
        extra=lambda s: {"route_line": route_line})


def page_frame(text: str | None) -> str | None:
    """The one extravascular route a single-study page names, or ``None``.

    Intravenous is outside :data:`bioavailability.ROUTES` (100% by definition), so a
    page naming oral and intravenous still frames oral; a page naming two
    extravascular routes, or none, frames nothing.

    >>> page_frame("Given orally or intravenously.")
    'oral'
    >>> page_frame("Given orally or rectally.")
    >>> page_frame("Given intravenously.")
    """
    named = set(B.routes_in(text))
    return named.pop() if len(named) == 1 else None


def frame_candidates(text: str | None, page) -> list[dict]:
    """The route-less F-value / absolute-bioavailability lines of a PK_PAPERS-routed
    Europe PMC page ``text``, offered on the page's one extravascular route, each
    carrying ``route_frame``. A line naming a route itself is left to the plain scan
    (it wins over the frame); a route-less line that is not definitional is never
    offered (an assumption is not a measurement). The page's header block is dropped,
    so a title is never offered as a quote, like the plain scan."""
    frame = page_frame(text)
    if not frame:
        return []
    body = (text or "").partition("\n\n")[2]
    return fetch_tmax.scan_lines(
        fetch_tmax.sentences(body), "europepmc", page, B.ABOUT,
        values=lambda s: ([frame] if B.figures_in(s) and not B.routes_in(s)
                          and B.definitional(s) else []),
        extra=lambda s: {"route_frame": frame})


def build(only: set[str] | None = None) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[{corpus, page, line, named}]}``."""
    worklist = fetch_tmax.build(only, B.ABOUT, values=B.named, titled=True)
    for drug in drugs_io.load_drugs():
        if only and drug["id"] not in only:
            continue
        path = wikistore.page_for(drug)
        rows = drugbox_rows(read_page_file(path), Path(path).stem) if path else []
        cis, rcp = fetch_tmax.label_page(drug, fetch_tmax.BDPM_LABELS, "cis",
                                         fetch_tmax.BDPM_PAGES)
        extra = header_candidates(read_page_file(rcp), cis) if rcp else []
        frames = []
        for pmid in fetch_europepmc.PK_PAPERS.get(drug["id"], ()):
            text = read_page_file(page_file(fetch_europepmc.PAGES_DIR, pmid))
            if text:
                frames += frame_candidates(text, pmid)
        if rows or extra or frames:
            entry = worklist.setdefault(drug["id"], {"name": drug.get("name") or drug["id"],
                                                     "candidates": []})
            entry["candidates"] = with_rows(entry["candidates"], rows) + extra + frames
    return {d["id"]: worklist[d["id"]] for d in drugs_io.load_drugs() if d["id"] in worklist}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids to scope the scan to")
    ap.add_argument("--out", type=Path, default=OUT_PATH, help="worklist output path")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None
    fetch_tmax.write_worklist(build(only), args.out, "a bioavailability", OUT_PATH, only=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
