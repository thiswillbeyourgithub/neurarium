#!/usr/bin/env python
"""Apply judged PET / SPECT occupancy picks, quote-gated: ``drug_occupancy`` nodes.

Third of the four steps (see ``tools/fetch/fetch_occupancy.py``): an LLM answered per drug
``[{index, qid, target, measure, value, value_max?, unit, dose?, dose_unit?, regimen?}]``
into ``tools/generated_cache/drug_occupancy_judged.json`` (``[]`` = judged, nothing
usable), and this applier is the **sole writer** of
``tools/generated_cache/drug_occupancy.json``. Every pick is re-gated, never trusted from
the judged file (``drug_effect_gate.gate_picks``):

1. the drug is in the dataset and a fresh ``fetch_occupancy.build()`` offers it (so a
   non-human paper, never offered, can never be filed);
2. ``index`` + ``qid`` resolve to the candidate it was judged on (``pipeline.judged``);
3. ``occupancy.node_error`` accepts the pick against the line: closed measure / unit /
   regimen vocabularies, ``target`` is a modeled receptor or target, every figure is a
   number written in the line, the line states the measure and writes the units;
4. the line is verbatim on the page it cites (``PageGate``).

One node per (drug, ``occupancy.node_key``): a second accepted line stating the same
figures adds a source. Example pick, on "The total daily dose required to provide 50%
SERT occupancy was 24.8 mg SEP-227162 and 14.4 mg ODV."::

    {"index": 3, "qid": "1f0c9a2e", "target": "sert", "measure": "ed50",
     "value": 14.4, "unit": "mg", "regimen": "repeated"}

filed under desvenlafaxine (the "ODV" of the line), never under venlafaxine. The applier
writes no ``llm`` stamp, so ``tools/sourcing/recheck_quotes.py build --kinds
drug_occupancy --unjudged`` + judge + apply must follow.

Usage (repo root)::

    python tools/sourcing/apply_occupancy.py --dry-run
    python tools/sourcing/apply_occupancy.py

Built with the help of Claude Code.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent           # repo root
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))
sys.path.insert(0, str(ROOT / "tools" / "sourcing"))

import drug_effect_gate as G                                    # noqa: E402
import fetch_occupancy                                          # noqa: E402
from apply_receptor_effects import current_kinds                # noqa: E402
from data_generators import occupancy as O                      # noqa: E402

JUDGED_PATH = ROOT / "tools" / "generated_cache" / "drug_occupancy_judged.json"


def checker(targets: set[str]):
    """Gate 3 for one pick, against the modeled ``targets``."""
    def check(p: dict, line: str, cand: dict | None = None) -> tuple[str, dict, str | None]:
        fields = {k: p.get(k) for k in O.FIELDS}
        why = O.node_error(fields, line, targets)
        try:
            key = O.node_key(fields)
        except (KeyError, TypeError, ValueError):
            key = f"{p.get('target')}:{p.get('measure')}"
        return key, fields, why
    return check


def gate(judged: dict, offered: dict, drug_ids: set[str], pages,
         targets: set[str] | None = None) -> tuple[dict[str, list[dict]], list[str]]:
    """Gate every pick. Returns ``({drug: [{target, measure, value, ..., sources}]},
    rejections)``."""
    targets = set(current_kinds()) if targets is None else targets
    return G.gate_picks(judged, offered, drug_ids, pages, checker(targets))


def main() -> int:
    return G.run(__doc__, JUDGED_PATH, fetch_occupancy.build, gate, O.CACHE, "occupancy")


if __name__ == "__main__":
    raise SystemExit(main())
