#!/usr/bin/env python
"""Build the ``drug_occupancy`` worklist: candidate PET / SPECT occupancy sentences per drug.

First of the four steps behind the ``drug_occupancy`` nodes (``data_generators/occupancy.py``),
and it states **no verdict**. Per drug it lists, indexed, every abstract sentence of the
papers ``fetch_europepmc.py --occupancy-search`` read for it (the ledger
``tools/generated_cache/europepmc_occupancy_search.json``) that talks about occupancy or a
half-maximal dose / concentration AND writes a number. Each candidate carries its paper's
``title``, so the pick can tell a sentence about the drug from one about a comparator.

Only human papers are offered: the species ledger (``europepmc_species.json``, MeSH)
names ``human``, or names no species at all (a recent record not yet MeSH-indexed) and
the abstract carries a human-study word. A paper about monkeys or rats never reaches the
pick. Only the abstract is read (before ``fetch_europepmc.FULL_TEXT_MARKER``).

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
from fetch_europepmc import (OCCUPANCY_SEARCH_LEDGER, PAGES_DIR, SPECIES_LEDGER,  # noqa: E402
                             occupancy_site)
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


def candidates(pmids: list[str], species: dict, pages: Path = PAGES_DIR) -> list[dict]:
    """Indexed candidate sentences over ``pmids``, in ledger order, deduplicated."""
    out, seen = [], set()
    for pmid in pmids:
        lines = abstract_lines(pmid, pages)
        if not lines or not is_human(pmid, species, lines):
            continue
        title = title_of(pmid, pages)
        for line in lines:
            if OCCUPANCY_RE.search(line) and numbers_in(line) and (pmid, line) not in seen:
                seen.add((pmid, line))
                out.append({"corpus": "europepmc", "page": pmid, "title": title,
                            "line": line})
    return out


def build(only: set[str] | None = None) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[{corpus, page, title, line}]}``."""
    ledger = (json.loads(OCCUPANCY_SEARCH_LEDGER.read_text("utf-8"))
              if OCCUPANCY_SEARCH_LEDGER.exists() else {})
    species = (json.loads(SPECIES_LEDGER.read_text("utf-8"))
               if SPECIES_LEDGER.exists() else {})
    work = {}
    for d in drugs_io.load_drugs():
        if only and d["id"] not in only:
            continue
        read = (ledger.get(occupancy_site(d["id"])) or {}).get("read") or []
        cands = candidates([str(p) for p in read], species)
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
