#!/usr/bin/env python
"""Gate the judged food-interaction picks and write ``drug_food_interactions`` nodes.

Third of the four steps (worklist: ``tools/fetch/fetch_food_interactions.py``): reads the
LLM's ``tools/generated_cache/food_interactions_judged.json`` (``{drug: [{index, qid,
effect}]}``, ``[]`` = nothing to take) and writes
``tools/generated_cache/food_interactions.json``. Every pick is re-gated:

1. the drug is a dataset drug and the fetcher, rebuilt now, offers it candidates;
2. ``index`` + ``qid`` resolve to the candidate it was judged on (``pipeline.judged``);
3. ``effect`` is in ``food_interactions.EFFECTS`` and the line itself says it
   (``food_interactions.says``: the food's own word plus the consequence word, once the
   excipient / lab-test noise is struck out, so ``grapefruit_raises`` needs "pamplemousse"
   and "augmente" in the line);
4. the line is verbatim on the page it cites (``PageGate`` over every corpus's pages).

One node per (drug, effect): a second accepted line adds a source.

Example pick: ``{"index": 3, "qid": "5b0c11e2", "effect": "alcohol_avoid"}``.

The applier writes no ``llm`` stamp, so ``tools/sourcing/recheck_quotes.py build --kinds
drug_food_interactions --unjudged`` + judge + apply must follow, or ``check_data.py``
family 5 fails on extracted-but-unjudged citations.

Usage (repo root)::

    python tools/sourcing/apply_food_interactions.py --dry-run
    python tools/sourcing/apply_food_interactions.py

Built with the help of Claude Code.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent  # repo root
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "fetch"))

import fetch_food_interactions                                  # noqa: E402
import drug_effect_gate                                         # noqa: E402
from data_generators import food_interactions as F              # noqa: E402

JUDGED_PATH = ROOT / "tools" / "generated_cache" / "food_interactions_judged.json"


def gate(judged, offered, drug_ids, pages):
    """Gate every pick (``drug_effect_gate.gate`` over the food vocabulary)."""
    return drug_effect_gate.gate(F.KIND, judged, offered, drug_ids, pages)


def main() -> int:
    return drug_effect_gate.main(F.KIND, JUDGED_PATH, fetch_food_interactions.build, __doc__)


if __name__ == "__main__":
    raise SystemExit(main())
