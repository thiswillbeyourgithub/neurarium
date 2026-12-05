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
route is the node's identity and the quote has to say it. A drugbox row that does name one
is offered whole (:func:`drugbox_rows`), since the shared sentence split cuts a row at its
"c." or ";" ("Bioavailability | c. 60% (by mouth)" would leave "60% (by mouth)", which no
longer names bioavailability); the whole row replaces its fragments in place.

The one exception is a French RCP (BDPM #16) whose page header names exactly one route
(``route: orale``, :func:`bioavailability.header_route`): its route-less lines ("La
biodisponibilité est de 50 %.") are offered too, AFTER the drug's other candidates so no
judged index shifts, each carrying ``route_line`` (the header line, verbatim), which the
applier re-reads off the page and stores as the node's second citation
(``route_sources``). A multi-route header ("intramusculaire;intraveineuse") offers none
(:func:`header_candidates`).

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
from data_generators import bioavailability as B  # noqa: E402
from lib import drugs_io  # noqa: E402
from lib.corpora import wikipedia as wikistore  # noqa: E402
from lib.page_file import read_page_file  # noqa: E402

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
        if rows or extra:
            entry = worklist.setdefault(drug["id"], {"name": drug.get("name") or drug["id"],
                                                     "candidates": []})
            entry["candidates"] = with_rows(entry["candidates"], rows) + extra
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
