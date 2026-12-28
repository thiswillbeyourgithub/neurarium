#!/usr/bin/env python
"""Build the ``drug_occupancy`` worklist: candidate PET / SPECT occupancy sentences per drug.

First of the four steps behind the ``drug_occupancy`` nodes (``data_generators/occupancy.py``),
and it states **no verdict**. Per drug it lists, indexed, every abstract sentence of the
papers ``fetch_europepmc.py --occupancy-search`` read for it (the ledger
``tools/generated_cache/europepmc_occupancy_search.json``) that talks about occupancy or a
half-maximal dose / concentration AND writes a number. A drug that is also a parent's
metabolite borrows the parent's papers naming it (:func:`borrowed_papers`). Each candidate carries its paper's
``title``, so the pick can tell a sentence about the drug from one about a comparator.

Only human papers are offered: the species ledger (``europepmc_species.json``, MeSH)
names ``human``, or names no species at all (a recent record not yet MeSH-indexed) and
the abstract carries a human-study word. A paper about monkeys or rats never reaches the
pick. The abstract is read first (before ``fetch_europepmc.FULL_TEXT_MARKER``); when the
stored page also holds its open-access full text, those prose lines are offered too,
**appended after every abstract candidate** so a judged index into the abstract list
never shifts when a page gains its full text. Full-text table rows (``cell | cell``) are
not offered: a bare row states no measure, and joining it to its caption is the
affinity pass's job (:func:`fetch_europepmc.affinity_candidates`).

Then an LLM answers per drug into ``tools/generated_cache/drug_occupancy_judged.json``
(``[{index, qid, target, measure, value, value_max?, unit, dose?, dose_unit?,
regimen?}]``, ``[]`` = judged, nothing usable), ``tools/sourcing/apply_occupancy.py``
gates and writes, ``recheck_quotes.py`` judges.

Usage (from the repo root), offline::

    python tools/fetch/fetch_europepmc.py --occupancy-search   # network, first
    python tools/fetch/fetch_occupancy.py [--only venlafaxine,cyamemazine]

Built with the help of Claude Code.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import fetch_tmax  # noqa: E402 (write_worklist)
from fetch_demographics import abstract_lines  # noqa: E402
from fetch_europepmc import (FULL_TEXT_MARKER, OCCUPANCY_SEARCH_LEDGER, PAGES_DIR,  # noqa: E402
                             SPECIES_LEDGER, occupancy_site)
from lib import drugs_io  # noqa: E402
from lib.page_file import read_page  # noqa: E402
from data_generators.occupancy import numbers_in  # noqa: E402

OUT_PATH = fetch_tmax.ROOT / "tools" / "generated_cache" / "drug_occupancy_worklist.json"

# A sentence worth offering states an occupancy or a half-maximal figure. Recall over
# precision: the pick discards a weak hit, a sentence never offered can never be picked.
OCCUPANCY_RE = re.compile(r"occup|\b[EI]C\s?50|\bED\s?50|half[- ]maximal|\bK\s?[Dd]\b", re.I)
HUMAN_RE = re.compile(r"\bhumans?\b|\bpatients?\b|volunteers?|healthy (?:subjects|men|"
                      r"women|controls|individuals)|\bsubjects\b", re.I)


def title_of(pmid: str, pages: Path = PAGES_DIR) -> str:
    """The stored page's ``# title`` line, without the hash."""
    text = read_page(pages, pmid) or ""
    first = text.split("\n", 1)[0]
    return first[2:].strip() if first.startswith("# ") else ""


def is_human(pmid: str, species: dict[str, list[str]], lines: list[str]) -> bool:
    """MeSH says human, or names no species and the abstract has a human-study word."""
    named = species.get(pmid) or []
    if named:
        return "human" in named
    return any(HUMAN_RE.search(ln) for ln in lines)


def human_papers(pmids: list[str], species: dict, pages: Path = PAGES_DIR) -> list[tuple]:
    """``(pmid, title, abstract lines)`` for the human papers among ``pmids``, in order."""
    out = []
    for pmid in pmids:
        lines = abstract_lines(pmid, pages)
        if not lines or not is_human(pmid, species, lines):
            continue
        out.append((pmid, title_of(pmid, pages), lines))
    return out


def candidates(pmids: list[str], species: dict, pages: Path = PAGES_DIR) -> list[dict]:
    """Indexed candidate sentences over ``pmids``, in ledger order, deduplicated."""
    out, seen = [], set()
    for pmid, title, lines in human_papers(pmids, species, pages):
        for line in lines:
            if OCCUPANCY_RE.search(line) and numbers_in(line) and (pmid, line) not in seen:
                seen.add((pmid, line))
                out.append({"corpus": "europepmc", "page": pmid, "title": title,
                            "line": line})
    return out


def fulltext_lines(pmid: str, pages: Path = PAGES_DIR) -> list[str]:
    """The stored page's full-text prose lines: after ``FULL_TEXT_MARKER``, headings and
    table rows skipped (a bare ``cell | cell`` row states no measure)."""
    text = read_page(pages, pmid) or ""
    _, marker, full = text.partition(FULL_TEXT_MARKER)
    if not marker:
        return []
    _, _, body = full.partition("\n")          # drop the marker line's own suffix
    return [ln.strip() for ln in body.splitlines()
            if ln.strip() and not ln.lstrip().startswith("#") and " | " not in ln]


def fulltext_candidates(pmids: list[str], species: dict, pages: Path = PAGES_DIR,
                        exclude: set = frozenset()) -> list[dict]:
    """The same offer over the full-text lines a stored page holds, deduplicated against
    the abstract candidates (``exclude`` = their ``(page, line)`` keys)."""
    out, seen = [], set(exclude)
    for pmid, title, _ in human_papers(pmids, species, pages):
        for line in fulltext_lines(pmid, pages):
            key = (pmid, line)
            if key in seen:
                continue
            if OCCUPANCY_RE.search(line) and numbers_in(line):
                seen.add(key)
                out.append({"corpus": "europepmc", "page": pmid, "title": title,
                            "line": line})
    return out


def name_pattern(name: str) -> re.Pattern:
    """Whole-word, case-blind pattern of a name and its parenthesised synonyms:
    ``"Desmethyldiazepam (nordazepam)"`` matches either word."""
    parts = [name.split("(")[0]] + re.findall(r"\(([^)]*)\)", name)
    alts = "|".join(re.escape(p.strip()) for p in parts if p.strip())
    return re.compile(rf"(?<!\w)(?:{alts})(?!\w)", re.I)


def borrowed_papers(drug_id: str, read: dict[str, list[str]], metas: dict[str, list[dict]],
                    pages: Path = PAGES_DIR) -> list[str]:
    """Papers found for a parent whose abstract or title names ``drug_id`` as its
    metabolite: venlafaxine's search reads the paper stating "O-desmethylvenlafaxine
    (ODV)"'s ED50, which belongs to desvenlafaxine, a roster drug of its own."""
    out = []
    for m in metas.get(drug_id, []):
        pat = name_pattern(m["name"])
        for pmid in read.get(m["parent"], []):
            text = " ".join([title_of(pmid, pages)] + abstract_lines(pmid, pages))
            if pmid not in out and pat.search(text):
                out.append(pmid)
    return out


def build(only: set[str] | None = None) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[{corpus, page, title, line}]}``."""
    ledger = (json.loads(OCCUPANCY_SEARCH_LEDGER.read_text("utf-8"))
              if OCCUPANCY_SEARCH_LEDGER.exists() else {})
    species = (json.loads(SPECIES_LEDGER.read_text("utf-8"))
               if SPECIES_LEDGER.exists() else {})
    drugs = drugs_io.load_drugs()
    metas = drugs_io.modeled_metabolites(drugs, drugs_io.load_metabolites())
    read = {d["id"]: [str(p) for p in
                      (ledger.get(occupancy_site(d["id"])) or {}).get("read") or []]
            for d in drugs}
    work = {}
    for d in drugs:
        if only and d["id"] not in only:
            continue
        own = read[d["id"]]
        pmids = own + [p for p in borrowed_papers(d["id"], read, metas) if p not in own]
        cands = candidates(pmids, species)
        # Full-text lines append after every abstract candidate, so a judged index into
        # the abstract list never shifts when a page gains its full text.
        cands += fulltext_candidates(pmids, species,
                                     exclude={(c["page"], c["line"]) for c in cands})
        if cands:
            work[d["id"]] = {"name": d["name"], "candidates": cands}
    return work


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids to scope the scan to")
    ap.add_argument("--out", type=Path, default=OUT_PATH, help="worklist output path")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None
    fetch_tmax.write_worklist(build(only), args.out, "an occupancy", OUT_PATH, only=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
