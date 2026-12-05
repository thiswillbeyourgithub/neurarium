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
route is the node's identity and the quote has to say it.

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
import fetch_tmax  # noqa: E402
from data_generators import bioavailability as B  # noqa: E402

OUT_PATH = fetch_tmax.ROOT / "tools" / "generated_cache" / "bioavailability_worklist.json"


def build(only: set[str] | None = None) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[{corpus, page, line, named}]}``."""
    return fetch_tmax.build(only, B.ABOUT, values=B.named, titled=True)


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
