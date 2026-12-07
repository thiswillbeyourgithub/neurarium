#!/usr/bin/env python
"""Offer the lines that may say what a food or drink does to a drug (no verdict).

First of the four steps behind ``drug_food_interactions`` nodes
(``data_generators/food_interactions.py``): this fetcher writes
``tools/generated_cache/food_interactions_worklist.json``, one LLM pass answers per drug
``[{index, qid, effect}]`` into ``food_interactions_judged.json``,
``tools/sourcing/apply_food_interactions.py`` gates and writes, ``recheck_quotes.py``
judges.

A line is offered when some effect's patterns all match it once the excipient /
protein-binding / lab-test noise is struck out (``food_interactions.named``, the very test
the applier gates on, so "offered" and "accepted" cannot drift), and its ``named`` field
lists those effects: "Éviter le jus de pamplemousse." -> ``named = ["grapefruit_avoid"]``.
Two inputs:

* the prose corpora ``fetch_tmax.build`` scans (Wikipedia #9, Stahl #1, DailyMed #14,
  BDPM 5.2 #16, the held papers #25, the routed Europe PMC studies #17);
* the drug's French RCP sections 4.2 / 4.4 / 4.5 / 5.2 (corpus #24 ``bdpm_rcp``, the page
  ``fetch_workup`` reads), e.g. "La prise de boissons alcoolisées et de médicaments
  contenant de l'alcool est déconseillée pendant le traitement." A line already offered
  from the BDPM 5.2 page (the same RCP) is not offered twice.

Caffeine's (ethanol's) own lines are never offered a caffeine (alcohol) effect: the
drug is the food.

Usage (repo root), offline::

    python tools/fetch/fetch_food_interactions.py [--only lithium,levodopa]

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
import fetch_tmax  # noqa: E402
import fetch_workup  # noqa: E402 (the RCP page reader + labels)
from data_generators import food_interactions as F  # noqa: E402
from data_generators.provenance import corpus_page_path  # noqa: E402
from lib import drugs_io  # noqa: E402
from lib.quote_match import normalize_for_match  # noqa: E402

OUT_PATH = fetch_tmax.ROOT / "tools" / "generated_cache" / "food_interactions_worklist.json"

# 4.2 posology ("à prendre au cours des repas"), 4.4 warnings, 4.5 interactions (the
# grapefruit / alcohol / St John's wort paragraphs), 5.2 pharmacokinetics (food effect).
RCP_SECTIONS = ("4.2", "4.4", "4.5", "5.2")

# Any line naming a food: the union of the food patterns, a cheap prefilter before
# ``named`` (the ``values`` filter) decides.
FOOD_RE = re.compile("|".join(f"(?:{p})" for p in F.FOOD_PATTERNS.values()), re.IGNORECASE)

# A Wikipedia line that cannot state a drug's food effect: a cited paper's title
# ('"Caffeine provokes adverse interactions with MDMA ..."') or a navbox row
# ("Related crimes | Drunk driving Alcohol-related traffic crashes ... Public intoxication").
# A table row survives only on a meal effect, the one an infobox states
# ("Onset action | T max : 1-2 hours (delayed by 1.3 hours food)").
def _wiki_noise(c: dict) -> bool:
    line = c["line"].lstrip()
    if c["corpus"] != "wikipedia_pharm":
        return False
    if line.startswith('"'):
        return True
    return " | " in line and not any(F.EFFECTS[e]["group"] == "meal" for e in c["named"])


# A drug that is itself a food: its own lines never name that food.
SELF_FOOD = {"caffeine": "caffeine", "ethanol": "alcohol"}


def _own_foods(drug_id: str, cands: list[dict]) -> list[dict]:
    """``cands`` with the effects of the drug's own food (:data:`SELF_FOOD`) dropped from
    ``named``, and a candidate left naming nothing dropped."""
    own = SELF_FOOD.get(drug_id)
    if not own:
        return cands
    out = []
    for c in cands:
        named = [e for e in c["named"] if F.EFFECTS[e]["group"] != own]
        if named:
            out.append({**c, "named": named})
    return out


def _rcp_candidates(drug_id: str, entry: dict) -> list[dict]:
    path = corpus_page_path(fetch_workup.CORPUS, entry["page"])
    if not path or not path.exists():
        return []
    out = []
    for ln in fetch_workup.page_lines(path.read_text(encoding="utf-8")):
        named = F.named(ln["line"]) if ln["section"] in RCP_SECTIONS else []
        if named and len(ln["line"]) <= fetch_tmax.MAX_LINE:
            out.append({"corpus": fetch_workup.CORPUS, "page": entry["page"],
                        "section": ln["section"], "line": ln["line"], "named": named})
    return out


def build(only: set[str] | None = None, labels: dict | None = None) -> dict[str, dict]:
    """The worklist: ``drug id -> {name, candidates[{corpus, page, line, named, ...}]}``."""
    if labels is None:
        labels = (json.loads(fetch_workup.LABELS.read_text(encoding="utf-8"))
                  if fetch_workup.LABELS.exists() else {})
    prose = fetch_tmax.build(only, FOOD_RE, values=F.named)
    out: dict[str, dict] = {}
    for drug in drugs_io.load_drugs():
        did = drug["id"]
        if only and did not in only:
            continue
        cands = [c for c in prose.get(did, {}).get("candidates", []) if not _wiki_noise(c)]
        seen = {normalize_for_match(c["line"]) for c in cands}
        # RCP lines last, so a re-read RCP never shifts the prose corpora's judged indices.
        for c in _rcp_candidates(did, labels[did]) if did in labels else []:
            key = normalize_for_match(c["line"])
            if key not in seen:
                seen.add(key)
                cands.append(c)
        cands = _own_foods(did, cands)
        if cands:
            out[did] = {"name": drug.get("name") or did, "candidates": cands}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", help="comma-separated drug ids to scope the scan to")
    ap.add_argument("--out", type=Path, default=OUT_PATH, help="worklist output path")
    args = ap.parse_args()
    only = {d.strip() for d in args.only.split(",") if d.strip()} if args.only else None
    fetch_tmax.write_worklist(build(only), args.out, "a food", OUT_PATH, only=only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
