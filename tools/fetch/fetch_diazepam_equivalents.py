#!/usr/bin/env python
"""Read the published diazepam-equivalence tables (Europe PMC, corpus ``europepmc``).

Node kind ``drug_diazepam_equivalent`` (see ``tools/data_generators/diazepam_equivalents.py``
and ``docs/DRUGS.md``), code-read (``extraction: "code"``, no model, no judge): two
open-access tables, each giving how many milligrams of a benzodiazepine or z-drug stand
for one dose of diazepam, against its own reference dose (:data:`TABLES`):

* **Cloos 2021** (PMID 34331787, Table 5), 24 benzodiazepines against **10 mg** of
  diazepam (its EDD10 column), the European and French molecules included, midazolam
  tabulated intravenously;
* **Horowitz 2026** (PMID 42312333, Table 3), the UK/US benzodiazepines and the z-drugs
  against **5 mg** of diazepam, citing Department of Health 2017 and NICE 2018.

Fully offline: both pages are already stored by ``fetch_europepmc.py`` (both PMIDs are in
its ``PAPERS``), and this pass only reads
``data_sources/europepmc/pages/<pmid>.md``. Per table:

1. the configured header row locates the table; its rows run until the ``Notes:`` line;
2. a row's first cell names the drug (an ``(IV)`` marker and footnote letters stripped),
   joined to the roster by exact case-folded name, through ``tools/lib/chirality.py`` so
   eszopiclone never stands for zopiclone. An unmatched name is reported as ``skipped``;
3. the dose cell gives ``mg`` and, for a range ("0.5-2", "7.5-15 mg"), ``mg_max``;
4. the row is cited verbatim as the quote, with the table's **scale line** as a second
   citation (``scale_sources``): the row alone says nothing about diazepam, so the line
   that defines the column (Cloos's abbreviation note, Horowitz's own diazepam row) is
   what backs ``diazepam_mg``;
5. the diazepam row itself publishes nothing: "10 mg of diazepam equals 10 mg of
   diazepam" is not a claim, and it is already cited as Horowitz's scale.

Every node is re-gated by ``diazepam_equivalents.node_error`` before it is written, so a
parser slip fails here instead of in ``generate_data.py``.

Output: the committed ``tools/generated_cache/diazepam_equivalents.json`` that
``generate_data.py`` reads. Run from the repo root::

    python tools/fetch/fetch_diazepam_equivalents.py
    python tools/fetch/fetch_diazepam_equivalents.py --dry-run

then ``python tools/fetch/stamp_fetch_dates.py`` and ``python tools/generate_data.py``.
Both papers are CC BY.

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from data_generators.diazepam_equivalents import CACHE, DEFAULT_ROUTE, node_error  # noqa: E402
from data_generators.routes import named as routes_named  # noqa: E402
from lib import cache_io, chirality, drugs_io  # noqa: E402
from lib.page_file import read_page  # noqa: E402
from lib.parse.numbers import number  # noqa: E402

PAGES = ROOT / "data_sources" / "europepmc" / "pages"
CORPUS = "europepmc"

# One published table: where it starts, what its dose column means, and the line that
# defines that column (matched as a substring of a page line, a row's ``|`` cells kept).
TABLES: tuple[dict, ...] = (
    {
        "pmid": "34331787",
        "header": "Drug | EDD10 | DDD | UTD | HTD",
        "scale": "EDD10, approximative equivalent dose of 10 mg of diazepam",
        "diazepam_mg": 10,
    },
    {
        "pmid": "42312333",
        "header": "Benzodiazepine or z-drug",
        "scale": "Diazepam | 5 mg |",
        "diazepam_mg": 5,
    },
)

# A dose cell: one figure, or two around a dash, each optionally followed by "mg".
_MG = r"\d+(?:[.,]\d+)?"
_DOSE = re.compile(rf"^\s*({_MG})\s*(?:mg)?\s*(?:[-‒-―~]\s*({_MG})\s*(?:mg)?)?\s*$")
# A trailing footnote letter the typesetter glued to a cell ("0.35a", "Midazolam (IV)b").
_FOOTNOTE = re.compile(r"(?<=[\d)])[a-z]$")
_ROUTE_MARK = re.compile(r"\s*\(([^)]*)\)\s*$")


def rows_of(text: str, header: str) -> list[str]:
    """Every row line of the table ``header`` opens, up to its ``Notes:`` line."""
    out, inside = [], False
    for line in text.splitlines():
        if not inside:
            inside = line.startswith(header)
            continue
        if line.startswith("Notes:") or line.startswith("TABLE "):
            break
        if "|" in line:
            out.append(line)
    return out


def scale_line(text: str, marker: str) -> str | None:
    """The page line holding ``marker``, verbatim (the node's ``scale_sources`` quote)."""
    for line in text.splitlines():
        if marker in line:
            return line
    return None


def cell_route(cell: str) -> tuple[str, str]:
    """A drug cell split into its name and the route it marks ("Midazolam (IV)").

    >>> cell_route("Midazolam (IV)")
    ('Midazolam', 'intravenous')
    >>> cell_route("Alprazolam")
    ('Alprazolam', 'oral')
    """
    m = _ROUTE_MARK.search(cell)
    if m:
        marked = routes_named(m.group(1))
        if marked:
            return cell[: m.start()].strip(), marked[0]
    return cell.strip(), DEFAULT_ROUTE


def dose(cell: str) -> tuple[float, float | None] | None:
    """``(mg, mg_max | None)`` the dose ``cell`` writes, or ``None`` if it writes no dose.

    >>> dose("0.5"), dose("0.5 mg -1 mg"), dose("Variable")
    ((0.5, None), (0.5, 1.0), None)
    """
    m = _DOSE.match(cell.replace("–", "-").replace("—", "-"))
    if not m:
        return None
    lo = number(m.group(1))
    hi = number(m.group(2)) if m.group(2) else None
    if lo is None or (hi is not None and hi <= lo):
        return None
    return lo, hi


def build(pages: Path = PAGES) -> dict:
    """``{drugs: {id: [node]}, skipped: {pmid: [name]}}`` read off the stored pages."""
    names = {d["name"].casefold(): d["id"] for d in drugs_io.load_drugs()}
    drugs: dict[str, list[dict]] = {}
    skipped: dict[str, list[str]] = {}
    for table in TABLES:
        pmid = table["pmid"]
        text = read_page(pages, pmid)
        if text is None:
            raise SystemExit(f"{pmid}: no page in {pages} (run fetch_europepmc.py --only "
                             f"{pmid})")
        scale = scale_line(text, table["scale"])
        if scale is None:
            raise SystemExit(f"{pmid}: no line holding the scale marker "
                             f"{table['scale']!r}")
        rows = rows_of(text, table["header"])
        if not rows:
            raise SystemExit(f"{pmid}: no rows under {table['header']!r}")
        for row in rows:
            cells = [c.strip() for c in row.split("|")]
            if len(cells) < 2:
                continue
            name, route = cell_route(_FOOTNOTE.sub("", cells[0]))
            figures = dose(_FOOTNOTE.sub("", cells[1]))
            if figures is None:                      # a group heading, a "Min | Max" rule
                continue
            stem, tag = chirality.split_stereo(name)
            drug_id = names.get(stem.casefold())
            if drug_id is None or not chirality.tag_allowed(tag, drug_id):
                skipped.setdefault(pmid, []).append(name)
                continue
            if drug_id == "diazepam":                # the reference, not a claim
                continue
            mg, mg_max = figures
            node = {"mg": mg}
            if mg_max is not None:
                node["mg_max"] = mg_max
            node["diazepam_mg"] = table["diazepam_mg"]
            node["route"] = route
            node["sources"] = [{"corpus": CORPUS, "page": pmid, "quote": row,
                                "extraction": "code", "provenance": "verified"}]
            node["scale_sources"] = [{"corpus": CORPUS, "page": pmid, "quote": scale,
                                      "extraction": "code", "provenance": "verified"}]
            why = node_error(node, row, (scale,))
            if why:
                raise SystemExit(f"{pmid} {name}: {why}\n  row: {row}")
            drugs.setdefault(drug_id, []).append(node)
    for rows in drugs.values():
        rows.sort(key=lambda r: (r["diazepam_mg"], r["mg"]))
    return {"drugs": dict(sorted(drugs.items())),
            "skipped": {k: sorted(set(v)) for k, v in sorted(skipped.items())}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true",
                    help="report what would be written, write nothing")
    args = ap.parse_args(argv)
    data = build()
    nodes = sum(len(v) for v in data["drugs"].values())
    print(f"{nodes} node(s) over {len(data['drugs'])} drug(s)")
    for pmid, names in data["skipped"].items():
        print(f"  [skip] {pmid}: not dataset drugs: {', '.join(names)}")
    if args.dry_run:
        return 0
    cache_io.write(CACHE, data, CACHE.name)
    print(f"wrote {CACHE.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
